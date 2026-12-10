from datetime import datetime, timedelta, timezone
from flask import Blueprint, current_app, g, jsonify, request
from app.extensions import db
from app.models.programme import StudentEnrolment, TrainerBatchAssignment
from app.models.user import PasswordResetToken, User
from app.security import (
    attach_session_cookies,
    clear_session_cookies,
    create_user_session,
    generate_secure_token,
    hash_password,
    hash_token,
    load_authenticated_user,
    login_required,
    needs_rehash,
    rate_limit,
    revoke_all_user_sessions,
    revoke_session,
    verify_password,
)
from app.services.audit_service import record_audit_log
from app.utils.email import send_email
from app.utils.validation import validate_email, validate_non_empty_str

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.post("/login")
@rate_limit(max_requests=15, window_seconds=60, scope="auth_login")
def login():
    data = request.get_json(silent=True) or {}
    try:
        email = validate_email(data.get("email", ""))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    password = data.get("password") or ""
    user = User.query.filter_by(email=email).first()
    if not user or not user.is_active or not verify_password(user.password_hash, password):
        record_audit_log(None, "LOGIN_FAILED", "user", details={"email": email})
        return jsonify({"error": "Invalid email or password."}), 401

    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
        db.session.commit()

    raw_token, csrf_token, _ = create_user_session(user)
    record_audit_log(user.id, "LOGIN_SUCCESS", "user", entity_id=user.id)

    resp = jsonify({"user": _serialize_user_context(user), "csrf_token": csrf_token})
    return attach_session_cookies(resp, raw_token, csrf_token)


@auth_bp.post("/logout")
@login_required
def logout():
    user = g.current_user
    revoke_session(g.current_session)
    record_audit_log(user.id, "LOGOUT", "user", entity_id=user.id)
    resp = jsonify({"message": "Signed out successfully."})
    return clear_session_cookies(resp)


@auth_bp.get("/me")
def me():
    user, sess = load_authenticated_user()
    if not user or not sess:
        return jsonify({"user": None}), 200
    return jsonify({"user": _serialize_user_context(user), "csrf_token": sess.csrf_token}), 200


@auth_bp.post("/revoke-sessions")
@login_required
def revoke_sessions():
    user = g.current_user
    count = revoke_all_user_sessions(user.id)
    record_audit_log(user.id, "REVOKE_ALL_SESSIONS", "user", entity_id=user.id, details={"count": count})
    resp = jsonify({"message": f"Revoked {count} active session(s). Please sign in again."})
    return clear_session_cookies(resp)


@auth_bp.post("/change-password")
@login_required
def change_password():
    user = g.current_user
    data = request.get_json(silent=True) or {}
    current_password = data.get("current_password") or ""
    new_password = data.get("new_password") or ""

    if not verify_password(user.password_hash, current_password):
        return jsonify({"error": "Current password is incorrect."}), 400
    try:
        user.password_hash = hash_password(new_password)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    db.session.commit()
    revoke_all_user_sessions(user.id)
    raw_token, csrf_token, _ = create_user_session(user)
    record_audit_log(user.id, "PASSWORD_CHANGED", "user", entity_id=user.id)
    resp = jsonify({"message": "Password updated successfully.", "csrf_token": csrf_token})
    return attach_session_cookies(resp, raw_token, csrf_token)


@auth_bp.post("/forgot-password")
@rate_limit(max_requests=8, window_seconds=60, scope="auth_forgot")
def forgot_password():
    data = request.get_json(silent=True) or {}
    try:
        email = validate_email(data.get("email", ""))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    user = User.query.filter_by(email=email, is_active=True).first()
    if user:
        raw_token = generate_secure_token(32)
        reset_entry = PasswordResetToken(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=30),
        )
        db.session.add(reset_entry)
        db.session.commit()

        reset_url = f"{current_app.config['APP_BASE_URL']}/reset-password?token={raw_token}"
        sent, _ = send_email(
            user.email,
            "Teknara Training Hub — Password Reset",
            (
                f"Hello {user.full_name},\n\n"
                f"Use the link below within 30 minutes to reset your password:\n{reset_url}\n\n"
                "If you did not request this, you can safely ignore this email."
            ),
        )
        record_audit_log(user.id, "PASSWORD_RESET_REQUESTED", "user", entity_id=user.id, details={"email_sent": sent})

    return jsonify(
        {
            "message": "If an account exists for that email, a password reset link has been sent."
        }
    ), 200


@auth_bp.post("/reset-password")
@rate_limit(max_requests=10, window_seconds=60, scope="auth_reset")
def reset_password():
    data = request.get_json(silent=True) or {}
    try:
        raw_token = validate_non_empty_str(data.get("token"), "Reset token", max_len=256)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    new_password = data.get("new_password") or ""
    token_entry = PasswordResetToken.query.filter_by(token_hash=hash_token(raw_token)).first()
    now = datetime.now(timezone.utc)

    if not token_entry or token_entry.used_at is not None:
        return jsonify({"error": "Invalid or already used reset token."}), 400

    exp = token_entry.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp <= now:
        return jsonify({"error": "Reset token has expired."}), 400

    user = User.query.get(token_entry.user_id)
    if not user or not user.is_active:
        return jsonify({"error": "Account unavailable."}), 400

    try:
        user.password_hash = hash_password(new_password)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    token_entry.used_at = now
    db.session.commit()
    revoke_all_user_sessions(user.id)
    record_audit_log(user.id, "PASSWORD_RESET_COMPLETED", "user", entity_id=user.id)
    return jsonify({"message": "Password has been reset. You may now sign in."}), 200


def _serialize_user_context(user: User) -> dict:
    payload = user.to_dict()
    if user.role == "TRAINER":
        assignments = TrainerBatchAssignment.query.filter_by(trainer_id=user.id).all()
        payload["assigned_programme_ids"] = sorted({a.programme_id for a in assignments})
        payload["assigned_batch_ids"] = sorted({a.batch_id for a in assignments})
    elif user.role == "STUDENT":
        enrolments = StudentEnrolment.query.filter_by(student_id=user.id, status="ACTIVE").all()
        payload["enrolled_programme_ids"] = sorted({e.programme_id for e in enrolments})
        payload["enrolled_batch_ids"] = sorted({e.batch_id for e in enrolments})
    return payload
