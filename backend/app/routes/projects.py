from datetime import datetime, timezone
from flask import Blueprint, current_app, g, jsonify, request, send_file
from app.extensions import db
from app.models.programme import Batch, StudentEnrolment
from app.models.project import (
    Project,
    ProjectFile,
    ProjectMember,
    ProjectMilestone,
    ProjectUpdate,
)
from app.models.user import User
from app.security import (
    ROLE_HR_ADMIN,
    ROLE_STUDENT,
    ROLE_TRAINER,
    ensure_batch_access,
    ensure_programme_access,
    get_accessible_batch_ids,
    login_required,
    roles_required,
)
from app.services.audit_service import record_audit_log
from app.storage.files import save_private_upload, send_private_file
from app.utils.validation import parse_iso_datetime, validate_non_empty_str

projects_bp = Blueprint("projects", __name__)


@projects_bp.get("/api/programmes/<int:programme_id>/projects")
@login_required
def list_projects(programme_id: int):
    user = g.current_user
    ensure_programme_access(user, programme_id)

    q = Project.query.filter_by(programme_id=programme_id)
    if user.role != ROLE_HR_ADMIN:
        allowed = get_accessible_batch_ids(user, programme_id=programme_id)
        q = q.filter(Project.batch_id.in_(allowed)) if allowed else q.filter(False)

    projects = q.order_by(Project.created_at.desc()).all()
    batch_map = {b.id: b for b in Batch.query.filter_by(programme_id=programme_id).all()}

    items = []
    for p in projects:
        members = (
            db.session.query(ProjectMember, User)
            .join(User, ProjectMember.student_id == User.id)
            .filter(ProjectMember.project_id == p.id)
            .all()
        )
        member_ids = {u.id for _, u in members}
        if user.role == ROLE_STUDENT and user.id not in member_ids:
            continue

        milestones = (
            ProjectMilestone.query.filter_by(project_id=p.id)
            .order_by(ProjectMilestone.order_index.asc())
            .all()
        )
        completed_ms = sum(1 for m in milestones if m.is_completed or m.status == "APPROVED")
        completion_pct = round((completed_ms / len(milestones)) * 100) if milestones else (100 if p.status == "COMPLETED" else 0)

        updates = (
            db.session.query(ProjectUpdate, User)
            .join(User, ProjectUpdate.author_id == User.id)
            .filter(ProjectUpdate.project_id == p.id)
            .order_by(ProjectUpdate.created_at.desc())
            .all()
        )
        files = ProjectFile.query.filter_by(project_id=p.id).order_by(ProjectFile.created_at.desc()).all()

        items.append(
            {
                "id": p.id,
                "programme_id": p.programme_id,
                "batch_id": p.batch_id,
                "batch_name": batch_map[p.batch_id].name if p.batch_id in batch_map else "",
                "title": p.title,
                "description": p.description,
                "project_type": p.project_type,
                "status": p.status,
                "deadline": p.deadline.isoformat() if p.deadline else None,
                "trainer_feedback": p.trainer_feedback,
                "completion_percent": completion_pct,
                "members": [
                    {"student_id": u.id, "full_name": u.full_name, "role_label": pm.role_label}
                    for pm, u in members
                ],
                "milestones": [
                    {
                        "id": m.id,
                        "title": m.title,
                        "description": m.description,
                        "due_date": m.due_date.isoformat() if m.due_date else None,
                        "status": m.status,
                        "submission_notes": m.submission_notes,
                        "submitted_at": m.submitted_at.isoformat() if m.submitted_at else None,
                        "trainer_feedback": m.trainer_feedback,
                        "is_completed": m.is_completed,
                        "order_index": m.order_index,
                    }
                    for m in milestones
                ],
                "updates": [
                    {
                        "id": upd.id,
                        "author_name": u.full_name,
                        "content": upd.content,
                        "progress_percent": upd.progress_percent,
                        "created_at": upd.created_at.isoformat(),
                    }
                    for upd, u in updates
                ],
                "files": [
                    {
                        "id": f.id,
                        "original_filename": f.original_filename,
                        "size_bytes": f.size_bytes,
                        "created_at": f.created_at.isoformat(),
                    }
                    for f in files
                ],
            }
        )
    return jsonify({"projects": items}), 200


@projects_bp.post("/api/programmes/<int:programme_id>/projects")
@login_required
@roles_required(ROLE_HR_ADMIN, ROLE_TRAINER)
def create_project(programme_id: int):
    ensure_programme_access(g.current_user, programme_id)
    data = request.get_json(silent=True) or {}
    try:
        title = validate_non_empty_str(data.get("title"), "Project title", 200)
        description = validate_non_empty_str(data.get("description"), "Project description", 5000)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    batch_id = data.get("batch_id")
    if not batch_id:
        return jsonify({"error": "batch_id is required."}), 400
    batch = ensure_batch_access(g.current_user, int(batch_id))
    if batch.programme_id != programme_id:
        return jsonify({"error": "Batch does not belong to this programme."}), 400

    project_type = data.get("project_type", "INDIVIDUAL")
    if project_type not in ("INDIVIDUAL", "GROUP"):
        project_type = "INDIVIDUAL"

    deadline = parse_iso_datetime(data["deadline"], "Deadline") if data.get("deadline") else None
    student_ids = data.get("student_ids") or []
    if not student_ids:
        return jsonify({"error": "Assign at least one student to the project."}), 400

    project = Project(
        programme_id=programme_id,
        batch_id=batch.id,
        created_by_id=g.current_user.id,
        title=title,
        description=description,
        project_type=project_type,
        status="IN_PROGRESS",
        deadline=deadline,
    )
    db.session.add(project)
    db.session.flush()

    for sid in set(int(x) for x in student_ids):
        if StudentEnrolment.query.filter_by(student_id=sid, batch_id=batch.id, status="ACTIVE").first():
            db.session.add(ProjectMember(project_id=project.id, student_id=sid))

    for idx, ms in enumerate(data.get("milestones") or [], start=1):
        ms_title = (ms.get("title") or "").strip()[:200]
        if not ms_title:
            continue
        ms_due = parse_iso_datetime(ms["due_date"], "Milestone due date") if ms.get("due_date") else None
        db.session.add(
            ProjectMilestone(
                project_id=project.id,
                title=ms_title,
                description=(ms.get("description") or "").strip()[:1000] or None,
                due_date=ms_due,
                order_index=idx,
            )
        )

    db.session.commit()
    record_audit_log(
        g.current_user.id, "PROJECT_CREATED", "project", entity_id=project.id, programme_id=programme_id
    )
    return jsonify({"project_id": project.id, "message": "Project created."}), 201


@projects_bp.patch("/api/projects/<int:project_id>")
@login_required
@roles_required(ROLE_HR_ADMIN, ROLE_TRAINER)
def update_project(project_id: int):
    project = Project.query.get_or_404(project_id)
    ensure_batch_access(g.current_user, project.batch_id)
    data = request.get_json(silent=True) or {}

    if "status" in data and data["status"] in ("NOT_STARTED", "IN_PROGRESS", "REVIEW", "COMPLETED"):
        project.status = data["status"]
    if "trainer_feedback" in data:
        project.trainer_feedback = (data["trainer_feedback"] or "").strip()[:3000] or None
    db.session.commit()
    return jsonify({"message": "Project updated."}), 200


@projects_bp.post("/api/projects/<int:project_id>/milestones/<int:milestone_id>/submit")
@login_required
@roles_required(ROLE_STUDENT)
def submit_milestone(project_id: int, milestone_id: int):
    project = Project.query.get_or_404(project_id)
    ensure_batch_access(g.current_user, project.batch_id)
    if not ProjectMember.query.filter_by(project_id=project.id, student_id=g.current_user.id).first():
        return jsonify({"error": "You are not a member of this project."}), 403

    ms = ProjectMilestone.query.filter_by(id=milestone_id, project_id=project.id).first_or_404()
    data = request.get_json(silent=True) or {}
    ms.submission_notes = validate_non_empty_str(data.get("notes"), "Submission notes", 3000)
    ms.status = "SUBMITTED"
    ms.submitted_at = datetime.now(timezone.utc)
    db.session.commit()
    return jsonify({"message": "Milestone submitted for trainer review."}), 200


@projects_bp.patch("/api/projects/<int:project_id>/milestones/<int:milestone_id>/review")
@login_required
@roles_required(ROLE_HR_ADMIN, ROLE_TRAINER)
def review_milestone(project_id: int, milestone_id: int):
    project = Project.query.get_or_404(project_id)
    ensure_batch_access(g.current_user, project.batch_id)
    ms = ProjectMilestone.query.filter_by(id=milestone_id, project_id=project.id).first_or_404()

    data = request.get_json(silent=True) or {}
    status = data.get("status")
    if status not in ("APPROVED", "REVISION_REQUESTED", "PENDING"):
        return jsonify({"error": "Invalid milestone status."}), 400

    ms.status = status
    ms.is_completed = status == "APPROVED"
    ms.trainer_feedback = (data.get("trainer_feedback") or "").strip()[:2000] or None
    db.session.commit()
    return jsonify({"message": "Milestone reviewed."}), 200


@projects_bp.post("/api/projects/<int:project_id>/updates")
@login_required
def add_project_update(project_id: int):
    project = Project.query.get_or_404(project_id)
    user = g.current_user
    ensure_batch_access(user, project.batch_id)
    if user.role == ROLE_STUDENT and not ProjectMember.query.filter_by(project_id=project.id, student_id=user.id).first():
        return jsonify({"error": "Access denied."}), 403

    data = request.get_json(silent=True) or {}
    try:
        content = validate_non_empty_str(data.get("content"), "Progress update", 2000)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    progress_percent = max(0, min(100, int(data.get("progress_percent") or 0)))
    db.session.add(
        ProjectUpdate(
            project_id=project.id,
            author_id=user.id,
            content=content,
            progress_percent=progress_percent,
        )
    )
    db.session.commit()
    return jsonify({"message": "Progress update posted."}), 201


@projects_bp.post("/api/projects/<int:project_id>/files")
@login_required
def upload_project_file(project_id: int):
    project = Project.query.get_or_404(project_id)
    user = g.current_user
    ensure_batch_access(user, project.batch_id)
    if user.role == ROLE_STUDENT and not ProjectMember.query.filter_by(project_id=project.id, student_id=user.id).first():
        return jsonify({"error": "Access denied."}), 403

    file_obj = request.files.get("file")
    try:
        meta = save_private_upload(
            file_obj,
            current_app.config["UPLOAD_STORAGE_DIR"],
            f"projects/{project.id}",
            current_app.config["MAX_CONTENT_LENGTH"],
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    pf = ProjectFile(
        project_id=project.id,
        milestone_id=request.form.get("milestone_id", type=int),
        uploaded_by_id=user.id,
        original_filename=meta["original_filename"],
        stored_filename=meta["stored_filename"],
        mime_type=meta["mime_type"],
        size_bytes=meta["size_bytes"],
    )
    db.session.add(pf)
    db.session.commit()
    return jsonify({"file_id": pf.id, "original_filename": pf.original_filename}), 201


@projects_bp.get("/api/project-files/<int:file_id>/download")
@login_required
def download_project_file(file_id: int):
    pf = ProjectFile.query.get_or_404(file_id)
    project = Project.query.get_or_404(pf.project_id)
    user = g.current_user
    ensure_batch_access(user, project.batch_id)
    if user.role == ROLE_STUDENT and not ProjectMember.query.filter_by(project_id=project.id, student_id=user.id).first():
        return jsonify({"error": "Access denied."}), 403

    try:
        return send_private_file(
            current_app.config["UPLOAD_STORAGE_DIR"],
            pf.stored_filename,
            pf.original_filename,
            pf.mime_type,
        )
    except Exception:
        return jsonify({"error": "File not found."}), 404
