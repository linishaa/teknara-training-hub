from tests.conftest import login_as


def test_trainer_cannot_access_unassigned_programme(client, seeded_users):
    headers = login_as(client, "trainer.ai@teknara.test", "StrongPass123!")
    fs_prog = seeded_users["fs_prog_id"]

    resp = client.get(f"/api/programmes/{fs_prog}/students", headers=headers)
    assert resp.status_code == 403


def test_draft_evaluation_hidden_from_student_until_published(client, seeded_users):
    trainer_headers = login_as(client, "trainer.ai@teknara.test", "StrongPass123!")
    ai_prog = seeded_users["ai_prog_id"]
    ai_batch = seeded_users["ai_batch_id"]

    client.post(
        f"/api/programmes/{ai_prog}/students/manual",
        json={
            "full_name": "Meera Das",
            "email": "meera@example.com",
            "batch_id": ai_batch,
            "password": "StudentPass123!",
        },
        headers=trainer_headers,
    )

    asg_resp = client.post(
        f"/api/programmes/{ai_prog}/assignments",
        json={
            "batch_id": ai_batch,
            "title": "Linear Regression Lab",
            "description": "Implement OLS from scratch.",
            "deadline": "2026-12-20T18:00:00Z",
            "max_marks": 50,
        },
        headers=trainer_headers,
    )
    assert asg_resp.status_code == 201
    asg_id = asg_resp.get_json()["assignment"]["id"]

    # Student submits text answer
    stu_headers = login_as(client, "meera@example.com", "StudentPass123!")
    sub_resp = client.post(
        f"/api/assignments/{asg_id}/submit",
        data={"text_answer": "Completed OLS implementation."},
        headers=stu_headers,
    )
    assert sub_resp.status_code == 201
    sub_id = sub_resp.get_json()["submission_id"]

    # Trainer saves DRAFT evaluation
    trainer_headers = login_as(client, "trainer.ai@teknara.test", "StrongPass123!")
    eval_resp = client.post(
        f"/api/submissions/{sub_id}/evaluate",
        json={"marks": 44, "feedback": "Good work", "status": "DRAFT"},
        headers=trainer_headers,
    )
    assert eval_resp.status_code == 200

    # Student cannot see DRAFT evaluation
    stu_headers = login_as(client, "meera@example.com", "StudentPass123!")
    stu_evals = client.get(f"/api/programmes/{ai_prog}/evaluations", headers=stu_headers)
    assert stu_evals.status_code == 200
    assert len(stu_evals.get_json()["evaluations"]) == 0

    # Trainer publishes evaluation
    trainer_headers = login_as(client, "trainer.ai@teknara.test", "StrongPass123!")
    pub_resp = client.post(
        f"/api/submissions/{sub_id}/evaluate",
        json={
            "marks": 46,
            "feedback": "Verified edge cases",
            "status": "PUBLISHED",
            "revision_reason": "Final review completed",
        },
        headers=trainer_headers,
    )
    assert pub_resp.status_code == 200

    # Student now sees published evaluation
    stu_headers = login_as(client, "meera@example.com", "StudentPass123!")
    stu_evals_pub = client.get(f"/api/programmes/{ai_prog}/evaluations", headers=stu_headers)
    assert len(stu_evals_pub.get_json()["evaluations"]) == 1
    assert stu_evals_pub.get_json()["evaluations"][0]["marks"] == 46
