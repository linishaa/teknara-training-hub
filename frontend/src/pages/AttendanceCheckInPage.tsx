import React, { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { CheckCircle2, Clock } from "lucide-react";
import { api } from "../services/api";
import { useAuth } from "../hooks/useAuth";
import { AuthLayout } from "../layouts/AuthLayout";
import { Button } from "../components/ui/Button";

interface CheckInPreview {
  session: {
    id: number;
    topic: string;
    scheduled_start: string;
    scheduled_end: string;
  };
  programme_name: string;
  batch_name: string;
  already_checked_in: boolean;
  current_status: string;
  checked_in_at: string | null;
}

export const AttendanceCheckInPage: React.FC = () => {
  const { token } = useParams<{ token: string }>();
  const { user, loading } = useAuth();
  const navigate = useNavigate();

  const [preview, setPreview] = useState<CheckInPreview | null>(null);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [successMsg, setSuccessMsg] = useState("");

  useEffect(() => {
    if (loading) return;
    if (!user) {
      navigate("/login", { state: { from: `/attendance/${token}` }, replace: true });
      return;
    }
    if (!token) return;
    api
      .get<CheckInPreview>(`/api/attendance/check-in/${token}`)
      .then(setPreview)
      .catch((err) => setError(err instanceof Error ? err.message : "Unable to verify attendance link."));
  }, [loading, user, token, navigate]);

  const handleMarkAttendance = async () => {
    if (!token) return;
    setSubmitting(true);
    setError("");
    try {
      const res = await api.post<{ message: string; checked_in_at: string }>(
        `/api/attendance/check-in/${token}`
      );
      setSuccessMsg(`${res.message} Checked in at ${new Date(res.checked_in_at).toLocaleTimeString()}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to mark attendance.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthLayout
      title="Session Attendance Check-In"
      subtitle={preview ? `${preview.programme_name} · ${preview.batch_name}` : "Verifying your enrolment..."}
    >
      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {!error && !preview && <div className="h-28 animate-pulse rounded-lg bg-slate-100" />}

      {preview && (
        <div className="space-y-4">
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
            <div className="text-xs font-medium text-slate-500">Class Topic</div>
            <div className="mt-1 text-base font-semibold text-slate-900">{preview.session.topic}</div>
            <div className="mt-2 flex items-center gap-1.5 text-xs text-slate-500">
              <Clock className="h-3.5 w-3.5" />
              {new Date(preview.session.scheduled_start).toLocaleString()}
            </div>
          </div>

          {successMsg || preview.already_checked_in ? (
            <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-center space-y-2">
              <CheckCircle2 className="mx-auto h-8 w-8 text-emerald-600" />
              <div className="text-sm font-semibold text-emerald-900">Attendance Recorded</div>
              <div className="text-xs text-emerald-700">
                {successMsg ||
                  `Checked in at ${
                    preview.checked_in_at ? new Date(preview.checked_in_at).toLocaleString() : ""
                  }`}
              </div>
              <Button variant="secondary" size="sm" onClick={() => navigate("/")}>
                Go to Dashboard
              </Button>
            </div>
          ) : (
            <Button onClick={handleMarkAttendance} disabled={submitting} className="w-full justify-center">
              {submitting ? "Recording check-in..." : "Mark Attendance Now"}
            </Button>
          )}
        </div>
      )}
    </AuthLayout>
  );
};
