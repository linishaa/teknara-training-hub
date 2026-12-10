from datetime import datetime, timedelta, timezone
from flask import Blueprint, current_app, g, jsonify, request
from app.extensions import db
from app.models.attendance import (
    AttendanceCorrectionLog,
    AttendanceLink,
    AttendanceRecord,
    ClassSession,
)
from app.models.programme import Batch, Programme, StudentEnrolment
from app.models.user import User
from app.security import (
    ROLE_HR_ADMIN,
    ROLE_STUDENT,
    ROLE_TRAINER,
    ensure_batch_access,
    ensure_programme_access,
    generate_secure_token,
    get_accessible_batch_ids,
    hash_token,
    login_required,
    rate_limit,
    roles_required,
)
from app.services.audit_service import record_audit_log
from app.utils.validation import validate_non_empty_str

attendance_bp = Blueprint("attendance", __name__)


@attendance_bp.get("/api/sessions/<int:session_id>/attendance-links")
@login_required
@roles_required(ROLE_HR_ADMIN, ROLE_TRAINER)
def list_attendance_links(session_id: int):
    session_obj = ClassSession.query.get_or_404(session_id)
    ensure_batch_access(g.current_user, session_obj.batch_id)
    links = AttendanceLink.query.filter_by(session_id=session_id).order_by(AttendanceLink.created_at.desc()).all()
    return jsonify({"links": [l.to_dict() for l in links]}), 200


@attendance_bp.post("/api/sessions/<int:session_id>/attendance-link")
@login_required
@roles_required(ROLE_HR_ADMIN, ROLE_TRAINER)
def generate_attendance_link(session_id: int):
    session_obj = ClassSession.query.get_or_404(session_id)
    ensure_batch_access(g.current_user, session_obj.batch_id)

    data = request.get_json(silent=True) or {}
    expires_minutes = int(data.get("expires_in_minutes") or 120)
    expires_minutes = max(5, min(expires_minutes, 1440))

    raw_token = generate_secure_token(32)
    link = AttendanceLink(
        session_id=session_obj.id,
        created_by_id=g.current_user.id,
        token_hash=hash_token(raw_token),
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=expires_minutes),
    )
    db.session.add(link)
    db.session.commit()

    share_url = f"{current_app.config['APP_BASE_URL']}/attendance/{raw_token}"
    record_audit_log(
        g.current_user.id,
        "ATTENDANCE_LINK_CREATED",
        "attendance_link",
        entity_id=link.id,
        programme_id=session_obj.programme_id,
        details={"session_id": session_obj.id, "expires_minutes": expires_minutes},
    )
    return jsonify({"link": link.to_dict(), "share_url": share_url}), 201


@attendance_bp.post("/api/attendance-links/<int:link_id>/revoke")
@login_required
@roles_required(ROLE_HR_ADMIN, ROLE_TRAINER)
def revoke_attendance_link(link_id: int):
    link = AttendanceLink.query.get_or_404(link_id)
    session_obj = ClassSession.query.get_or_404(link.session_id)
    ensure_batch_access(g.current_user, session_obj.batch_id)

    link.is_revoked = True
    link.revoked_at = datetime.now(timezone.utc)
    db.session.commit()
    record_audit_log(
        g.current_user.id,
        "ATTENDANCE_LINK_REVOKED",
        "attendance_link",
        entity_id=link.id,
        programme_id=session_obj.programme_id,
    )
    return jsonify({"message": "Attendance link revoked."}), 200


def _validate_attendance_token(raw_token: str) -> tuple[AttendanceLink | None, ClassSession | None, str | None]:
    link = AttendanceLink.query.filter_by(token_hash=hash_token(raw_token)).first()
    if not link:
        return None, None, "Invalid attendance link."
    if link.is_revoked:
        return None, None, "This attendance link has been revoked."
    exp = link.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp <= datetime.now(timezone.utc):
        return None, None, "This attendance link has expired."
    session_obj = ClassSession.query.get(link.session_id)
    if not session_obj or session_obj.status == "CANCELLED":
        return None, None, "Class session is no longer active."
    return link, session_obj, None


@attendance_bp.get("/api/attendance/check-in/<token>")
@login_required
@rate_limit(max_requests=30, window_seconds=60, scope="attendance_preview")
def preview_attendance_checkin(token: str):
    link, session_obj, err = _validate_attendance_token(token)
    if err or not link or not session_obj:
        return jsonify({"error": err}), 404

    user = g.current_user
    if user.role != ROLE_STUDENT:
        return jsonify({"error": "Only enrolled students can mark attendance via check-in links."}), 403

    enrolment = StudentEnrolment.query.filter_by(
        student_id=user.id,
        programme_id=session_obj.programme_id,
        batch_id=session_obj.batch_id,
        status="ACTIVE",
    ).first()
    if not enrolment:
        return jsonify({"error": "You are not actively enrolled in this session's programme and batch."}), 403

    prog = Programme.query.get(session_obj.programme_id)
    batch = Batch.query.get(session_obj.batch_id)
    existing = AttendanceRecord.query.filter_by(session_id=session_obj.id, student_id=user.id).first()
    already_checked_in = bool(existing and existing.checked_in_at is not None)

    return jsonify(
        {
            "session": session_obj.to_dict(),
            "programme_name": prog.name if prog else "",
            "batch_name": batch.name if batch else "",
            "already_checked_in": already_checked_in,
            "current_status": existing.status if existing else "PENDING_REVIEW",
            "checked_in_at": existing.checked_in_at.isoformat() if existing and existing.checked_in_at else None,
        }
    ), 200


@attendance_bp.post("/api/attendance/check-in/<token>")
@login_required
@roles_required(ROLE_STUDENT)
@rate_limit(max_requests=15, window_seconds=60, scope="attendance_checkin")
def submit_attendance_checkin(token: str):
    link, session_obj, err = _validate_attendance_token(token)
    if err or not link or not session_obj:
        return jsonify({"error": err}), 400

    user = g.current_user
    enrolment = StudentEnrolment.query.filter_by(
        student_id=user.id,
        programme_id=session_obj.programme_id,
        batch_id=session_obj.batch_id,
        status="ACTIVE",
    ).first()
    if not enrolment:
        return jsonify({"error": "Access denied: active batch enrolment not found."}), 403

    record = AttendanceRecord.query.filter_by(session_id=session_obj.id, student_id=user.id).first()
    if record and record.checked_in_at is not None:
        return jsonify({"error": "Duplicate check-in prevented. Attendance already recorded."}), 409

    now = datetime.now(timezone.utc)
    ip_addr = request.headers.get("X-Forwarded-For", request.remote_addr or "")[:64]

    if not record:
        record = AttendanceRecord(
            session_id=session_obj.id,
            programme_id=session_obj.programme_id,
            batch_id=session_obj.batch_id,
            student_id=user.id,
            status="PRESENT",
            checked_in_at=now,
            check_in_ip=ip_addr,
        )
        db.session.add(record)
    else:
        record.status = "PRESENT"
        record.checked_in_at = now
        record.check_in_ip = ip_addr

    db.session.commit()
    record_audit_log(
        user.id,
        "ATTENDANCE_CHECKIN",
        "attendance_record",
        entity_id=record.id,
        programme_id=session_obj.programme_id,
        details={"session_id": session_obj.id},
    )
    return jsonify(
        {
            "message": "Attendance marked successfully.",
            "status": record.status,
            "checked_in_at": record.checked_in_at.isoformat(),
        }
    ), 200


@attendance_bp.get("/api/sessions/<int:session_id>/attendance")
@login_required
def get_session_attendance(session_id: int):
    session_obj = ClassSession.query.get_or_404(session_id)
    user = g.current_user
    ensure_batch_access(user, session_obj.batch_id)

    # Ensure every currently enrolled active student has at least a PENDING_REVIEW row (never auto-absent)
    if user.role in (ROLE_HR_ADMIN, ROLE_TRAINER):
        enrolled = StudentEnrolment.query.filter_by(batch_id=session_obj.batch_id, status="ACTIVE").all()
        existing_ids = {
            r.student_id for r in AttendanceRecord.query.filter_by(session_id=session_obj.id).all()
        }
        added = False
        for enr in enrolled:
            if enr.student_id not in existing_ids:
                db.session.add(
                    AttendanceRecord(
                        session_id=session_obj.id,
                        programme_id=session_obj.programme_id,
                        batch_id=session_obj.batch_id,
                        student_id=enr.student_id,
                        status="PENDING_REVIEW",
                    )
                )
                added = True
        if added:
            db.session.commit()

    q = (
        db.session.query(AttendanceRecord, User)
        .join(User, AttendanceRecord.student_id == User.id)
        .filter(AttendanceRecord.session_id == session_obj.id)
    )
    if user.role == ROLE_STUDENT:
        q = q.filter(AttendanceRecord.student_id == user.id)

    rows = q.order_by(User.full_name.asc()).all()
    records = []
    for rec, student in rows:
        corrections = (
            AttendanceCorrectionLog.query.filter_by(attendance_record_id=rec.id)
            .order_by(AttendanceCorrectionLog.created_at.desc())
            .all()
        )
        records.append(
            {
                "id": rec.id,
                "session_id": rec.session_id,
                "student_id": student.id,
                "student_name": student.full_name,
                "student_email": student.email,
                "status": rec.status,
                "checked_in_at": rec.checked_in_at.isoformat() if rec.checked_in_at else None,
                "reviewed_at": rec.reviewed_at.isoformat() if rec.reviewed_at else None,
                "notes": rec.notes,
                "correction_history": [
                    {
                        "previous_status": c.previous_status,
                        "new_status": c.new_status,
                        "reason": c.reason,
                        "created_at": c.created_at.isoformat(),
                    }
                    for c in corrections
                ],
            }
        )
    return jsonify({"session": session_obj.to_dict(), "records": records}), 200


@attendance_bp.patch("/api/attendance/records/<int:record_id>")
@login_required
@roles_required(ROLE_HR_ADMIN, ROLE_TRAINER)
def update_attendance_record(record_id: int):
    record = AttendanceRecord.query.get_or_404(record_id)
    ensure_batch_access(g.current_user, record.batch_id)
    data = request.get_json(silent=True) or {}

    new_status = data.get("status")
    if new_status not in ("PRESENT", "ABSENT", "PENDING_REVIEW"):
        return jsonify({"error": "Invalid status. Must be PRESENT, ABSENT, or PENDING_REVIEW."}), 400

    try:
        reason = validate_non_empty_str(data.get("reason") or "Trainer attendance review", "Reason", 500)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    prev_status = record.status
    record.status = new_status
    record.reviewed_by_id = g.current_user.id
    record.reviewed_at = datetime.now(timezone.utc)
    if "notes" in data:
        record.notes = (data.get("notes") or "").strip()[:500] or None

    if prev_status != new_status:
        db.session.add(
            AttendanceCorrectionLog(
                attendance_record_id=record.id,
                changed_by_id=g.current_user.id,
                previous_status=prev_status,
                new_status=new_status,
                reason=reason,
            )
        )

    db.session.commit()
    record_audit_log(
        g.current_user.id,
        "ATTENDANCE_REVIEWED",
        "attendance_record",
        entity_id=record.id,
        programme_id=record.programme_id,
        details={"previous_status": prev_status, "new_status": new_status, "reason": reason},
    )
    return jsonify({"message": "Attendance status updated.", "status": record.status}), 200


@attendance_bp.get("/api/programmes/<int:programme_id>/attendance/report")
@login_required
def programme_attendance_report(programme_id: int):
    user = g.current_user
    ensure_programme_access(user, programme_id)

    batch_id = request.args.get("batch_id", type=int)
    allowed = get_accessible_batch_ids(user, programme_id=programme_id)

    rec_q = AttendanceRecord.query.filter_by(programme_id=programme_id)
    if user.role == ROLE_STUDENT:
        rec_q = rec_q.filter_by(student_id=user.id)
    elif user.role != ROLE_HR_ADMIN:
        rec_q = rec_q.filter(AttendanceRecord.batch_id.in_(allowed)) if allowed else rec_q.filter(False)

    if batch_id:
        rec_q = rec_q.filter_by(batch_id=batch_id)

    records = rec_q.all()
    student_ids = {r.student_id for r in records}
    session_ids = {r.session_id for r in records}
    users_map = {u.id: u for u in User.query.filter(User.id.in_(student_ids)).all()} if student_ids else {}
    sessions_map = (
        {s.id: s for s in ClassSession.query.filter(ClassSession.id.in_(session_ids)).all()}
        if session_ids
        else {}
    )

    by_student: dict[int, dict] = {}
    for r in records:
        stu = users_map.get(r.student_id)
        if not stu:
            continue
        bucket = by_student.setdefault(
            stu.id,
            {
                "student_id": stu.id,
                "full_name": stu.full_name,
                "email": stu.email,
                "present": 0,
                "absent": 0,
                "pending_review": 0,
                "attendance_percentage": 0.0,
            },
        )
        if r.status == "PRESENT":
            bucket["present"] += 1
        elif r.status == "ABSENT":
            bucket["absent"] += 1
        else:
            bucket["pending_review"] += 1

    for bucket in by_student.values():
        reviewed = bucket["present"] + bucket["absent"]
        bucket["attendance_percentage"] = round((bucket["present"] / reviewed) * 100, 1) if reviewed > 0 else 0.0

    history = [
        {
            "id": r.id,
            "session_id": r.session_id,
            "session_topic": sessions_map[r.session_id].topic if r.session_id in sessions_map else "",
            "session_date": (
                sessions_map[r.session_id].scheduled_start.isoformat()
                if r.session_id in sessions_map
                else None
            ),
            "student_id": r.student_id,
            "student_name": users_map[r.student_id].full_name if r.student_id in users_map else "",
            "status": r.status,
            "checked_in_at": r.checked_in_at.isoformat() if r.checked_in_at else None,
        }
        for r in sorted(records, key=lambda x: x.updated_at, reverse=True)
    ]

    return jsonify(
        {
            "student_summary": sorted(by_student.values(), key=lambda x: x["full_name"]),
            "history": history,
        }
    ), 200
