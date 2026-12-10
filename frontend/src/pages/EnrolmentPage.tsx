import React, { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { CheckCircle2 } from "lucide-react";
import { api } from "../services/api";
import { AuthLayout } from "../layouts/AuthLayout";
import { Button } from "../components/ui/Button";

interface EnrolInfo {
  programme_name: string;
  programme_description: string;
  batch_name: string;
  batch_code: string;
  expires_at: string;
}

export const EnrolmentPage: React.FC = () => {
  const { token } = useParams<{ token: string }>();
  const [info, setInfo] = useState<EnrolInfo | null>(null);
  const [loadError, setLoadError] = useState("");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [qualification, setQualification] = useState("");
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [submittedMsg, setSubmittedMsg] = useState("");
  const [submitError, setSubmitError] = useState("");

  useEffect(() => {
    if (!token) return;
    api
      .get<EnrolInfo>(`/api/public/enrol/${token}`)
      .then(setInfo)
      .catch((err) => setLoadError(err instanceof Error ? err.message : "Invalid enrolment link."));
  }, [token]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token) return;
    setSubmitError("");
    setSubmitting(true);
    try {
      const res = await api.post<{ message: string }>(`/api/public/enrol/${token}`, {
        full_name: fullName,
        email,
        phone,
        qualification,
        notes,
      });
      setSubmittedMsg(res.message);
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : "Failed to submit registration.");
    } finally {
      setSubmitting(false);
    }
  };

  if (loadError) {
    return (
      <AuthLayout title="Enrolment Link Unavailable">
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {loadError}
        </div>
      </AuthLayout>
    );
  }

  if (!info) {
    return (
      <AuthLayout title="Loading enrolment details...">
        <div className="h-32 animate-pulse bg-slate-100 rounded-lg" />
      </AuthLayout>
    );
  }

  return (
    <AuthLayout
      title={info.programme_name}
      subtitle={`Batch: ${info.batch_name} (${info.batch_code})`}
    >
      {submittedMsg ? (
        <div className="text-center space-y-3 py-4">
          <CheckCircle2 className="mx-auto h-10 w-10 text-emerald-600" />
          <h2 className="text-base font-semibold text-slate-900">Registration Submitted</h2>
          <p className="text-sm text-slate-600">{submittedMsg}</p>
        </div>
      ) : (
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="rounded-lg bg-slate-50 border border-slate-200 p-3 text-xs text-slate-600">
            You are registering for <span className="font-semibold text-slate-900">{info.batch_name}</span>.
            Your request will be reviewed by a trainer or HR before login access is activated.
          </div>

          {submitError && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              {submitError}
            </div>
          )}

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Full Name *</label>
            <input
              type="text"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Email Address *</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Phone / WhatsApp</label>
            <input
              type="tel"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Highest Qualification / Background
            </label>
            <input
              type="text"
              value={qualification}
              onChange={(e) => setQualification(e.target.value)}
              placeholder="e.g., B.Tech Computer Science"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Additional Notes</label>
            <textarea
              rows={2}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
            />
          </div>

          <Button type="submit" disabled={submitting} className="w-full justify-center">
            {submitting ? "Submitting..." : "Submit Enrolment Request"}
          </Button>
        </form>
      )}
    </AuthLayout>
  );
};
