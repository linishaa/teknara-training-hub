from flask import Blueprint, Response, jsonify, request
from app.security import ROLE_HR_ADMIN, login_required, roles_required
from app.services.report_service import build_hr_performance_report, export_performance_csv
from app.utils.validation import parse_iso_datetime

reports_bp = Blueprint("reports", __name__, url_prefix="/api/reports")


@reports_bp.get("/hr-performance")
@login_required
@roles_required(ROLE_HR_ADMIN)
def hr_performance():
    programme_id = request.args.get("programme_id", type=int)
    start_str = request.args.get("start_date")
    end_str = request.args.get("end_date")

    try:
        start_dt = parse_iso_datetime(start_str, "start_date") if start_str else None
        end_dt = parse_iso_datetime(end_str, "end_date") if end_str else None
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    report = build_hr_performance_report(programme_id=programme_id, start_date=start_dt, end_date=end_dt)

    if request.args.get("format") == "csv":
        csv_text = export_performance_csv(report)
        return Response(
            csv_text,
            mimetype="text/csv",
            headers={"Content-Disposition": "attachment; filename=teknara_hr_performance_report.csv"},
        )

    return jsonify(report), 200
