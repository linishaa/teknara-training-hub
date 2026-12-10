import csv
import io
from datetime import datetime
from sqlalchemy import func
from app.models.assignment import Assignment, Evaluation, Submission
from app.models.attendance import AttendanceRecord, ClassSession
from app.models.programme import Batch, Programme, StudentEnrolment
from app.models.project import Project, ProjectMilestone
from app.models.user import User


def build_hr_performance_report(
    programme_id: int | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> dict:
    prog_q = Programme.query
    if programme_id:
        prog_q = prog_q.filter_by(id=programme_id)
    programmes = prog_q.order_by(Programme.id.asc()).all()

    programme_rows = []
    batch_rows = []

    for prog in programmes:
        batches = Batch.query.filter_by(programme_id=prog.id).order_by(Batch.id.asc()).all()
        total_students = (
            StudentEnrolment.query.filter_by(programme_id=prog.id, status="ACTIVE")
            .with_entities(func.count(func.distinct(StudentEnrolment.student_id)))
            .scalar()
            or 0
        )

        att_q = AttendanceRecord.query.filter_by(programme_id=prog.id)
        if start_date:
            att_q = att_q.filter(AttendanceRecord.updated_at >= start_date)
        if end_date:
            att_q = att_q.filter(AttendanceRecord.updated_at <= end_date)
        present_cnt = att_q.filter_by(status="PRESENT").count()
        absent_cnt = att_q.filter_by(status="ABSENT").count()
        reviewed_cnt = present_cnt + absent_cnt
        att_rate = round((present_cnt / reviewed_cnt) * 100, 1) if reviewed_cnt > 0 else 0.0

        eval_q = Evaluation.query.filter_by(programme_id=prog.id, status="PUBLISHED")
        if start_date:
            eval_q = eval_q.filter(Evaluation.published_at >= start_date)
        if end_date:
            eval_q = eval_q.filter(Evaluation.published_at <= end_date)
        published_evals = eval_q.all()
        avg_marks = (
            round(sum(e.marks for e in published_evals) / len(published_evals), 1)
            if published_evals
            else 0.0
        )

        assignments_cnt = Assignment.query.filter_by(programme_id=prog.id).count()
        submissions_cnt = (
            Submission.query.filter_by(programme_id=prog.id)
            .with_entities(func.count(func.distinct(Submission.student_id)))
            .scalar()
            or 0
        )

        projects = Project.query.filter_by(programme_id=prog.id).all()
        completed_projects = sum(1 for p in projects if p.status == "COMPLETED")

        programme_rows.append(
            {
                "programme_id": prog.id,
                "programme_name": prog.name,
                "programme_slug": prog.slug,
                "total_students": total_students,
                "total_batches": len(batches),
                "attendance_rate": att_rate,
                "present_count": present_cnt,
                "absent_count": absent_cnt,
                "assignments_count": assignments_cnt,
                "active_submitters": submissions_cnt,
                "published_evaluations": len(published_evals),
                "average_published_marks": avg_marks,
                "total_projects": len(projects),
                "completed_projects": completed_projects,
            }
        )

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
            b_att_rate = round((b_present / b_rev) * 100, 1) if b_rev > 0 else 0.0

            b_sessions = ClassSession.query.filter_by(batch_id=b.id).count()
            b_assignments = Assignment.query.filter_by(batch_id=b.id).count()
            b_submissions = Submission.query.filter_by(batch_id=b.id).count()
            b_projects = Project.query.filter_by(batch_id=b.id).all()
            b_proj_done = sum(1 for p in b_projects if p.status == "COMPLETED")

            batch_rows.append(
                {
                    "batch_id": b.id,
                    "batch_name": b.name,
                    "batch_code": b.code,
                    "programme_id": prog.id,
                    "programme_name": prog.name,
                    "status": b.status,
                    "students": b_students,
                    "sessions": b_sessions,
                    "attendance_rate": b_att_rate,
                    "assignments": b_assignments,
                    "submissions": b_submissions,
                    "projects_total": len(b_projects),
                    "projects_completed": b_proj_done,
                }
            )

    # Student-level activity snapshot
    enrol_q = StudentEnrolment.query.filter_by(status="ACTIVE")
    if programme_id:
        enrol_q = enrol_q.filter_by(programme_id=programme_id)
    enrolments = enrol_q.all()

    student_activity = []
    for enr in enrolments:
        student = User.query.get(enr.student_id)
        batch = Batch.query.get(enr.batch_id)
        prog = Programme.query.get(enr.programme_id)
        if not student or not batch or not prog:
            continue

        s_present = AttendanceRecord.query.filter_by(
            student_id=student.id, batch_id=batch.id, status="PRESENT"
        ).count()
        s_absent = AttendanceRecord.query.filter_by(
            student_id=student.id, batch_id=batch.id, status="ABSENT"
        ).count()
        s_rev = s_present + s_absent
        s_att_rate = round((s_present / s_rev) * 100, 1) if s_rev > 0 else 0.0

        s_subs = (
            Submission.query.filter_by(student_id=student.id, batch_id=batch.id)
            .with_entities(func.count(func.distinct(Submission.assignment_id)))
            .scalar()
            or 0
        )
        s_evals = (
            Evaluation.query.join(Submission, Evaluation.submission_id == Submission.id)
            .filter(
                Submission.student_id == student.id,
                Submission.batch_id == batch.id,
                Evaluation.status == "PUBLISHED",
            )
            .all()
        )
        s_avg = round(sum(e.marks for e in s_evals) / len(s_evals), 1) if s_evals else None

        student_activity.append(
            {
                "student_id": student.id,
                "full_name": student.full_name,
                "email": student.email,
                "programme_name": prog.name,
                "batch_name": batch.name,
                "attendance_rate": s_att_rate,
                "present_sessions": s_present,
                "absent_sessions": s_absent,
                "assignments_submitted": s_subs,
                "published_evals_count": len(s_evals),
                "average_marks": s_avg,
                "last_login_at": student.last_login_at.isoformat() if student.last_login_at else None,
            }
        )

    return {
        "programmes": programme_rows,
        "batches": batch_rows,
        "students": student_activity,
    }


def export_performance_csv(report_data: dict) -> str:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "Student Name",
            "Email",
            "Programme",
            "Batch",
            "Attendance Rate (%)",
            "Present Sessions",
            "Absent Sessions",
            "Assignments Submitted",
            "Published Evaluations",
            "Average Marks",
            "Last Login",
        ]
    )
    for row in report_data.get("students", []):
        writer.writerow(
            [
                row["full_name"],
                row["email"],
                row["programme_name"],
                row["batch_name"],
                row["attendance_rate"],
                row["present_sessions"],
                row["absent_sessions"],
                row["assignments_submitted"],
                row["published_evals_count"],
                row["average_marks"] if row["average_marks"] is not None else "",
                row["last_login_at"] or "",
            ]
        )
    return output.getvalue()
