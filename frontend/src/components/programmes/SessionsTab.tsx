import React, { useState } from "react";
import { Calendar, Copy, Link2, Plus, Share2 } from "lucide-react";
import { api } from "../../services/api";
import { useToast } from "../../hooks/useToast";
import type { Batch, ClassSession, UserRole } from "../../types";
import { Button } from "../ui/Button";
import { Badge } from "../ui/Badge";
import { DataTable } from "../ui/DataTable";
import { EmptyState } from "../ui/EmptyState";
import { Modal } from "../ui/Modal";

export const SessionsTab: React.FC<{
  programmeId: number;
  sessions: ClassSession[];
  batches: Batch[];
  role: UserRole;
  onRefresh: () => void;
  onOpenAttendance: (sessionId: number) => void;
}> = ({ programmeId, sessions, batches, role, onRefresh, onOpenAttendance }) => {
  const { showToast } = useToast();
  const canManage = role === "HR_ADMIN" || role === "TRAINER";

  const [createOpen, setCreateOpen] = useState(false);
  const [batchId, setBatchId] = useState("");
  const [topic, setTopic] = useState("");
  const [description, setDescription] = useState("");
  const [startStr, setStartStr] = useState("");
  const [endStr, setEndStr] = useState("");

  const [linkModalUrl, setLinkModalUrl] = useState("");
  const [linkTopic, setLinkTopic] = useState("");

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post(`/api/programmes/${programmeId}/sessions`, {
        batch_id: Number(batchId),
        topic,
        description,
        scheduled_start: new Date(startStr).toISOString(),
        scheduled_end: new Date(endStr).toISOString(),
      });
      showToast("Class session scheduled.");
      setCreateOpen(false);
      setTopic("");
      setDescription("");
      onRefresh();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to schedule session.", "error");
    }
  };

  const handleGenerateAttendanceLink = async (session: ClassSession) => {
    try {
      const res = await api.post<{ share_url: string }>(
        `/api/sessions/${session.id}/attendance-link`,
        { expires_in_minutes: 120 }
      );
      setLinkTopic(session.topic);
      setLinkModalUrl(res.share_url);
      showToast("Attendance link generated.");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to generate attendance link.", "error");
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="text-base font-semibold text-slate-900">Class Sessions</h3>
        {canManage && (
          <Button size="sm" onClick={() => setCreateOpen(true)}>
            <Plus className="h-4 w-4" /> Schedule Session
          </Button>
        )}
      </div>

      {sessions.length === 0 ? (
        <EmptyState
          icon={Calendar}
          title="No sessions scheduled"
          description="Schedule a class session to generate attendance links and track participation."
        />
      ) : (
        <DataTable
          data={sessions}
          rowKey={(s) => s.id}
          columns={[
            {
              key: "topic",
              header: "Topic",
              render: (s) => (
                <div>
                  <div className="font-medium text-slate-900">{s.topic}</div>
                  {s.description && (
                    <div className="text-xs text-slate-500 line-clamp-1">{s.description}</div>
                  )}
                </div>
              ),
            },
            { key: "batch", header: "Batch", render: (s) => s.batch_name || "" },
            {
              key: "time",
              header: "Date & Time",
              render: (s) => (
                <span className="text-xs text-slate-600">
                  {new Date(s.scheduled_start).toLocaleString()}
                </span>
              ),
            },
            {
              key: "attendance",
              header: "Attendance",
              render: (s) =>
                s.attendance_counts ? (
                  <div className="flex items-center gap-1.5 text-xs">
                    <Badge variant="success">{s.attendance_counts.present} P</Badge>
                    <Badge variant="warning">{s.attendance_counts.pending_review} Pending</Badge>
                    <Badge variant="danger">{s.attendance_counts.absent} A</Badge>
                  </div>
                ) : null,
            },
            {
              key: "actions",
              header: "",
              align: "right",
              render: (s) => (
                <div className="flex items-center justify-end gap-2">
                  <Button size="sm" variant="secondary" onClick={() => onOpenAttendance(s.id)}>
                    Attendance
                  </Button>
                  {canManage && (
                    <Button size="sm" onClick={() => handleGenerateAttendanceLink(s)}>
                      <Link2 className="h-3.5 w-3.5" /> Link
                    </Button>
                  )}
                </div>
              ),
            },
          ]}
        />
      )}

      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Schedule Class Session">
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
            <label className="block text-xs font-medium text-slate-700 mb-1">Class Topic *</label>
            <input
              type="text"
              required
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
              placeholder="e.g., Supervised Learning & Cross-Validation"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Description</label>
            <textarea
              rows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Start *</label>
              <input
                type="datetime-local"
                required
                value={startStr}
                onChange={(e) => setStartStr(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">End *</label>
              <input
                type="datetime-local"
                required
                value={endStr}
                onChange={(e) => setEndStr(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit">Schedule</Button>
          </div>
        </form>
      </Modal>

      <Modal
        open={Boolean(linkModalUrl)}
        onClose={() => setLinkModalUrl("")}
        title="Session Attendance Link"
        subtitle={linkTopic}
      >
        <div className="space-y-3">
          <p className="text-xs text-slate-600">
            Share this link with students in the batch. They must sign in to mark attendance.
          </p>
          <div className="break-all rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-800">
            {linkModalUrl}
          </div>
          <div className="flex gap-2">
            <Button
              size="sm"
              variant="secondary"
              onClick={() => {
                navigator.clipboard.writeText(linkModalUrl);
                showToast("Attendance link copied.");
              }}
            >
              <Copy className="h-3.5 w-3.5" /> Copy
            </Button>
            <a
              href={`https://wa.me/?text=${encodeURIComponent(
                `Mark your attendance for "${linkTopic}": ${linkModalUrl}`
              )}`}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-2.5 py-1.5 text-xs font-medium text-white hover:bg-emerald-700"
            >
              <Share2 className="h-3.5 w-3.5" /> Share via WhatsApp
            </a>
          </div>
        </div>
      </Modal>
    </div>
  );
};
