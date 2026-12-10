from functools import wraps
from flask import abort, g, jsonify
from app.models.programme import Batch, StudentEnrolment, TrainerBatchAssignment

ROLE_HR_ADMIN = "HR_ADMIN"
ROLE_TRAINER = "TRAINER"
ROLE_STUDENT = "STUDENT"


def roles_required(*allowed_roles: str):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = getattr(g, "current_user", None)
            if not user:
                return jsonify({"error": "Authentication required."}), 401
            if user.role not in allowed_roles:
                return jsonify({"error": "You do not have permission to perform this action."}), 403
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def get_accessible_programme_ids(user) -> list[int] | None:
    """Return None for HR_ADMIN (unrestricted) or list of permitted programme IDs."""
    if user.role == ROLE_HR_ADMIN:
        return None
    if user.role == ROLE_TRAINER:
        rows = TrainerBatchAssignment.query.filter_by(trainer_id=user.id).all()
        return sorted({r.programme_id for r in rows})
    if user.role == ROLE_STUDENT:
        rows = StudentEnrolment.query.filter_by(student_id=user.id, status="ACTIVE").all()
        return sorted({r.programme_id for r in rows})
    return []


def get_accessible_batch_ids(user, programme_id: int | None = None) -> list[int] | None:
    """Return None for HR_ADMIN or list of permitted batch IDs."""
    if user.role == ROLE_HR_ADMIN:
        return None
    if user.role == ROLE_TRAINER:
        q = TrainerBatchAssignment.query.filter_by(trainer_id=user.id)
        if programme_id is not None:
            q = q.filter_by(programme_id=programme_id)
        return sorted({r.batch_id for r in q.all()})
    if user.role == ROLE_STUDENT:
        q = StudentEnrolment.query.filter_by(student_id=user.id, status="ACTIVE")
        if programme_id is not None:
            q = q.filter_by(programme_id=programme_id)
        return sorted({r.batch_id for r in q.all()})
    return []


def ensure_programme_access(user, programme_id: int) -> None:
    if user.role == ROLE_HR_ADMIN:
        return
    allowed = get_accessible_programme_ids(user)
    if allowed is None or programme_id not in allowed:
        abort(403, description="Access denied for this programme.")


def ensure_batch_access(user, batch_id: int) -> Batch:
    batch = Batch.query.get_or_404(batch_id)
    if user.role == ROLE_HR_ADMIN:
        return batch
    allowed = get_accessible_batch_ids(user, programme_id=batch.programme_id)
    if allowed is None or batch.id not in allowed:
        abort(403, description="Access denied for this batch.")
    return batch
