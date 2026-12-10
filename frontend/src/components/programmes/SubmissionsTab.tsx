import React, { useEffect, useState } from "react";
import { Download, FileCheck2 } from "lucide-react";
import { api } from "../../services/api";
import { useToast } from "../../hooks/useToast";
import type { SubmissionItem, UserRole } from "../../types";
import { Badge } from "../ui/Badge";
import { Button } from "../ui/Button";
import { DataTable } from "../ui/DataTable";
import { EmptyState } from "../ui/EmptyState";
import { Modal } from "../ui/Modal";

export const SubmissionsTab: React.FC<{
  programmeId: number;
  role: UserRole;
}> = ({ programmeId, role }) => {
  const { showToast } = useToast();
  const canEvaluate = role === "HR_ADMIN" || role === "TRAINER";

  const [submissions, setSubmissions] = useState<SubmissionItem[]>([]);
  const [evalTarget, setEvalTarget] = useState<SubmissionItem | null>(null);
  const [marks, setMarks] = useState("");
  const [feedback, setFeedback] = useState("");
  const [evalStatus, setEvalStatus] = useState<"DRAFT" | "PUBLISHED">("PUBLISHED");
  const [revisionReason, setRevisionReason] = useState("");

  const loadSubmissions = async () => {
    const res = await api.get<{ submissions: SubmissionItem[] }>(
      `/api/programmes/${programmeId}/submissions`
    );
    setSubmissions(res.submissions);
  };

  useEffect(() => {
    loadSubmissions();
  }, [programmeId]);

  const openEvaluate = (sub: SubmissionItem) => {
    setEvalTarget(sub);
    setMarks(sub.evaluation ? String(sub.evaluation.marks) : "");
    setFeedback(sub.evaluation?.feedback || "");
    setEvalStatus(sub.evaluation?.status || "PUBLISHED");
    setRevisionReason("");
  };

  const handleSaveEvaluation = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!evalTarget) return;
    try {
      await api.post(`/api/submissions/${evalTarget.id}/evaluate`, {
        marks: Number(marks),
        feedback,
        status: evalStatus,
        revision_reason: revisionReason || "Trainer evaluation",
      });
      showToast("Evaluation saved.");
      setEvalTarget(null);
      loadSubmissions();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to save evaluation.", "error");
    }
  };

  return (
    <div className="space-y-4">
      <h3 className="text-base font-semibold text-slate-900">Submissions</h3>

      {submissions.length === 0 ? (
        <EmptyState
          icon={FileCheck2}
          title="No submissions yet"
          description="Student assignment submissions and file versions will appear here."
        />
      ) : (
        <DataTable
          data={submissions}
          rowKey={(s) => s.id}
          columns={[
            {
              key: "assignment",
              header: "Assignment",
              render: (s) => (
                <div>
                  <div className="font-medium text-slate-900">{s.assignment_title}</div>
                  <div className="text-xs text-slate-500">
                    v{s.version_number} &middot; {new Date(s.submitted_at).toLocaleString()}
                  </div>
                </div>
              ),
            },
            {
              key: "student",
              header: "Student",
              render: (s) => s.student_name,
            },
            {
              key: "files",
              header: "Files / Answer",
              render: (s) => (
                <div className="space-y-1">
                  {s.text_answer && (
                    <p className="text-xs text-slate-600 line-clamp-2 max-w-xs">{s.text_answer}</p>
                  )}
                  <div className="flex flex-wrap gap-1">
                    {s.files.map((f) => (
                      <a
                        key={f.id}
                        href={`/api/submission-files/${f.id}/download`}
                        className="inline-flex items-center gap-1 rounded border border-slate-200 bg-slate-50 px-2 py-0.5 text-xs text-slate-700 hover:bg-slate-100"
                      >
                        <Download className="h-3 w-3" /> {f.original_filename}
                      </a>
                    ))}
                  </div>
                </div>
              ),
            },
            {
              key: "status",
              header: "Status",
              render: (s) => (
                <div className="flex items-center gap-1.5">
                  <Badge variant={s.status === "EVALUATED" ? "success" : "info"}>
                    {s.status.replace("_", " ")}
                  </Badge>
                  {s.is_late && <Badge variant="warning">Late</Badge>}
                </div>
              ),
            },
            ...(canEvaluate
              ? [
                  {
                    key: "actions",
                    header: "",
                    align: "right" as const,
                    render: (s: SubmissionItem) => (
                      <Button size="sm" variant="secondary" onClick={() => openEvaluate(s)}>
                        {s.evaluation ? "Update Marks" : "Evaluate"}
                      </Button>
                    ),
                  },
                ]
              : []),
          ]}
        />
      )}

      <Modal
        open={Boolean(evalTarget)}
        onClose={() => setEvalTarget(null)}
        title={`Evaluate: ${evalTarget?.student_name || ""}`}
        subtitle={`${evalTarget?.assignment_title || ""} (Max ${evalTarget?.max_marks || 100} marks)`}
      >
        <form onSubmit={handleSaveEvaluation} className="space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Marks *</label>
              <input
                type="number"
                step="0.5"
                min={0}
                max={evalTarget?.max_marks || 100}
                required
                value={marks}
                onChange={(e) => setMarks(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Visibility</label>
              <select
                value={evalStatus}
                onChange={(e) => setEvalStatus(e.target.value as "DRAFT" | "PUBLISHED")}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                <option value="DRAFT">Draft (Hidden from student)</option>
                <option value="PUBLISHED">Published (Visible to student)</option>
              </select>
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Trainer Feedback</label>
            <textarea
              rows={3}
              value={feedback}
              onChange={(e) => setFeedback(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          {evalTarget?.evaluation && (
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Revision Reason *
              </label>
              <input
                type="text"
                required
                value={revisionReason}
                onChange={(e) => setRevisionReason(e.target.value)}
                placeholder="Reason for updating marks or status"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          )}
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setEvalTarget(null)}>
              Cancel
            </Button>
            <Button type="submit">Save Evaluation</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
