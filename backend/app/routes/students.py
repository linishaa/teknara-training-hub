from datetime import datetime, timedelta, timezone
from flask import Blueprint, current_app, g, jsonify, request
from app.extensions import db
from app.models.enrolment_link import EnrolmentLink, EnrolmentRequest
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
    hash_password,
    hash_token,
    login_required,
    rate_limit,
    roles_required,
)
from app.services.audit_service import record_audit_log
from app.utils.email import send_email
from app.utils.validation import validate_email, validate_non_empty_str

students_bp = Blueprint("students", __name__)


@students_bp.get("/api/programmes/<int:programme_id>/students")
@login_required
def list_students(programme_id: int):
    user = g.current_user
    ensure_programme_access(user, programme_id)

    q = (
        db.session.query(StudentEnrolment, User, Batch)
        .join(User, StudentEnrolment.student_id == User.id)
        .join(Batch, StudentEnrolment.batch_id == Batch.id)
        .filter(StudentEnrolment.programme_id == programme_id)
    )
    if user.role != ROLE_HR_ADMIN:
        allowed = get_accessible_batch_ids(user, programme_id=programme_id)
        q = q.filter(StudentEnrolment.batch_id.in_(allowed)) if allowed else q.filter(False)

    batch_filter = request.args.get("batch_id", type=int)
    if batch_filter:
        q = q.filter(StudentEnrolment.batch_id == batch_filter)

    rows = q.order_by(User.full_name.asc()).all()
    students = [
        {
            "enrolment_id": enr.id,
            "student_id": stu.id,
            "full_name": stu.full_name,
            "email": stu.email,
            "phone": stu.phone,
            "batch_id": batch.id,
            "batch_name": batch.name,
            "batch_code": batch.code,
            "status": enr.status,
            "enrolment_source": enr.enrolment_source,
            "enrolled_at": enr.enrolled_at.isoformat(),
        }
        for enr, stu, batch in rows
    ]
    return jsonify({"students": students}), 200


@students_bp.post("/api/programmes/<int:programme_id>/students/manual")
@login_required
@roles_required(ROLE_HR_ADMIN, ROLE_TRAINER)
def manual_add_student(programme_id: int):
    ensure_programme_access(g.current_user, programme_id)
    data = request.get_json(silent=True) or {}
    try:
        full_name = validate_non_empty_str(data.get("full_name"), "Full name", 150)
        email = validate_email(data.get("email", ""))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    batch_id = data.get("batch_id")
    if not batch_id:
        return jsonify({"error": "Batch is required."}), 400
    batch = ensure_batch_access(g.current_user, int(batch_id))
    if batch.programme_id != programme_id:
        return jsonify({"error": "Batch does not belong to this programme."}), 400

    user = User.query.filter_by(email=email).first()
    temp_password = None
    if not user:
        temp_password = data.get("password") or generate_secure_token(10)
        user = User(
            full_name=full_name,
            email=email,
            phone=(data.get("phone") or "").strip()[:30] or None,
            password_hash=hash_password(temp_password),
            role=ROLE_STUDENT,
            is_active=True,
        )
        db.session.add(user)
        db.session.flush()
    elif user.role != ROLE_STUDENT:
        return jsonify({"error": "This email belongs to a non-student account."}), 409

    if StudentEnrolment.query.filter_by(student_id=user.id, batch_id=batch.id).first():
        return jsonify({"error": "Student is already enrolled in this batch."}), 409

    enrolment = StudentEnrolment(
        student_id=user.id,
        programme_id=programme_id,
        batch_id=batch.id,
        status="ACTIVE",
        enrolment_source="MANUAL",
    )
    db.session.add(enrolment)
    db.session.commit()

    if temp_password:
        send_email(
            user.email,
            "Welcome to Teknara Training Hub",
            (
                f"Hello {user.full_name},\n\n"
                f"You have been enrolled in {batch.name}.\n"
                f"Sign in at: {current_app.config['APP_BASE_URL']}/login\n"
                f"Email: {user.email}\n"
                f"Temporary Password: {temp_password}\n\n"
                "Please change your password after signing in."
            ),
        )

    record_audit_log(
        g.current_user.id,
        "STUDENT_MANUAL_ADDED",
        "student_enrolment",
        entity_id=enrolment.id,
        programme_id=programme_id,
        details={"student_id": user.id, "batch_id": batch.id},
    )
    return jsonify({"message": "Student enrolled successfully.", "student": user.to_dict()}), 201


@students_bp.get("/api/programmes/<int:programme_id>/enrolment-links")
@login_required
@roles_required(ROLE_HR_ADMIN, ROLE_TRAINER)
def list_enrolment_links(programme_id: int):
    ensure_programme_access(g.current_user, programme_id)
    q = EnrolmentLink.query.filter_by(programme_id=programme_id)
    if g.current_user.role != ROLE_HR_ADMIN:
        allowed = get_accessible_batch_ids(g.current_user, programme_id=programme_id)
        q = q.filter(EnrolmentLink.batch_id.in_(allowed)) if allowed else q.filter(False)

    links = q.order_by(EnrolmentLink.created_at.desc()).all()
    batch_map = {b.id: b for b in Batch.query.filter_by(programme_id=programme_id).all()}
    return jsonify(
        {
            "links": [
                {
                    **lnk.to_dict(),
                    "batch_name": batch_map[lnk.batch_id].name if lnk.batch_id in batch_map else "",
                }
                for lnk in links
            ]
        }
    ), 200


@students_bp.post("/api/programmes/<int:programme_id>/enrolment-links")
@login_required
@roles_required(ROLE_HR_ADMIN, ROLE_TRAINER)
def generate_enrolment_link(programme_id: int):
    ensure_programme_access(g.current_user, programme_id)
    data = request.get_json(silent=True) or {}
    batch_id = data.get("batch_id")
    if not batch_id:
        return jsonify({"error": "batch_id is required."}), 400
    batch = ensure_batch_access(g.current_user, int(batch_id))
    if batch.programme_id != programme_id:
        return jsonify({"error": "Batch does not belong to this programme."}), 400

    expires_hours = int(data.get("expires_in_hours") or 72)
    expires_hours = max(1, min(expires_hours, 720))
    max_uses = data.get("max_uses")
    max_uses = int(max_uses) if max_uses else None

    raw_token = generate_secure_token(32)
    link = EnrolmentLink(
        programme_id=programme_id,
        batch_id=batch.id,
        created_by_id=g.current_user.id,
        token_hash=hash_token(raw_token),
        label=(data.get("label") or f"{batch.name} Enrolment")[:120],
        expires_at=datetime.now(timezone.utc) + timedelta(hours=expires_hours),
        max_uses=max_uses,
    )
    db.session.add(link)
    db.session.commit()

    share_url = f"{current_app.config['APP_BASE_URL']}/enrol/{raw_token}"
    record_audit_log(
        g.current_user.id,
        "ENROLMENT_LINK_CREATED",
        "enrolment_link",
        entity_id=link.id,
        programme_id=programme_id,
        details={"batch_id": batch.id, "expires_hours": expires_hours},
    )
    return jsonify({"link": link.to_dict(), "share_url": share_url}), 201


@students_bp.post("/api/programmes/<int:programme_id>/enrolment-links/<int:link_id>/revoke")
@login_required
@roles_required(ROLE_HR_ADMIN, ROLE_TRAINER)
def revoke_enrolment_link(programme_id: int, link_id: int):
    link = EnrolmentLink.query.filter_by(id=link_id, programme_id=programme_id).first_or_404()
    ensure_batch_access(g.current_user, link.batch_id)
    link.is_revoked = True
    link.revoked_at = datetime.now(timezone.utc)
    db.session.commit()
    record_audit_log(
        g.current_user.id, "ENROLMENT_LINK_REVOKED", "enrolment_link", entity_id=link.id, programme_id=programme_id
    )
    return jsonify({"message": "Enrolment link revoked."}), 200


@students_bp.get("/api/programmes/<int:programme_id>/enrolment-requests")
@login_required
@roles_required(ROLE_HR_ADMIN, ROLE_TRAINER)
def list_enrolment_requests(programme_id: int):
    ensure_programme_access(g.current_user, programme_id)
    q = EnrolmentRequest.query.filter_by(programme_id=programme_id)
    if g.current_user.role != ROLE_HR_ADMIN:
        allowed = get_accessible_batch_ids(g.current_user, programme_id=programme_id)
        q = q.filter(EnrolmentRequest.batch_id.in_(allowed)) if allowed else q.filter(False)

    reqs = q.order_by(EnrolmentRequest.created_at.desc()).all()
    batch_map = {b.id: b for b in Batch.query.filter_by(programme_id=programme_id).all()}
    return jsonify(
        {
            "requests": [
                {
                    **r.to_dict(),
                    "batch_name": batch_map[r.batch_id].name if r.batch_id in batch_map else "",
                }
                for r in reqs
            ]
        }
    ), 200


@students_bp.post("/api/programmes/<int:programme_id>/enrolment-requests/<int:req_id>/approve")
@login_required
@roles_required(ROLE_HR_ADMIN, ROLE_TRAINER)
def approve_enrolment_request(programme_id: int, req_id: int):
    req = EnrolmentRequest.query.filter_by(id=req_id, programme_id=programme_id).first_or_404()
    ensure_batch_access(g.current_user, req.batch_id)
    if req.status != "PENDING":
        return jsonify({"error": f"Request has already been {req.status.lower()}."}), 409

    user = User.query.filter_by(email=req.email).first()
    temp_password = None
    if not user:
        temp_password = generate_secure_token(10)
        user = User(
            full_name=req.full_name,
            email=req.email,
            phone=req.phone,
            password_hash=hash_password(temp_password),
            role=ROLE_STUDENT,
            is_active=True,
        )
        db.session.add(user)
        db.session.flush()
    elif user.role != ROLE_STUDENT:
        return jsonify({"error": "Email belongs to a non-student account."}), 409

    if not StudentEnrolment.query.filter_by(student_id=user.id, batch_id=req.batch_id).first():
        enrolment = StudentEnrolment(
            student_id=user.id,
            programme_id=req.programme_id,
            batch_id=req.batch_id,
            status="ACTIVE",
            enrolment_source="LINK",
        )
        db.session.add(enrolment)

    req.status = "APPROVED"
    req.reviewed_by_id = g.current_user.id
    req.reviewed_at = datetime.now(timezone.utc)
    db.session.commit()

    batch = Batch.query.get(req.batch_id)
    prog = Programme.query.get(req.programme_id)
    if temp_password:
        send_email(
            user.email,
            f"Enrolment Approved — {prog.name if prog else 'Teknara Training Hub'}",
            (
                f"Hello {user.full_name},\n\n"
                f"Your enrolment request for {prog.name if prog else ''} ({batch.name if batch else ''}) "
                "has been approved.\n"
                f"Sign in at: {current_app.config['APP_BASE_URL']}/login\n"
                f"Email: {user.email}\n"
                f"Temporary Password: {temp_password}\n\n"
                "Please change your password after signing in."
            ),
        )

    record_audit_log(
        g.current_user.id,
        "ENROLMENT_REQUEST_APPROVED",
        "enrolment_request",
        entity_id=req.id,
        programme_id=programme_id,
        details={"student_id": user.id, "batch_id": req.batch_id},
    )
    return jsonify(
        {
            "message": "Enrolment approved and student account activated.",
            "temporary_password": temp_password,
        }
    ), 200


@students_bp.post("/api/programmes/<int:programme_id>/enrolment-requests/<int:req_id>/reject")
@login_required
@roles_required(ROLE_HR_ADMIN, ROLE_TRAINER)
def reject_enrolment_request(programme_id: int, req_id: int):
    req = EnrolmentRequest.query.filter_by(id=req_id, programme_id=programme_id).first_or_404()
    ensure_batch_access(g.current_user, req.batch_id)
    if req.status != "PENDING":
        return jsonify({"error": f"Request has already been {req.status.lower()}."}), 409

    data = request.get_json(silent=True) or {}
    req.status = "REJECTED"
    req.reviewed_by_id = g.current_user.id
    req.reviewed_at = datetime.now(timezone.utc)
    req.rejection_reason = (data.get("reason") or "").strip()[:500] or None
    db.session.commit()

    record_audit_log(
        g.current_user.id, "ENROLMENT_REQUEST_REJECTED", "enrolment_request", entity_id=req.id, programme_id=programme_id
    )
    return jsonify({"message": "Enrolment request rejected."}), 200


def _validate_public_enrolment_link(raw_token: str) -> tuple[EnrolmentLink | None, str | None]:
    link = EnrolmentLink.query.filter_by(token_hash=hash_token(raw_token)).first()
    if not link:
        return None, "Invalid enrolment link."
    if link.is_revoked:
        return None, "This enrolment link has been revoked."
    exp = link.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp <= datetime.now(timezone.utc):
        return None, "This enrolment link has expired."
    if link.max_uses is not None and link.use_count >= link.max_uses:
        return None, "This enrolment link has reached its maximum number of submissions."
    return link, None


@students_bp.get("/api/public/enrol/<token>")
@rate_limit(max_requests=30, window_seconds=60, scope="public_enrol_get")
def get_public_enrolment_info(token: str):
    link, err = _validate_public_enrolment_link(token)
    if err or not link:
        return jsonify({"error": err}), 404
    prog = Programme.query.get_or_404(link.programme_id)
    batch = Batch.query.get_or_404(link.batch_id)
    return jsonify(
        {
            "programme_name": prog.name,
            "programme_description": prog.description,
            "batch_name": batch.name,
            "batch_code": batch.code,
            "expires_at": link.expires_at.isoformat(),
        }
    ), 200


@students_bp.post("/api/public/enrol/<token>")
@rate_limit(max_requests=10, window_seconds=60, scope="public_enrol_post")
def submit_public_enrolment(token: str):
    link, err = _validate_public_enrolment_link(token)
    if err or not link:
        return jsonify({"error": err}), 400

    data = request.get_json(silent=True) or {}
    # Security: ignore any programme_id or batch_id passed by client; always use token-bound IDs
    try:
        full_name = validate_non_empty_str(data.get("full_name"), "Full name", 150)
        email = validate_email(data.get("email", ""))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    # Duplicate prevention: already enrolled in this batch or pending request exists
    existing_user = User.query.filter_by(email=email).first()
    if existing_user and StudentEnrolment.query.filter_by(student_id=existing_user.id, batch_id=link.batch_id).first():
        return jsonify({"error": "This email is already enrolled in this batch."}), 409

    existing_req = EnrolmentRequest.query.filter_by(
        email=email, batch_id=link.batch_id, status="PENDING"
    ).first()
    if existing_req:
        return jsonify({"error": "An enrolment request for this email is already pending review."}), 409

    req_entry = EnrolmentRequest(
        enrolment_link_id=link.id,
        programme_id=link.programme_id,
        batch_id=link.batch_id,
        full_name=full_name,
        email=email,
        phone=(data.get("phone") or "").strip()[:30] or None,
        qualification=(data.get("qualification") or "").strip()[:150] or None,
        notes=(data.get("notes") or "").strip()[:1000] or None,
        status="PENDING",
    )
    link.use_count += 1
    db.session.add(req_entry)
    db.session.commit()

    record_audit_log(
        None,
        "ENROLMENT_REQUEST_SUBMITTED",
        "enrolment_request",
        entity_id=req_entry.id,
        programme_id=link.programme_id,
        details={"batch_id": link.batch_id, "email": email},
    )
    return jsonify({"message": "Your registration request has been submitted for trainer/HR approval."}), 201
