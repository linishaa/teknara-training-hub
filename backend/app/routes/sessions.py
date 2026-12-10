from datetime import datetime, timezone
from flask import Blueprint, g, jsonify, request
from app.extensions import db
from app.models.attendance import AttendanceRecord, ClassSession
from app.models.programme import Batch, StudentEnrolment
from app.models.user import User
from app.security import (
    ROLE_HR_ADMIN,
    ROLE_TRAINER,
    ensure_batch_access,
    ensure_programme_access,
    get_accessible_batch_ids,
    login_required,
    roles_required,
)
from app.services.audit_service import record_audit_log
from app.utils.validation import parse_iso_datetime, validate_non_empty_str

sessions_bp = Blueprint("sessions", __name__)


@sessions_bp.get("/api/programmes/<int:programme_id>/sessions")
@login_required
def list_sessions(programme_id: int):
    user = g.current_user
    ensure_programme_access(user, programme_id)

    q = ClassSession.query.filter_by(programme_id=programme_id)
    if user.role != ROLE_HR_ADMIN:
        allowed = get_accessible_batch_ids(user, programme_id=programme_id)
        q = q.filter(ClassSession.batch_id.in_(allowed)) if allowed else q.filter(False)

    batch_id = request.args.get("batch_id", type=int)
    if batch_id:
        q = q.filter_by(batch_id=batch_id)

    sessions = q.order_by(ClassSession.scheduled_start.desc()).all()
    batch_map = {b.id: b for b in Batch.query.filter_by(programme_id=programme_id).all()}
    trainer_map = {u.id: u for u in User.query.filter(User.id.in_({s.trainer_id for s in sessions})).all()} if sessions else {}

    now = datetime.now(timezone.utc)
    items = []
    for s in sessions:
        present_cnt = AttendanceRecord.query.filter_by(session_id=s.id, status="PRESENT").count()
        absent_cnt = AttendanceRecord.query.filter_by(session_id=s.id, status="ABSENT").count()
        pending_cnt = AttendanceRecord.query.filter_by(session_id=s.id, status="PENDING_REVIEW").count()
        start_dt = s.scheduled_start
        if start_dt.tzinfo is None:
            start_dt = start_dt.replace(tzinfo=timezone.utc)

        items.append(
            {
                **s.to_dict(),
                "batch_name": batch_map[s.batch_id].name if s.batch_id in batch_map else "",
                "trainer_name": trainer_map[s.trainer_id].full_name if s.trainer_id in trainer_map else "",
                "is_upcoming": start_dt >= now and s.status == "SCHEDULED",
                "attendance_counts": {
                    "present": present_cnt,
                    "absent": absent_cnt,
                    "pending_review": pending_cnt,
                },
            }
        )
    return jsonify({"sessions": items}), 200


@sessions_bp.post("/api/programmes/<int:programme_id>/sessions")
@login_required
@roles_required(ROLE_HR_ADMIN, ROLE_TRAINER)
def create_session(programme_id: int):
    ensure_programme_access(g.current_user, programme_id)
    data = request.get_json(silent=True) or {}
    try:
        topic = validate_non_empty_str(data.get("topic"), "Topic", 200)
        scheduled_start = parse_iso_datetime(data.get("scheduled_start"), "scheduled_start")
        scheduled_end = parse_iso_datetime(data.get("scheduled_end"), "scheduled_end")
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    if scheduled_end <= scheduled_start:
        return jsonify({"error": "End time must be after start time."}), 400

    batch_id = data.get("batch_id")
    if not batch_id:
        return jsonify({"error": "batch_id is required."}), 400
    batch = ensure_batch_access(g.current_user, int(batch_id))
    if batch.programme_id != programme_id:
        return jsonify({"error": "Batch does not belong to this programme."}), 400

    session_obj = ClassSession(
        programme_id=programme_id,
        batch_id=batch.id,
        trainer_id=g.current_user.id,
        topic=topic,
        description=(data.get("description") or "").strip()[:2000] or None,
        scheduled_start=scheduled_start,
        scheduled_end=scheduled_end,
        status="SCHEDULED",
    )
    db.session.add(session_obj)
    db.session.flush()

    # Initialize PENDING_REVIEW attendance rows for all active enrolled students (never auto-absent)
    enrolled = StudentEnrolment.query.filter_by(batch_id=batch.id, status="ACTIVE").all()
    for enr in enrolled:
        db.session.add(
            AttendanceRecord(
                session_id=session_obj.id,
                programme_id=programme_id,
                batch_id=batch.id,
                student_id=enr.student_id,
                status="PENDING_REVIEW",
            )
        )

    db.session.commit()
    record_audit_log(
        g.current_user.id,
        "SESSION_CREATED",
        "class_session",
        entity_id=session_obj.id,
        programme_id=programme_id,
        details={"batch_id": batch.id, "topic": topic},
    )
    return jsonify({"session": session_obj.to_dict()}), 201


@sessions_bp.patch("/api/programmes/<int:programme_id>/sessions/<int:session_id>")
@login_required
@roles_required(ROLE_HR_ADMIN, ROLE_TRAINER)
def update_session(programme_id: int, session_id: int):
    session_obj = ClassSession.query.filter_by(id=session_id, programme_id=programme_id).first_or_404()
    ensure_batch_access(g.current_user, session_obj.batch_id)
    data = request.get_json(silent=True) or {}

    if "topic" in data and data["topic"]:
        session_obj.topic = data["topic"].strip()[:200]
    if "description" in data:
        session_obj.description = (data["description"] or "").strip()[:2000] or None
    if "scheduled_start" in data and data["scheduled_start"]:
        session_obj.scheduled_start = parse_iso_datetime(data["scheduled_start"], "scheduled_start")
    if "scheduled_end" in data and data["scheduled_end"]:
        session_obj.scheduled_end = parse_iso_datetime(data["scheduled_end"], "scheduled_end")
    if "status" in data and data["status"] in ("SCHEDULED", "COMPLETED", "CANCELLED"):
        session_obj.status = data["status"]

    db.session.commit()
    record_audit_log(
        g.current_user.id,
        "SESSION_UPDATED",
        "class_session",
        entity_id=session_obj.id,
        programme_id=programme_id,
    )
    return jsonify({"session": session_obj.to_dict()}), 200
