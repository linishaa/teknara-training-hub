from app.routes.admin import admin_bp
from app.routes.assignments import assignments_bp
from app.routes.attendance import attendance_bp
from app.routes.auth import auth_bp
from app.routes.evaluations import evaluations_bp
from app.routes.programmes import programmes_bp
from app.routes.projects import projects_bp
from app.routes.reports import reports_bp
from app.routes.sessions import sessions_bp
from app.routes.students import students_bp


def register_blueprints(app) -> None:
    app.register_blueprint(auth_bp)
    app.register_blueprint(programmes_bp)
    app.register_blueprint(students_bp)
    app.register_blueprint(sessions_bp)
    app.register_blueprint(attendance_bp)
    app.register_blueprint(assignments_bp)
    app.register_blueprint(submissions_bp_import())
    app.register_blueprint(evaluations_bp)
    app.register_blueprint(projects_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(admin_bp)


def submissions_bp_import():
    from app.routes.submissions import submissions_bp

    return submissions_bp
