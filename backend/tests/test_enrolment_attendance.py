from app.models.attendance import AttendanceRecord
from app.models.enrolment_link import EnrolmentRequest
from tests.conftest import login_as


def test_enrolment_link_locks_batch_and_requires_approval(client, seeded_users):
    headers = login_as(client, "trainer.ai@teknara.test", "StrongPass123!")
    ai_prog = seeded_users["ai_prog_id"]
    ai_batch = seeded_users["ai_batch_id"]
    fs_batch = seeded_users["fs_batch_id"]

    # Generate enrolment link
    resp = client.post(
        f"/api/programmes/{ai_prog}/enrolment-links",
        json={"batch_id": ai_batch, "expires_in_hours": 24},
        headers=headers,
    )
    assert resp.status_code == 201
    token = resp.get_json()["share_url"].split("/enrol/")[1]

    # Public student submits registration (attempting to tamper batch_id should be ignored)
    sub_resp = client.post(
        f"/api/public/enrol/{token}",
        json={
            "full_name": "Ananya Nair",
            "email": "ananya@example.com",
            "batch_id": fs_batch,
        },
    )
    assert sub_resp.status_code == 201

    req = EnrolmentRequest.query.filter_by(email="ananya@example.com").first()
    assert req is not None
    assert req.batch_id == ai_batch  # Locked to token's batch
    assert req.status == "PENDING"

    # Duplicate submission prevented
    dup_resp = client.post(
        f"/api/public/enrol/{token}",
        json={"full_name": "Ananya Nair", "email": "ananya@example.com"},
    )
    assert dup_resp.status_code == 409


def test_attendance_never_auto_absent_and_prevents_duplicates(client, seeded_users):
    headers = login_as(client, "trainer.ai@teknara.test", "StrongPass123!")
    ai_prog = seeded_users["ai_prog_id"]
    ai_batch = seeded_users["ai_batch_id"]

    # Manual add student
    add_resp = client.post(
        f"/api/programmes/{ai_prog}/students/manual",
        json={
            "full_name": "Rahul Menon",
            "email": "rahul@example.com",
            "batch_id": ai_batch,
            "password": "StudentPass123!",
        },
        headers=headers,
    )
    assert add_resp.status_code == 201

    # Create session
    sess_resp = client.post(
        f"/api/programmes/{ai_prog}/sessions",
        json={
            "batch_id": ai_batch,
            "topic": "Gradient Descent",
            "scheduled_start": "2026-12-15T10:00:00Z",
            "scheduled_end": "2026-12-15T12:00:00Z",
        },
        headers=headers,
    )
    assert sess_resp.status_code == 201
    session_id = sess_resp.get_json()["session"]["id"]

    # Verify student starts as PENDING_REVIEW (never auto-absent)
    rec = AttendanceRecord.query.filter_by(session_id=session_id).first()
    assert rec.status == "PENDING_REVIEW"

    # Generate attendance link
    link_resp = client.post(
        f"/api/sessions/{session_id}/attendance-link",
        json={"expires_in_minutes": 60},
        headers=headers,
    )
    assert link_resp.status_code == 201
    att_token = link_resp.get_json()["share_url"].split("/attendance/")[1]

    # Student signs in and checks in
    stu_headers = login_as(client, "rahul@example.com", "StudentPass123!")
    checkin_resp = client.post(f"/api/attendance/check-in/{att_token}", headers=stu_headers)
    assert checkin_resp.status_code == 200
    assert checkin_resp.get_json()["status"] == "PRESENT"

    # Duplicate check-in prevented
    dup_checkin = client.post(f"/api/attendance/check-in/{att_token}", headers=stu_headers)
    assert dup_checkin.status_code == 409
