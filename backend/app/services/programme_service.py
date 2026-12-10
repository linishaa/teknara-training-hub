from datetime import datetime, timezone
from sqlalchemy import func
from app.models.attendance import AttendanceRecord, ClassSession
from app.models.programme import Batch, Programme, StudentEnrolment
from app.security.rbac import ROLE_HR_ADMIN, get_accessible_batch_ids


def get_programme_card_summary(programme: Programme, user) -> dict:
    now = datetime.now(timezone.utc)
    allowed_batches = get_accessible_batch_ids(user, programme_id=programme.id)

    batch_q = Batch.query.filter_by(programme_id=programme.id)
    enrol_q = StudentEnrolment.query.filter_by(programme_id=programme.id, status="ACTIVE")
    session_q = ClassSession.query.filter(
        ClassSession.programme_id == programme.id,
        ClassSession.scheduled_start >= now,
        ClassSession.status == "SCHEDULED",
    )
    att_q = AttendanceRecord.query.filter_by(programme_id=programme.id)

    if user.role != ROLE_HR_ADMIN:
        if not allowed_batches:
            return {
                **programme.to_dict(),
                "total_students": 0,
                "active_batches": 0,
                "upcoming_sessions": 0,
                "attendance_summary": {
                    "present": 0,
                    "absent": 0,
                    "pending_review": 0,
                    "attendance_rate": 0.0,
                },
            }
        batch_q = batch_q.filter(Batch.id.in_(allowed_batches))
        enrol_q = enrol_q.filter(StudentEnrolment.batch_id.in_(allowed_batches))
        session_q = session_q.filter(ClassSession.batch_id.in_(allowed_batches))
        att_q = att_q.filter(AttendanceRecord.batch_id.in_(allowed_batches))

    active_batches = batch_q.filter_by(status="ACTIVE").count()
    total_students = enrol_q.with_entities(func.count(func.distinct(StudentEnrolment.student_id))).scalar() or 0
    upcoming_sessions = session_q.count()

    present_count = att_q.filter_by(status="PRESENT").count()
    absent_count = att_q.filter_by(status="ABSENT").count()
    pending_count = att_q.filter_by(status="PENDING_REVIEW").count()
    reviewed_total = present_count + absent_count
    rate = round((present_count / reviewed_total) * 100, 1) if reviewed_total > 0 else 0.0

    return {
        **programme.to_dict(),
        "total_students": total_students,
        "active_batches": active_batches,
        "upcoming_sessions": upcoming_sessions,
        "attendance_summary": {
            "present": present_count,
            "absent": absent_count,
            "pending_review": pending_count,
            "attendance_rate": rate,
        },
    }
