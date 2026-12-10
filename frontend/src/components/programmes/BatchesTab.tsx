import React, { useState } from "react";
import { Layers, Plus } from "lucide-react";
import { api } from "../../services/api";
import { useToast } from "../../hooks/useToast";
import type { Batch, UserRole } from "../../types";
import { Button } from "../ui/Button";
import { Badge } from "../ui/Badge";
import { DataTable } from "../ui/DataTable";
import { EmptyState } from "../ui/EmptyState";
import { Modal } from "../ui/Modal";

export const BatchesTab: React.FC<{
  programmeId: number;
  batches: Batch[];
  role: UserRole;
  onRefresh: () => void;
}> = ({ programmeId, batches, role, onRefresh }) => {
  const { showToast } = useToast();
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [code, setCode] = useState("");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      await api.post(`/api/programmes/${programmeId}/batches`, {
        name,
        code,
        start_date: startDate || null,
        end_date: endDate || null,
      });
      showToast("Batch created.");
      setOpen(false);
      setName("");
      setCode("");
      setStartDate("");
      setEndDate("");
      onRefresh();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to create batch.", "error");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="text-base font-semibold text-slate-900">Batches</h3>
        {role === "HR_ADMIN" && (
          <Button size="sm" onClick={() => setOpen(true)}>
            <Plus className="h-4 w-4" /> New Batch
          </Button>
        )}
      </div>

      {batches.length === 0 ? (
        <EmptyState
          icon={Layers}
          title="No batches yet"
          description="Create a batch to enrol students, assign trainers, and schedule classes."
        />
      ) : (
        <DataTable
          data={batches}
          rowKey={(b) => b.id}
          columns={[
            {
              key: "name",
              header: "Batch",
              render: (b) => (
                <div>
                  <div className="font-medium text-slate-900">{b.name}</div>
                  <div className="text-xs text-slate-500">{b.code}</div>
                </div>
              ),
            },
            {
              key: "students",
              header: "Students",
              render: (b) => <span className="tabular-nums">{b.student_count ?? 0}</span>,
            },
            {
              key: "trainers",
              header: "Assigned Trainers",
              render: (b) =>
                b.trainers && b.trainers.length > 0
                  ? b.trainers.map((t) => t.full_name).join(", ")
                  : "Unassigned",
            },
            {
              key: "dates",
              header: "Schedule",
              render: (b) => (
                <span className="text-xs text-slate-500">
                  {b.start_date || "—"} to {b.end_date || "—"}
                </span>
              ),
            },
            {
              key: "status",
              header: "Status",
              render: (b) => (
                <Badge variant={b.status === "ACTIVE" ? "success" : "neutral"}>{b.status}</Badge>
              ),
            },
          ]}
        />
      )}

      <Modal open={open} onClose={() => setOpen(false)} title="Create Batch">
        <form onSubmit={handleCreate} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Batch Name *</label>
            <input
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g., AI & ML Cohort Jan 2027"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Batch Code *</label>
            <input
              type="text"
              required
              value={code}
              onChange={(e) => setCode(e.target.value)}
              placeholder="e.g., AIML-2027-01"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Start Date</label>
              <input
                type="date"
                value={startDate}
                onChange={(e) => setStartDate(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">End Date</label>
              <input
                type="date"
                value={endDate}
                onChange={(e) => setEndDate(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={submitting}>
              {submitting ? "Creating..." : "Create Batch"}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
