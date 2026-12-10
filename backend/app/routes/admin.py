from flask import Blueprint, g, jsonify, request
from app.extensions import db
from app.models.system import AppSetting, AuditLog
from app.models.user import User
from app.security import (
    ROLE_HR_ADMIN,
    ROLE_TRAINER,
    hash_password,
    login_required,
    revoke_all_user_sessions,
    roles_required,
)
from app.services.audit_service import record_audit_log
from app.utils.email import get_smtp_config, send_email
from app.utils.validation import validate_email, validate_non_empty_str

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")

ALLOWED_SETTING_KEYS = {
    "org_name",
    "smtp_host",
    "smtp_port",
    "smtp_username",
    "smtp_password",
    "smtp_use_tls",
    "smtp_from_email",
    "smtp_from_name",
}


@admin_bp.get("/users")
@login_required
@roles_required(ROLE_HR_ADMIN)
def list_users():
    role_filter = request.args.get("role")
    q = User.query
    if role_filter:
        q = q.filter_by(role=role_filter)
    users = q.order_by(User.created_at.desc()).all()
    return jsonify({"users": [u.to_dict() for u in users]}), 200


@admin_bp.post("/users")
@login_required
@roles_required(ROLE_HR_ADMIN)
def create_staff_user():
    data = request.get_json(silent=True) or {}
    try:
        full_name = validate_non_empty_str(data.get("full_name"), "Full name", 150)
        email = validate_email(data.get("email", ""))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    role = data.get("role", ROLE_TRAINER)
    if role not in (ROLE_HR_ADMIN, ROLE_TRAINER):
        return jsonify({"error": "Only HR_ADMIN or TRAINER accounts can be created here."}), 400

    if User.query.filter_by(email=email).first():
        return jsonify({"error": "A user with that email already exists."}), 409

    try:
        pw_hash = hash_password(data.get("password") or "")
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    user = User(
        full_name=full_name,
        email=email,
        phone=(data.get("phone") or "").strip()[:30] or None,
        password_hash=pw_hash,
        role=role,
        is_active=True,
    )
    db.session.add(user)
    db.session.commit()
    record_audit_log(
        g.current_user.id, "STAFF_USER_CREATED", "user", entity_id=user.id, details={"role": role}
    )
    return jsonify({"user": user.to_dict()}), 201


@admin_bp.patch("/users/<int:user_id>")
@login_required
@roles_required(ROLE_HR_ADMIN)
def update_user_status(user_id: int):
    user = User.query.get_or_404(user_id)
    data = request.get_json(silent=True) or {}
    if "is_active" in data:
        user.is_active = bool(data["is_active"])
        if not user.is_active:
            revoke_all_user_sessions(user.id)
    if "full_name" in data and data["full_name"]:
        user.full_name = data["full_name"].strip()[:150]
    db.session.commit()
    record_audit_log(
        g.current_user.id,
        "USER_UPDATED",
        "user",
        entity_id=user.id,
        details={"is_active": user.is_active},
    )
    return jsonify({"user": user.to_dict()}), 200


@admin_bp.get("/settings")
@login_required
@roles_required(ROLE_HR_ADMIN)
def get_settings():
    cfg = get_smtp_config()
    org_setting = AppSetting.query.get("org_name")
    return jsonify(
        {
            "settings": {
                "org_name": org_setting.value if org_setting else "TEKNARA IT SOLUTIONS",
                "smtp_host": cfg["host"],
                "smtp_port": str(cfg["port"]),
                "smtp_username": cfg["username"],
                "smtp_password_set": bool(cfg["password"]),
                "smtp_use_tls": "true" if cfg["use_tls"] else "false",
                "smtp_from_email": cfg["from_email"],
                "smtp_from_name": cfg["from_name"],
            }
        }
    ), 200


@admin_bp.put("/settings")
@login_required
@roles_required(ROLE_HR_ADMIN)
def update_settings():
    data = request.get_json(silent=True) or {}
    for key, val in data.items():
        if key not in ALLOWED_SETTING_KEYS:
            continue
        if key == "smtp_password" and (val is None or val == ""):
            continue
        row = AppSetting.query.get(key)
        if row:
            row.value = str(val)
            row.updated_by_id = g.current_user.id
        else:
            db.session.add(AppSetting(key=key, value=str(val), updated_by_id=g.current_user.id))
    db.session.commit()
    record_audit_log(g.current_user.id, "SETTINGS_UPDATED", "app_setting")
    return jsonify({"message": "Application settings saved."}), 200


@admin_bp.post("/settings/test-smtp")
@login_required
@roles_required(ROLE_HR_ADMIN)
def test_smtp():
    data = request.get_json(silent=True) or {}
    target_email = data.get("to_email") or g.current_user.email
    ok, msg = send_email(
        target_email,
        "Teknara Training Hub — SMTP Test",
        "This is a test email from Teknara Training Hub confirming your SMTP configuration.",
    )
    if not ok:
        return jsonify({"error": msg}), 400
    return jsonify({"message": f"Test email sent to {target_email}."}), 200


@admin_bp.get("/audit-logs")
@login_required
@roles_required(ROLE_HR_ADMIN)
def list_audit_logs():
    logs = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(100).all()
    actor_ids = {l.actor_id for l in logs if l.actor_id}
    actor_map = {u.id: u for u in User.query.filter(User.id.in_(actor_ids)).all()} if actor_ids else {}

    return jsonify(
        {
            "logs": [
                {
                    "id": l.id,
                    "actor_name": actor_map[l.actor_id].full_name if l.actor_id in actor_map else "System / Public",
                    "action": l.action,
                    "entity_type": l.entity_type,
                    "entity_id": l.entity_id,
                    "programme_id": l.programme_id,
                    "details": l.details,
                    "ip_address": l.ip_address,
                    "created_at": l.created_at.isoformat(),
                }
                for l in logs
            ]
        }
    ), 200
