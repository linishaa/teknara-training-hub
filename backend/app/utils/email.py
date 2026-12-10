from email.message import EmailMessage
import smtplib
from flask import current_app
from app.models.system import AppSetting


def get_smtp_config() -> dict:
    settings = {row.key: row.value for row in AppSetting.query.all()}
    return {
        "host": settings.get("smtp_host") or current_app.config.get("SMTP_HOST", ""),
        "port": int(settings.get("smtp_port") or current_app.config.get("SMTP_PORT", 587)),
        "username": settings.get("smtp_username") or current_app.config.get("SMTP_USERNAME", ""),
        "password": settings.get("smtp_password") or current_app.config.get("SMTP_PASSWORD", ""),
        "use_tls": (settings.get("smtp_use_tls") or str(current_app.config.get("SMTP_USE_TLS", True))).lower() == "true",
        "from_email": settings.get("smtp_from_email") or current_app.config.get("SMTP_FROM_EMAIL", "noreply@teknara.local"),
        "from_name": settings.get("smtp_from_name") or current_app.config.get("SMTP_FROM_NAME", "Teknara Training Hub"),
    }


def send_email(to_email: str, subject: str, body_text: str) -> tuple[bool, str]:
    cfg = get_smtp_config()
    if not cfg["host"]:
        return False, "SMTP host is not configured."

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"{cfg['from_name']} <{cfg['from_email']}>"
    msg["To"] = to_email
    msg.set_content(body_text)

    try:
        with smtplib.SMTP(cfg["host"], cfg["port"], timeout=10) as server:
            if cfg["use_tls"]:
                server.starttls()
            if cfg["username"] and cfg["password"]:
                server.login(cfg["username"], cfg["password"])
            server.send_message(msg)
        return True, "Email sent."
    except Exception as exc:
        return False, str(exc)
