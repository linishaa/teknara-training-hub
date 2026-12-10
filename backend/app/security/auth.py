from datetime import datetime, timedelta, timezone
from functools import wraps
from flask import current_app, g, jsonify, request
from app.extensions import db
from app.models.user import User, UserSession
from app.security.tokens import constant_time_equals, generate_secure_token, hash_token


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def create_user_session(user: User) -> tuple[str, str, UserSession]:
    """Create a new DB-backed session and return (raw_session_token, csrf_token, session_obj)."""
    raw_token = generate_secure_token(32)
    csrf_token = generate_secure_token(24)
    ttl_hours = current_app.config.get("SESSION_TTL_HOURS", 12)
    expires_at = _utcnow() + timedelta(hours=ttl_hours)

    session_obj = UserSession(
        user_id=user.id,
        token_hash=hash_token(raw_token),
        csrf_token=csrf_token,
        ip_address=request.headers.get("X-Forwarded-For", request.remote_addr or "")[:64],
        user_agent=(request.user_agent.string if request.user_agent else "")[:512],
        expires_at=expires_at,
    )
    user.last_login_at = _utcnow()
    db.session.add(session_obj)
    db.session.commit()
    return raw_token, csrf_token, session_obj


def attach_session_cookies(response, raw_token: str, csrf_token: str):
    ttl_seconds = current_app.config.get("SESSION_TTL_HOURS", 12) * 3600
    secure = current_app.config.get("SESSION_COOKIE_SECURE", False)
    samesite = current_app.config.get("SESSION_COOKIE_SAMESITE", "Lax")

    response.set_cookie(
        current_app.config["SESSION_COOKIE_NAME"],
        raw_token,
        max_age=ttl_seconds,
        httponly=True,
        secure=secure,
        samesite=samesite,
        path="/",
    )
    response.set_cookie(
        current_app.config["CSRF_COOKIE_NAME"],
        csrf_token,
        max_age=ttl_seconds,
        httponly=False,  # Readable by SPA JS to echo in X-CSRF-Token header
        secure=secure,
        samesite=samesite,
        path="/",
    )
    return response


def clear_session_cookies(response):
    response.delete_cookie(current_app.config["SESSION_COOKIE_NAME"], path="/")
    response.delete_cookie(current_app.config["CSRF_COOKIE_NAME"], path="/")
    return response


def load_authenticated_user() -> tuple[User | None, UserSession | None]:
    raw_token = request.cookies.get(current_app.config["SESSION_COOKIE_NAME"])
    if not raw_token:
        return None, None
    token_digest = hash_token(raw_token)
    now = _utcnow()
    session_obj = UserSession.query.filter_by(token_hash=token_digest).first()
    if not session_obj or session_obj.revoked_at is not None:
        return None, None
    expires_at = session_obj.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= now:
        return None, None
    user = User.query.get(session_obj.user_id)
    if not user or not user.is_active:
        return None, None
    return user, session_obj


def revoke_session(session_obj: UserSession) -> None:
    session_obj.revoked_at = _utcnow()
    db.session.commit()


def revoke_all_user_sessions(user_id: int) -> int:
    now = _utcnow()
    active_sessions = UserSession.query.filter_by(user_id=user_id, revoked_at=None).all()
    for sess in active_sessions:
        sess.revoked_at = now
    db.session.commit()
    return len(active_sessions)


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user, session_obj = load_authenticated_user()
        if not user or not session_obj:
            return jsonify({"error": "Authentication required."}), 401

        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            header_csrf = request.headers.get("X-CSRF-Token", "")
            cookie_csrf = request.cookies.get(current_app.config["CSRF_COOKIE_NAME"], "")
            if (
                not header_csrf
                or not cookie_csrf
                or not constant_time_equals(header_csrf, session_obj.csrf_token)
                or not constant_time_equals(cookie_csrf, session_obj.csrf_token)
            ):
                return jsonify({"error": "Invalid or missing CSRF token."}), 403

        g.current_user = user
        g.current_session = session_obj
        return fn(*args, **kwargs)

    return wrapper
