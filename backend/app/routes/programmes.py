from datetime import date
from flask import Blueprint, g, jsonify, request
from sqlalchemy import func
from app.extensions import db
from app.models.assignment import Assignment, Evaluation, Submission
from app.models.attendance import AttendanceRecord, ClassSession
from app.models.programme import Batch, Programme, StudentEnrolment, TrainerBatchAssignment
from app.models.project import Project
from app.models.user import User
from app.security import (
    ROLE_HR_ADMIN,
    ROLE_TRAINER,
    ensure_programme_access,
    get_accessible_batch_ids,
    login_required,
    roles_required,
)
from app.services.audit_service import record_audit_log
from app.services.programme_service import get_programme_card_summary
from app.utils.validation import validate_non_empty_str

programmes_bp = Blueprint("programmes", __name__, url_prefix="/api/programmes")


@programmes_bp.get("")
@login_required
def list_programmes():
    user = g.current_user
    programmes = Programme.query.filter_by(is_active=True).order_by(Programme.id.asc()).all()
    cards = [get_programme_card_summary(p, user) for p in programmes]
    return jsonify({"programmes": cards}), 200


@programmes_bp.post("")
@login_required
@roles_required(ROLE_HR_ADMIN)
def create_programme():
    data = request.get_json(silent=True) or {}
    try:
        name = validate_non_empty_str(data.get("name"), "Programme name", 200)
        slug = validate_non_empty_str(data.get("slug"), "Programme slug", 100).lower()
        description = validate_non_empty_str(data.get("description"), "Description", 1000)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    if Programme.query.filter((Programme.slug == slug) | (Programme.name == name)).first():
        return jsonify({"error": "A programme with that name or slug already exists."}), 409

    prog = Programme(
        name=name,
        slug=slug,
        description=description,
        accent_color=(data.get("accent_color") or "#2563eb")[:20],
    )
    db.session.add(prog)
    db.session.commit()
    record_audit_log(g.current_user.id, "PROGRAMME_CREATED", "programme", entity_id=prog.id, programme_id=prog.id)
    return jsonify({"programme": prog.to_dict()}), 201


@programmes_bp.get("/<slug>")
@login_required
def get_programme_detail(slug: str):
    user = g.current_user
    prog = Programme.query.filter_by(slug=slug).first_or_404()
    ensure_programme_access(user, prog.id)

    card = get_programme_card_summary(prog, user)
    allowed_batches = get_accessible_batch_ids(user, programme_id=prog.id)

    assign_q = Assignment.query.filter_by(programme_id=prog.id)
    proj_q = Project.query.filter_by(programme_id=prog.id)
    eval_q = Evaluation.query.filter_by(programme_id=prog.id, status="PUBLISHED")

    if user.role != ROLE_HR_ADMIN:
        if allowed_batches:
            assign_q = assign_q.filter(Assignment.batch_id.in_(allowed_batches))
            proj_q = proj_q.filter(Project.batch_id.in_(allowed_batches))
        else:
            assign_q = assign_q.filter(False)
            proj_q = proj_q.filter(False)

    total_assignments = assign_q.count()
    total_projects = proj_q.count()
    completed_projects = proj_q.filter_by(status="COMPLETED").count()
    published_evals = eval_q.all()
    avg_marks = round(sum(e.marks for e in published_evals) / len(published_evals), 1) if published_evals else 0.0

    # Batch breakdown for performance tab
    batch_q = Batch.query.filter_by(programme_id=prog.id)
    if user.role != ROLE_HR_ADMIN and allowed_batches is not None:
        batch_q = batch_q.filter(Batch.id.in_(allowed_batches)) if allowed_batches else batch_q.filter(False)
    batches = batch_q.order_by(Batch.id.asc()).all()

    batch_metrics = []
    for b in batches:
        b_students = (
            StudentEnrolment.query.filter_by(batch_id=b.id, status="ACTIVE")
            .with_entities(func.count(func.distinct(StudentEnrolment.student_id)))
            .scalar()
            or 0
        )
        b_present = AttendanceRecord.query.filter_by(batch_id=b.id, status="PRESENT").count()
        b_absent = AttendanceRecord.query.filter_by(batch_id=b.id, status="ABSENT").count()
        b_rev = b_present + b_absent
        b_att = round((b_present / b_rev) * 100, 1) if b_rev > 0 else 0.0
        b_subs = Submission.query.filter_by(batch_id=b.id).count()
        batch_metrics.append(
            {
                **b.to_dict(),
                "student_count": b_students,
                "attendance_rate": b_att,
                "submission_count": b_subs,
            }
        )

    return jsonify(
        {
            "programme": card,
            "overview": {
                "total_assignments": total_assignments,
                "total_projects": total_projects,
                "completed_projects": completed_projects,
                "average_published_marks": avg_marks,
                "published_evaluations_count": len(published_evals),
            },
            "batch_metrics": batch_metrics,
        }
    ), 200


@programmes_bp.get("/<int:programme_id>/batches")
@login_required
def list_batches(programme_id: int):
    user = g.current_user
    ensure_programme_access(user, programme_id)

    q = Batch.query.filter_by(programme_id=programme_id)
    if user.role != ROLE_HR_ADMIN:
        allowed = get_accessible_batch_ids(user, programme_id=programme_id)
        q = q.filter(Batch.id.in_(allowed)) if allowed else q.filter(False)

    batches = q.order_by(Batch.created_at.desc()).all()
    results = []
    for b in batches:
        student_count = (
            StudentEnrolment.query.filter_by(batch_id=b.id, status="ACTIVE")
            .with_entities(func.count(func.distinct(StudentEnrolment.student_id)))
            .scalar()
            or 0
        )
        trainer_rows = (
            db.session.query(User)
            .join(TrainerBatchAssignment, TrainerBatchAssignment.trainer_id == User.id)
            .filter(TrainerBatchAssignment.batch_id == b.id)
            .all()
        )
        results.append(
            {
                **b.to_dict(),
                "student_count": student_count,
                "trainers": [{"id": t.id, "full_name": t.full_name, "email": t.email} for t in trainer_rows],
            }
        )
    return jsonify({"batches": results}), 200


@programmes_bp.post("/<int:programme_id>/batches")
@login_required
@roles_required(ROLE_HR_ADMIN)
def create_batch(programme_id: int):
    Programme.query.get_or_404(programme_id)
    data = request.get_json(silent=True) or {}
    try:
        name = validate_non_empty_str(data.get("name"), "Batch name", 150)
        code = validate_non_empty_str(data.get("code"), "Batch code", 50).upper()
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    if Batch.query.filter_by(programme_id=programme_id, code=code).first():
        return jsonify({"error": "Batch code already exists in this programme."}), 409

    start_date = date.fromisoformat(data["start_date"]) if data.get("start_date") else None
    end_date = date.fromisoformat(data["end_date"]) if data.get("end_date") else None
    status = data.get("status", "ACTIVE")
    if status not in ("ACTIVE", "UPCOMING", "COMPLETED"):
        status = "ACTIVE"

    batch = Batch(
        programme_id=programme_id,
        name=name,
        code=code,
        start_date=start_date,
        end_date=end_date,
        status=status,
    )
    db.session.add(batch)
    db.session.commit()
    record_audit_log(
        g.current_user.id, "BATCH_CREATED", "batch", entity_id=batch.id, programme_id=programme_id
    )
    return jsonify({"batch": batch.to_dict()}), 201


@programmes_bp.patch("/<int:programme_id>/batches/<int:batch_id>")
@login_required
@roles_required(ROLE_HR_ADMIN)
def update_batch(programme_id: int, batch_id: int):
    batch = Batch.query.filter_by(id=batch_id, programme_id=programme_id).first_or_404()
    data = request.get_json(silent=True) or {}
    if "name" in data and data["name"]:
        batch.name = data["name"].strip()[:150]
    if "status" in data and data["status"] in ("ACTIVE", "UPCOMING", "COMPLETED"):
        batch.status = data["status"]
    if "start_date" in data:
        batch.start_date = date.fromisoformat(data["start_date"]) if data["start_date"] else None
    if "end_date" in data:
        batch.end_date = date.fromisoformat(data["end_date"]) if data["end_date"] else None
    db.session.commit()
    return jsonify({"batch": batch.to_dict()}), 200


@programmes_bp.get("/<int:programme_id>/trainers")
@login_required
def list_programme_trainers(programme_id: int):
    ensure_programme_access(g.current_user, programme_id)
    assignments = (
        db.session.query(TrainerBatchAssignment, User, Batch)
        .join(User, TrainerBatchAssignment.trainer_id == User.id)
        .join(Batch, TrainerBatchAssignment.batch_id == Batch.id)
        .filter(TrainerBatchAssignment.programme_id == programme_id)
        .all()
    )
    items = [
        {
            "assignment_id": tba.id,
            "trainer_id": trainer.id,
            "full_name": trainer.full_name,
            "email": trainer.email,
            "batch_id": batch.id,
            "batch_name": batch.name,
            "batch_code": batch.code,
            "assigned_at": tba.assigned_at.isoformat(),
        }
        for tba, trainer, batch in assignments
    ]
    return jsonify({"trainers": items}), 200


@programmes_bp.post("/<int:programme_id>/trainers/assign")
@login_required
@roles_required(ROLE_HR_ADMIN)
def assign_trainer(programme_id: int):
    data = request.get_json(silent=True) or {}
    trainer_id = data.get("trainer_id")
    batch_id = data.get("batch_id")
    if not trainer_id or not batch_id:
        return jsonify({"error": "trainer_id and batch_id are required."}), 400

    trainer = User.query.filter_by(id=trainer_id, role=ROLE_TRAINER, is_active=True).first()
    if not trainer:
        return jsonify({"error": "Active trainer not found."}), 404

    batch = Batch.query.filter_by(id=batch_id, programme_id=programme_id).first()
    if not batch:
        return jsonify({"error": "Batch does not belong to this programme."}), 404

    existing = TrainerBatchAssignment.query.filter_by(trainer_id=trainer.id, batch_id=batch.id).first()
    if existing:
        return jsonify({"error": "Trainer is already assigned to this batch."}), 409

    tba = TrainerBatchAssignment(
        trainer_id=trainer.id,
        programme_id=programme_id,
        batch_id=batch.id,
        assigned_by_id=g.current_user.id,
    )
    db.session.add(tba)
    db.session.commit()
    record_audit_log(
        g.current_user.id,
        "TRAINER_ASSIGNED",
        "trainer_batch",
        entity_id=tba.id,
        programme_id=programme_id,
        details={"trainer_id": trainer.id, "batch_id": batch.id},
    )
    return jsonify({"message": "Trainer assigned to batch."}), 201


@programmes_bp.delete("/<int:programme_id>/trainers/<int:assignment_id>")
@login_required
@roles_required(ROLE_HR_ADMIN)
def unassign_trainer(programme_id: int, assignment_id: int):
    tba = TrainerBatchAssignment.query.filter_by(id=assignment_id, programme_id=programme_id).first_or_404()
    db.session.delete(tba)
    db.session.commit()
    record_audit_log(
        g.current_user.id, "TRAINER_UNASSIGNED", "trainer_batch", entity_id=assignment_id, programme_id=programme_id
    )
    return jsonify({"message": "Trainer removed from batch."}), 200
