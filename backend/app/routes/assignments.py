from datetime import datetime, timezone
from flask import Blueprint, current_app, g, jsonify, request, send_file
from app.extensions import db
from app.models.assignment import (
    Assignment,
    AssignmentAttachment,
    AssignmentGroup,
    AssignmentGroupMember,
    AssignmentTarget,
    Submission,
)
from app.models.programme import Batch, StudentEnrolment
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

assignments_bp = Blueprint("assignments", __name__)


def _get_assigned_student_ids(assignment: Assignment) -> set[int]:
    if assignment.assignment_type == "SELECTED_STUDENTS":
        return {t.student_id for t in AssignmentTarget.query.filter_by(assignment_id=assignment.id).all()}
    if assignment.assignment_type == "GROUP":
        return {m.student_id for m in AssignmentGroupMember.query.filter_by(assignment_id=assignment.id).all()}
    return {
        e.student_id
        for e in StudentEnrolment.query.filter_by(batch_id=assignment.batch_id, status="ACTIVE").all()
    }


@assignments_bp.get("/api/programmes/<int:programme_id>/assignments")
@login_required
def list_assignments(programme_id: int):
    user = g.current_user
    ensure_programme_access(user, programme_id)

    q = Assignment.query.filter_by(programme_id=programme_id)
    if user.role != ROLE_HR_ADMIN:
        allowed = get_accessible_batch_ids(user, programme_id=programme_id)
        q = q.filter(Assignment.batch_id.in_(allowed)) if allowed else q.filter(False)

    batch_id = request.args.get("batch_id", type=int)
    if batch_id:
        q = q.filter_by(batch_id=batch_id)

    assignments = q.order_by(Assignment.deadline.desc()).all()
    batch_map = {b.id: b for b in Batch.query.filter_by(programme_id=programme_id).all()}
    now = datetime.now(timezone.utc)

    items = []
    for a in assignments:
        assigned_ids = _get_assigned_student_ids(a)
        if user.role == ROLE_STUDENT and user.id not in assigned_ids:
            continue

        attachments = AssignmentAttachment.query.filter_by(assignment_id=a.id).all()
        subs = Submission.query.filter_by(assignment_id=a.id).all()
        latest_by_student: dict[int, Submission] = {}
        for s in subs:
            prev = latest_by_student.get(s.student_id)
            if not prev or s.version_number > prev.version_number:
                latest_by_student[s.student_id] = s

        deadline_dt = a.deadline
        if deadline_dt.tzinfo is None:
            deadline_dt = deadline_dt.replace(tzinfo=timezone.utc)
        is_overdue = deadline_dt < now

        submitted_cnt = len(latest_by_student)
        not_submitted_cnt = max(0, len(assigned_ids) - submitted_cnt)
        under_review_cnt = sum(1 for s in latest_by_student.values() if s.status == "UNDER_REVIEW")
        evaluated_cnt = sum(1 for s in latest_by_student.values() if s.status == "EVALUATED")
        overdue_cnt = not_submitted_cnt if is_overdue else 0

        groups = []
        if a.assignment_type == "GROUP":
            for grp in AssignmentGroup.query.filter_by(assignment_id=a.id).all():
                member_rows = (
                    db.session.query(AssignmentGroupMember, User)
                    .join(User, AssignmentGroupMember.student_id == User.id)
                    .filter(AssignmentGroupMember.group_id == grp.id)
                    .all()
                )
                groups.append(
                    {
                        "id": grp.id,
                        "name": grp.name,
                        "members": [{"student_id": u.id, "full_name": u.full_name} for _, u in member_rows],
                    }
                )

        items.append(
            {
                **a.to_dict(),
                "batch_name": batch_map[a.batch_id].name if a.batch_id in batch_map else "",
                "attachments": [
                    {
                        "id": att.id,
                        "original_filename": att.original_filename,
                        "size_bytes": att.size_bytes,
                    }
                    for att in attachments
                ],
                "groups": groups,
                "dashboard": {
                    "total_assigned": len(assigned_ids),
                    "submitted": submitted_cnt,
                    "not_submitted": not_submitted_cnt,
                    "under_review": under_review_cnt,
                    "evaluated": evaluated_cnt,
                    "overdue": overdue_cnt,
                },
            }
        )

    return jsonify({"assignments": items}), 200


@assignments_bp.post("/api/programmes/<int:programme_id>/assignments")
@login_required
@roles_required(ROLE_HR_ADMIN, ROLE_TRAINER)
def create_assignment(programme_id: int):
    ensure_programme_access(g.current_user, programme_id)
    data = request.get_json(silent=True) or {}
    try:
        title = validate_non_empty_str(data.get("title"), "Title", 200)
        description = validate_non_empty_str(data.get("description"), "Description", 5000)
        deadline = parse_iso_datetime(data.get("deadline"), "Deadline")
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    batch_id = data.get("batch_id")
    if not batch_id:
        return jsonify({"error": "batch_id is required."}), 400
    batch = ensure_batch_access(g.current_user, int(batch_id))
    if batch.programme_id != programme_id:
        return jsonify({"error": "Batch does not belong to this programme."}), 400

    assignment_type = data.get("assignment_type", "BATCH")
    if assignment_type not in ("BATCH", "SELECTED_STUDENTS", "GROUP"):
        return jsonify({"error": "Invalid assignment_type."}), 400

    max_marks = float(data.get("max_marks") or 100.0)
    if max_marks <= 0 or max_marks > 1000:
        return jsonify({"error": "max_marks must be between 1 and 1000."}), 400

    assignment = Assignment(
        programme_id=programme_id,
        batch_id=batch.id,
        created_by_id=g.current_user.id,
        title=title,
        description=description,
        instructions=(data.get("instructions") or "").strip()[:8000] or None,
        assignment_type=assignment_type,
        max_marks=max_marks,
        deadline=deadline,
        allow_resubmission=bool(data.get("allow_resubmission", True)),
    )
    db.session.add(assignment)
    db.session.flush()

    if assignment_type == "SELECTED_STUDENTS":
        student_ids = data.get("student_ids") or []
        if not student_ids:
            db.session.rollback()
            return jsonify({"error": "Select at least one student."}), 400
        for sid in set(int(x) for x in student_ids):
            if StudentEnrolment.query.filter_by(student_id=sid, batch_id=batch.id, status="ACTIVE").first():
                db.session.add(AssignmentTarget(assignment_id=assignment.id, student_id=sid))

    elif assignment_type == "GROUP":
        groups_payload = data.get("groups") or []
        if not groups_payload:
            db.session.rollback()
            return jsonify({"error": "Provide at least one group with members."}), 400
        seen_students: set[int] = set()
        for idx, g_item in enumerate(groups_payload, start=1):
            g_name = (g_item.get("name") or f"Group {idx}").strip()[:120]
            grp = AssignmentGroup(assignment_id=assignment.id, name=g_name)
            db.session.add(grp)
            db.session.flush()
            for sid in g_item.get("student_ids") or []:
                sid_int = int(sid)
                if sid_int in seen_students:
                    continue
                if StudentEnrolment.query.filter_by(student_id=sid_int, batch_id=batch.id, status="ACTIVE").first():
                    seen_students.add(sid_int)
                    db.session.add(
                        AssignmentGroupMember(group_id=grp.id, assignment_id=assignment.id, student_id=sid_int)
                    )

    db.session.commit()
    record_audit_log(
        g.current_user.id,
        "ASSIGNMENT_CREATED",
        "assignment",
        entity_id=assignment.id,
        programme_id=programme_id,
        details={"type": assignment_type, "batch_id": batch.id},
    )
    return jsonify({"assignment": assignment.to_dict()}), 201


@assignments_bp.patch("/api/assignments/<int:assignment_id>")
@login_required
@roles_required(ROLE_HR_ADMIN, ROLE_TRAINER)
def update_assignment(assignment_id: int):
    assignment = Assignment.query.get_or_404(assignment_id)
    ensure_batch_access(g.current_user, assignment.batch_id)
    data = request.get_json(silent=True) or {}

    if "title" in data and data["title"]:
        assignment.title = data["title"].strip()[:200]
    if "description" in data and data["description"]:
        assignment.description = data["description"].strip()[:5000]
    if "instructions" in data:
        assignment.instructions = (data["instructions"] or "").strip()[:8000] or None
    if "deadline" in data and data["deadline"]:
        assignment.deadline = parse_iso_datetime(data["deadline"], "Deadline")
    if "max_marks" in data and data["max_marks"]:
        assignment.max_marks = float(data["max_marks"])
    if "allow_resubmission" in data:
        assignment.allow_resubmission = bool(data["allow_resubmission"])

    db.session.commit()
    return jsonify({"assignment": assignment.to_dict()}), 200


@assignments_bp.post("/api/assignments/<int:assignment_id>/attachments")
@login_required
@roles_required(ROLE_HR_ADMIN, ROLE_TRAINER)
def upload_assignment_attachment(assignment_id: int):
    assignment = Assignment.query.get_or_404(assignment_id)
    ensure_batch_access(g.current_user, assignment.batch_id)

    file_obj = request.files.get("file")
    try:
        meta = save_private_upload(
            file_obj,
            current_app.config["UPLOAD_STORAGE_DIR"],
            f"assignments/{assignment.id}",
            current_app.config["MAX_CONTENT_LENGTH"],
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    att = AssignmentAttachment(
        assignment_id=assignment.id,
        original_filename=meta["original_filename"],
        stored_filename=meta["stored_filename"],
        mime_type=meta["mime_type"],
        size_bytes=meta["size_bytes"],
        uploaded_by_id=g.current_user.id,
    )
    db.session.add(att)
    db.session.commit()
    return jsonify(
        {
            "attachment": {
                "id": att.id,
                "original_filename": att.original_filename,
                "size_bytes": att.size_bytes,
            }
        }
    ), 201


@assignments_bp.get("/api/assignment-attachments/<int:attachment_id>/download")
@login_required
def download_assignment_attachment(attachment_id: int):
    att = AssignmentAttachment.query.get_or_404(attachment_id)
    assignment = Assignment.query.get_or_404(att.assignment_id)
    ensure_batch_access(g.current_user, assignment.batch_id)

    if g.current_user.role == ROLE_STUDENT and g.current_user.id not in _get_assigned_student_ids(assignment):
        return jsonify({"error": "Access denied."}), 403

    try:
        return send_private_file(
            current_app.config["UPLOAD_STORAGE_DIR"],
            att.stored_filename,
            att.original_filename,
            att.mime_type,
        )
    except Exception:
        return jsonify({"error": "File not found."}), 404
