import React, { useEffect, useState } from "react";
import { ClipboardList, Download, Plus, Upload } from "lucide-react";
import { api } from "../../services/api";
import { useToast } from "../../hooks/useToast";
import type { AssignmentItem, Batch, UserRole } from "../../types";
import { Badge } from "../ui/Badge";
import { Button } from "../ui/Button";
import { Card } from "../ui/Card";
import { EmptyState } from "../ui/EmptyState";
import { Modal } from "../ui/Modal";

export const AssignmentsTab: React.FC<{
  programmeId: number;
  batches: Batch[];
  role: UserRole;
  onRefreshParent: () => void;
}> = ({ programmeId, batches, role, onRefreshParent }) => {
  const { showToast } = useToast();
  const canManage = role === "HR_ADMIN" || role === "TRAINER";

  const [assignments, setAssignments] = useState<AssignmentItem[]>([]);
  const [createOpen, setCreateOpen] = useState(false);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [instructions, setInstructions] = useState("");
  const [batchId, setBatchId] = useState("");
  const [assignmentType, setAssignmentType] = useState<"BATCH" | "SELECTED_STUDENTS" | "GROUP">("BATCH");
  const [maxMarks, setMaxMarks] = useState("100");
  const [deadline, setDeadline] = useState("");
  const [attachmentFile, setAttachmentFile] = useState<File | null>(null);

  // Student submit modal
  const [submitTarget, setSubmitTarget] = useState<AssignmentItem | null>(null);
  const [textAnswer, setTextAnswer] = useState("");
  const [submitFiles, setSubmitFiles] = useState<FileList | null>(null);

  const loadAssignments = async () => {
    const res = await api.get<{ assignments: AssignmentItem[] }>(
      `/api/programmes/${programmeId}/assignments`
    );
    setAssignments(res.assignments);
  };

  useEffect(() => {
    loadAssignments();
  }, [programmeId]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await api.post<{ assignment: { id: number } }>(
        `/api/programmes/${programmeId}/assignments`,
        {
          batch_id: Number(batchId),
          title,
          description,
          instructions,
          assignment_type: assignmentType,
          max_marks: Number(maxMarks) || 100,
          deadline: new Date(deadline).toISOString(),
        }
      );

      if (attachmentFile) {
        const fd = new FormData();
        fd.append("file", attachmentFile);
        await api.post(`/api/assignments/${res.assignment.id}/attachments`, fd);
      }

      showToast("Assignment created.");
      setCreateOpen(false);
      setTitle("");
      setDescription("");
      setInstructions("");
      setAttachmentFile(null);
      loadAssignments();
      onRefreshParent();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to create assignment.", "error");
    }
  };

  const handleStudentSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!submitTarget) return;
    const fd = new FormData();
    fd.append("text_answer", textAnswer);
    if (submitFiles) {
      Array.from(submitFiles).forEach((f) => fd.append("files", f));
    }
    try {
      await api.post(`/api/assignments/${submitTarget.id}/submit`, fd);
      showToast("Assignment submitted successfully.");
      setSubmitTarget(null);
      setTextAnswer("");
      setSubmitFiles(null);
      loadAssignments();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Submission failed.", "error");
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="text-base font-semibold text-slate-900">Tasks & Assignments</h3>
        {canManage && (
          <Button size="sm" onClick={() => setCreateOpen(true)}>
            <Plus className="h-4 w-4" /> Create Assignment
          </Button>
        )}
      </div>

      {assignments.length === 0 ? (
        <EmptyState
          icon={ClipboardList}
          title="No assignments yet"
          description="Create tasks, upload reference materials, and track student submissions."
        />
      ) : (
        <div className="space-y-4">
          {assignments.map((a) => (
            <Card key={a.id} className="p-5">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div className="space-y-1 max-w-2xl">
                  <div className="flex items-center gap-2">
                    <h4 className="text-base font-semibold text-slate-900">{a.title}</h4>
                    <Badge variant="info">{a.assignment_type.replace("_", " ")}</Badge>
                    <Badge variant="neutral">Max {a.max_marks} marks</Badge>
                  </div>
                  <p className="text-sm text-slate-600">{a.description}</p>
                  {a.instructions && (
                    <p className="text-xs text-slate-500 mt-1">
                      <span className="font-medium text-slate-700">Instructions:</span> {a.instructions}
                    </p>
                  )}
                  <div className="text-xs text-slate-500 pt-1">
                    Batch: {a.batch_name} &middot; Deadline: {new Date(a.deadline).toLocaleString()}
                  </div>
                </div>

                {role === "STUDENT" && (
                  <Button size="sm" onClick={() => setSubmitTarget(a)}>
                    <Upload className="h-3.5 w-3.5" /> Submit Work
                  </Button>
                )}
              </div>

              {a.attachments.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-2">
                  {a.attachments.map((att) => (
                    <a
                      key={att.id}
                      href={`/api/assignment-attachments/${att.id}/download`}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                    >
                      <Download className="h-3.5 w-3.5" />
                      {att.original_filename}
                    </a>
                  ))}
                </div>
              )}

              {canManage && (
                <div className="mt-4 grid grid-cols-3 sm:grid-cols-6 gap-2 border-t border-slate-100 pt-3 text-center">
                  <div className="rounded bg-slate-50 p-2">
                    <div className="text-[11px] text-slate-500">Assigned</div>
                    <div className="text-sm font-semibold text-slate-900">{a.dashboard.total_assigned}</div>
                  </div>
                  <div className="rounded bg-slate-50 p-2">
                    <div className="text-[11px] text-slate-500">Submitted</div>
                    <div className="text-sm font-semibold text-emerald-700">{a.dashboard.submitted}</div>
                  </div>
                  <div className="rounded bg-slate-50 p-2">
                    <div className="text-[11px] text-slate-500">Not Submitted</div>
                    <div className="text-sm font-semibold text-slate-700">{a.dashboard.not_submitted}</div>
                  </div>
                  <div className="rounded bg-slate-50 p-2">
                    <div className="text-[11px] text-slate-500">Under Review</div>
                    <div className="text-sm font-semibold text-amber-700">{a.dashboard.under_review}</div>
                  </div>
                  <div className="rounded bg-slate-50 p-2">
                    <div className="text-[11px] text-slate-500">Evaluated</div>
                    <div className="text-sm font-semibold text-indigo-700">{a.dashboard.evaluated}</div>
                  </div>
                  <div className="rounded bg-slate-50 p-2">
                    <div className="text-[11px] text-slate-500">Overdue</div>
                    <div className="text-sm font-semibold text-rose-700">{a.dashboard.overdue}</div>
                  </div>
                </div>
              )}
            </Card>
          ))}
        </div>
      )}

      {/* Create Assignment Modal */}
      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Create Assignment">
        <form onSubmit={handleCreate} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Batch *</label>
            <select
              required
              value={batchId}
              onChange={(e) => setBatchId(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              <option value="">Select batch...</option>
              {batches.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Title *</label>
            <input
              type="text"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Description *</label>
            <textarea
              rows={2}
              required
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Instructions</label>
            <textarea
              rows={2}
              value={instructions}
              onChange={(e) => setInstructions(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Scope</label>
              <select
                value={assignmentType}
                onChange={(e) => setAssignmentType(e.target.value as "BATCH")}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                <option value="BATCH">Entire Batch</option>
                <option value="SELECTED_STUDENTS">Selected Students</option>
                <option value="GROUP">Group Assignment</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Max Marks</label>
              <input
                type="number"
                min={1}
                max={1000}
                value={maxMarks}
                onChange={(e) => setMaxMarks(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Deadline *</label>
            <input
              type="datetime-local"
              required
              value={deadline}
              onChange={(e) => setDeadline(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Task Material (PDF, DOCX, ZIP, Image)
            </label>
            <input
              type="file"
              accept=".pdf,.docx,.zip,.png,.jpg,.jpeg,.webp"
              onChange={(e) => setAttachmentFile(e.target.files?.[0] || null)}
              className="w-full text-xs text-slate-600"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit">Create Assignment</Button>
          </div>
        </form>
      </Modal>

      {/* Student Submit Modal */}
      <Modal
        open={Boolean(submitTarget)}
        onClose={() => setSubmitTarget(null)}
        title={`Submit: ${submitTarget?.title || ""}`}
      >
        <form onSubmit={handleStudentSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Text Answer / Notes
            </label>
            <textarea
              rows={4}
              value={textAnswer}
              onChange={(e) => setTextAnswer(e.target.value)}
              placeholder="Write your response or summary here..."
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Upload Completed Files (PDF, DOCX, ZIP, Images)
            </label>
            <input
              type="file"
              multiple
              accept=".pdf,.docx,.zip,.png,.jpg,.jpeg,.webp"
              onChange={(e) => setSubmitFiles(e.target.files)}
              className="w-full text-xs text-slate-600"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setSubmitTarget(null)}>
              Cancel
            </Button>
            <Button type="submit">Upload Submission</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
