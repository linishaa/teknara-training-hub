import pytest
from app import create_app, seed_core_programmes
from app.extensions import db
from app.models.programme import Batch, Programme, TrainerBatchAssignment
from app.models.user import User
from app.security import ROLE_HR_ADMIN, ROLE_TRAINER, hash_password


@pytest.fixture()
def app(tmp_path):
    app = create_app("testing")
    app.config["UPLOAD_STORAGE_DIR"] = str(tmp_path / "private_storage")
    with app.app_context():
        db.create_all()
        seed_core_programmes()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def login_as(client, email: str, password: str):
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    csrf = resp.get_json()["csrf_token"]
    return {"X-CSRF-Token": csrf}


@pytest.fixture()
def seeded_users(app):
    with app.app_context():
        hr = User(
            full_name="HR Admin",
            email="hr@teknara.test",
            password_hash=hash_password("StrongPass123!"),
            role=ROLE_HR_ADMIN,
        )
        trainer_ai = User(
            full_name="AI Trainer",
            email="trainer.ai@teknara.test",
            password_hash=hash_password("StrongPass123!"),
            role=ROLE_TRAINER,
        )
        db.session.add_all([hr, trainer_ai])
        db.session.flush()

        ai_prog = Programme.query.filter_by(slug="ai-ml-python").first()
        fs_prog = Programme.query.filter_by(slug="full-stack-python").first()

        ai_batch = Batch(programme_id=ai_prog.id, name="AI Batch 01", code="AI-01", status="ACTIVE")
        fs_batch = Batch(programme_id=fs_prog.id, name="FS Batch 01", code="FS-01", status="ACTIVE")
        db.session.add_all([ai_batch, fs_batch])
        db.session.flush()

        db.session.add(
            TrainerBatchAssignment(
                trainer_id=trainer_ai.id,
                programme_id=ai_prog.id,
                batch_id=ai_batch.id,
                assigned_by_id=hr.id,
            )
        )
        db.session.commit()

        return {
            "hr_id": hr.id,
            "trainer_ai_id": trainer_ai.id,
            "ai_prog_id": ai_prog.id,
            "fs_prog_id": fs_prog.id,
            "ai_batch_id": ai_batch.id,
            "fs_batch_id": fs_batch.id,
        }
