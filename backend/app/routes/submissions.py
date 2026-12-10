from datetime import datetime, timezone
from flask import Blueprint, current_app, g, jsonify, request, send_file
from app.extensions import db
from app.models.assignment import (
    Assignment,
    AssignmentGroupMember,
    Evaluation,
    Submission,
    SubmissionFile,
)
from app.models.user import User
from app.routes.assignments import _get_assigned_student_ids
from app.security import (
    ROLE_HR_ADMIN,
    ROLE_STUDENT,
    ensure_batch_access,
    ensure_programme_access,
    get_accessible_batch_ids,
    login_required,
    roles_required,
)
from app.services.audit_service import record_audit_log
from app.storage.files import save_private_upload, send_private_file

submissions_bp = Blueprint("submissions", __name__)


@submissions_bp.get("/api/assignments/<int:assignment_id>/submissions")
@login_required
def list_assignment_submissions(assignment_id: int):
    assignment = Assignment.query.get_or_404(assignment_id)
    user = g.current_user
    ensure_batch_access(user, assignment.batch_id)

    q = Submission.query.filter_by(assignment_id=assignment.id)
    if user.role == ROLE_STUDENT:
        q = q.filter_by(student_id=user.id)

    subs = q.order_by(Submission.submitted_at.desc()).all()
    return jsonify({"submissions": _serialize_submissions(subs, user)}), 200


@submissions_bp.get("/api/programmes/<int:programme_id>/submissions")
@login_required
def list_programme_submissions(programme_id: int):
    user = g.current_user
    ensure_programme_access(user, programme_id)

    q = Submission.query.filter_by(programme_id=programme_id)
    if user.role == ROLE_STUDENT:
        q = q.filter_by(student_id=user.id)
    elif user.role != ROLE_HR_ADMIN:
        allowed = get_accessible_batch_ids(user, programme_id=programme_id)
        q = q.filter(Submission.batch_id.in_(allowed)) if allowed else q.filter(False)

    assignment_id = request.args.get("assignment_id", type=int)
    if assignment_id:
        q = q.filter_by(assignment_id=assignment_id)

    subs = q.order_by(Submission.submitted_at.desc()).all()
    return jsonify({"submissions": _serialize_submissions(subs, user)}), 200


@submissions_bp.post("/api/assignments/<int:assignment_id>/submit")
@login_required
@roles_required(ROLE_STUDENT)
def submit_assignment(assignment_id: int):
    assignment = Assignment.query.get_or_404(assignment_id)
    user = g.current_user
    ensure_batch_access(user, assignment.batch_id)

    if user.id not in _get_assigned_student_ids(assignment):
        return jsonify({"error": "This assignment is not assigned to you."}), 403

    existing = (
        Submission.query.filter_by(assignment_id=assignment.id, student_id=user.id)
        .order_by(Submission.version_number.desc())
        .all()
    )
    if existing and not assignment.allow_resubmission:
        return jsonify({"error": "Resubmission is not permitted for this assignment."}), 409

    text_answer = (request.form.get("text_answer") or "").strip()
    uploaded_files = request.files.getlist("files")
    if not text_answer and not any(f and f.filename for f in uploaded_files):
        return jsonify({"error": "Provide a text answer or upload at least one file."}), 400

    next_version = (existing[0].version_number + 1) if existing else 1
    now = datetime.now(timezone.utc)
    deadline_dt = assignment.deadline
    if deadline_dt.tzinfo is None:
        deadline_dt = deadline_dt.replace(tzinfo=timezone.utc)
    is_late = now > deadline_dt

    group_id = None
    if assignment.assignment_type == "GROUP":
        gm = AssignmentGroupMember.query.filter_by(assignment_id=assignment.id, student_id=user.id).first()
        group_id = gm.group_id if gm else None

    sub = Submission(
        assignment_id=assignment.id,
        programme_id=assignment.programme_id,
        batch_id=assignment.batch_id,
        student_id=user.id,
        group_id=group_id,
        version_number=next_version,
        text_answer=text_answer or None,
        status="SUBMITTED",
        is_late=is_late,
        submitted_at=now,
    )
    db.session.add(sub)
    db.session.flush()

    for f in uploaded_files:
        if not f or not f.filename:
            continue
        try:
            meta = save_private_upload(
                f,
                current_app.config["UPLOAD_STORAGE_DIR"],
                f"submissions/{assignment.id}/{user.id}",
                current_app.config["MAX_CONTENT_LENGTH"],
            )
        except ValueError as exc:
            db.session.rollback()
            return jsonify({"error": str(exc)}), 400

        db.session.add(
            SubmissionFile(
                submission_id=sub.id,
                original_filename=meta["original_filename"],
                stored_filename=meta["stored_filename"],
                mime_type=meta["mime_type"],
                size_bytes=meta["size_bytes"],
            )
        )

    db.session.commit()
    record_audit_log(
        user.id,
        "ASSIGNMENT_SUBMITTED",
        "submission",
        entity_id=sub.id,
        programme_id=assignment.programme_id,
        details={"assignment_id": assignment.id, "version": next_version, "is_late": is_late},
    )
    return jsonify({"message": "Submission uploaded.", "submission_id": sub.id, "version_number": next_version}), 201


@submissions_bp.get("/api/submission-files/<int:file_id>/download")
@login_required
def download_submission_file(file_id: int):
    sf = SubmissionFile.query.get_or_404(file_id)
    sub = Submission.query.get_or_404(sf.submission_id)
    user = g.current_user
    ensure_batch_access(user, sub.batch_id)

    if user.role == ROLE_STUDENT and sub.student_id != user.id:
        return jsonify({"error": "Access denied."}), 403

    try:
        return send_private_file(
            current_app.config["UPLOAD_STORAGE_DIR"],
            sf.stored_filename,
            sf.original_filename,
            sf.mime_type,
        )
    except Exception:
        return jsonify({"error": "File not found."}), 404


def _serialize_submissions(subs: list[Submission], user) -> list[dict]:
    if not subs:
        return []
    student_map = {u.id: u for u in User.query.filter(User.id.in_({s.student_id for s in subs})).all()}
    assign_map = {
        a.id: a for a in Assignment.query.filter(Assignment.id.in_({s.assignment_id for s in subs})).all()
    }
    eval_map = {
        e.submission_id: e
        for e in Evaluation.query.filter(Evaluation.submission_id.in_([s.id for s in subs])).all()
    }

    items = []
    for s in subs:
        files = SubmissionFile.query.filter_by(submission_id=s.id).all()
        ev = eval_map.get(s.id)
        # Student only sees evaluation once PUBLISHED
        visible_eval = None
        if ev and (user.role != ROLE_STUDENT or ev.status == "PUBLISHED"):
            visible_eval = {
                "id": ev.id,
                "marks": ev.marks,
                "feedback": ev.feedback,
                "status": ev.status,
                "published_at": ev.published_at.isoformat() if ev.published_at else None,
            }

        stu = student_map.get(s.student_id)
        asg = assign_map.get(s.assignment_id)
        items.append(
            {
                "id": s.id,
                "assignment_id": s.assignment_id,
                "assignment_title": asg.title if asg else "",
                "max_marks": asg.max_marks if asg else 100.0,
                "student_id": s.student_id,
                "student_name": stu.full_name if stu else "",
                "student_email": stu.email if stu else "",
                "group_id": s.group_id,
                "version_number": s.version_number,
                "text_answer": s.text_answer,
                "status": s.status,
                "is_late": s.is_late,
                "submitted_at": s.submitted_at.isoformat(),
                "files": [
                    {
                        "id": f.id,
                        "original_filename": f.original_filename,
                        "size_bytes": f.size_bytes,
                    }
                    for f in files
                ],
                "evaluation": visible_eval,
            }
        )
    return items
