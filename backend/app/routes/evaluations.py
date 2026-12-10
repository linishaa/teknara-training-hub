from datetime import datetime, timezone
from flask import Blueprint, g, jsonify, request
from app.extensions import db
from app.models.assignment import (
    Assignment,
    AssignmentGroupMember,
    Evaluation,
    EvaluationRevisionLog,
    Submission,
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
from app.utils.validation import validate_non_empty_str

evaluations_bp = Blueprint("evaluations", __name__)


@evaluations_bp.post("/api/submissions/<int:submission_id>/evaluate")
@login_required
@roles_required(ROLE_HR_ADMIN, ROLE_TRAINER)
def evaluate_submission(submission_id: int):
    sub = Submission.query.get_or_404(submission_id)
    assignment = Assignment.query.get_or_404(sub.assignment_id)
    ensure_batch_access(g.current_user, sub.batch_id)

    data = request.get_json(silent=True) or {}
    try:
        marks = float(data.get("marks"))
    except (TypeError, ValueError):
        return jsonify({"error": "Numeric marks are required."}), 400

    if marks < 0 or marks > assignment.max_marks:
        return jsonify({"error": f"Marks must be between 0 and {assignment.max_marks}."}), 400

    status = data.get("status", "DRAFT")
    if status not in ("DRAFT", "PUBLISHED"):
        return jsonify({"error": "Status must be DRAFT or PUBLISHED."}), 400

    feedback = (data.get("feedback") or "").strip()[:5000] or None
    now = datetime.now(timezone.utc)

    ev = Evaluation.query.filter_by(submission_id=sub.id).first()
    if ev:
        try:
            reason = validate_non_empty_str(
                data.get("revision_reason") or "Evaluation updated", "Revision reason", 500
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

        prev_marks = ev.marks
        prev_status = ev.status
        ev.marks = marks
        ev.feedback = feedback
        ev.status = status
        ev.evaluator_id = g.current_user.id
        if status == "PUBLISHED" and not ev.published_at:
            ev.published_at = now

        db.session.add(
            EvaluationRevisionLog(
                evaluation_id=ev.id,
                revised_by_id=g.current_user.id,
                previous_marks=prev_marks,
                new_marks=marks,
                previous_status=prev_status,
                new_status=status,
                revision_reason=reason,
            )
        )
    else:
        ev = Evaluation(
            submission_id=sub.id,
            assignment_id=assignment.id,
            programme_id=assignment.programme_id,
            evaluator_id=g.current_user.id,
            marks=marks,
            feedback=feedback,
            status=status,
            published_at=now if status == "PUBLISHED" else None,
        )
        db.session.add(ev)
        db.session.flush()
        db.session.add(
            EvaluationRevisionLog(
                evaluation_id=ev.id,
                revised_by_id=g.current_user.id,
                previous_marks=None,
                new_marks=marks,
                previous_status=None,
                new_status=status,
                revision_reason="Initial evaluation",
            )
        )

    sub.status = "EVALUATED" if status == "PUBLISHED" else "UNDER_REVIEW"
    db.session.commit()

    record_audit_log(
        g.current_user.id,
        "EVALUATION_SAVED",
        "evaluation",
        entity_id=ev.id,
        programme_id=assignment.programme_id,
        details={"submission_id": sub.id, "marks": marks, "status": status},
    )
    return jsonify(
        {
            "evaluation": {
                "id": ev.id,
                "submission_id": ev.submission_id,
                "marks": ev.marks,
                "feedback": ev.feedback,
                "status": ev.status,
                "published_at": ev.published_at.isoformat() if ev.published_at else None,
            }
        }
    ), 200


@evaluations_bp.get("/api/programmes/<int:programme_id>/evaluations")
@login_required
def list_programme_evaluations(programme_id: int):
    user = g.current_user
    ensure_programme_access(user, programme_id)

    q = (
        db.session.query(Evaluation, Submission, Assignment, User)
        .join(Submission, Evaluation.submission_id == Submission.id)
        .join(Assignment, Evaluation.assignment_id == Assignment.id)
        .join(User, Submission.student_id == User.id)
        .filter(Evaluation.programme_id == programme_id)
    )

    if user.role == ROLE_STUDENT:
        # Student sees ONLY published results for their own submissions or their snapshot group
        group_ids = [
            gm.group_id
            for gm in AssignmentGroupMember.query.filter_by(student_id=user.id).all()
        ]
        if group_ids:
            q = q.filter(
                Evaluation.status == "PUBLISHED",
                (Submission.student_id == user.id) | (Submission.group_id.in_(group_ids)),
            )
        else:
            q = q.filter(Evaluation.status == "PUBLISHED", Submission.student_id == user.id)
    elif user.role != ROLE_HR_ADMIN:
        allowed = get_accessible_batch_ids(user, programme_id=programme_id)
        q = q.filter(Submission.batch_id.in_(allowed)) if allowed else q.filter(False)

    rows = q.order_by(Evaluation.updated_at.desc()).all()
    items = []
    for ev, sub, asg, stu in rows:
        revisions = []
        if user.role != ROLE_STUDENT:
            rev_rows = (
                EvaluationRevisionLog.query.filter_by(evaluation_id=ev.id)
                .order_by(EvaluationRevisionLog.created_at.desc())
                .all()
            )
            revisions = [
                {
                    "previous_marks": r.previous_marks,
                    "new_marks": r.new_marks,
                    "previous_status": r.previous_status,
                    "new_status": r.new_status,
                    "revision_reason": r.revision_reason,
                    "created_at": r.created_at.isoformat(),
                }
                for r in rev_rows
            ]

        items.append(
            {
                "id": ev.id,
                "submission_id": sub.id,
                "assignment_id": asg.id,
                "assignment_title": asg.title,
                "assignment_type": asg.assignment_type,
                "max_marks": asg.max_marks,
                "student_id": stu.id,
                "student_name": stu.full_name,
                "marks": ev.marks,
                "feedback": ev.feedback,
                "status": ev.status,
                "published_at": ev.published_at.isoformat() if ev.published_at else None,
                "updated_at": ev.updated_at.isoformat(),
                "revisions": revisions,
            }
        )
    return jsonify({"evaluations": items}), 200
