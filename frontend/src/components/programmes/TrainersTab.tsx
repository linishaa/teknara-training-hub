import React, { useEffect, useState } from "react";
import { Trash2, UserPlus, Users } from "lucide-react";
import { api } from "../../services/api";
import { useToast } from "../../hooks/useToast";
import type { Batch, User, UserRole } from "../../types";
import { Button } from "../ui/Button";
import { DataTable } from "../ui/DataTable";
import { EmptyState } from "../ui/EmptyState";
import { Modal } from "../ui/Modal";

interface TrainerAssignment {
  assignment_id: number;
  trainer_id: number;
  full_name: string;
  email: string;
  batch_id: number;
  batch_name: string;
  batch_code: string;
}

export const TrainersTab: React.FC<{
  programmeId: number;
  batches: Batch[];
  role: UserRole;
  onRefresh: () => void;
}> = ({ programmeId, batches, role, onRefresh }) => {
  const { showToast } = useToast();
  const [assignments, setAssignments] = useState<TrainerAssignment[]>([]);
  const [allTrainers, setAllTrainers] = useState<User[]>([]);
  const [open, setOpen] = useState(false);
  const [trainerId, setTrainerId] = useState("");
  const [batchId, setBatchId] = useState("");

  const loadData = async () => {
    const res = await api.get<{ trainers: TrainerAssignment[] }>(
      `/api/programmes/${programmeId}/trainers`
    );
    setAssignments(res.trainers);
    if (role === "HR_ADMIN") {
      const usersRes = await api.get<{ users: User[] }>("/api/admin/users?role=TRAINER");
      setAllTrainers(usersRes.users.filter((u) => u.is_active));
    }
  };

  useEffect(() => {
    loadData();
  }, [programmeId]);

  const handleAssign = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post(`/api/programmes/${programmeId}/trainers/assign`, {
        trainer_id: Number(trainerId),
        batch_id: Number(batchId),
      });
      showToast("Trainer assigned to batch.");
      setOpen(false);
      loadData();
      onRefresh();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to assign trainer.", "error");
    }
  };

  const handleUnassign = async (assignmentId: number) => {
    try {
      await api.delete(`/api/programmes/${programmeId}/trainers/${assignmentId}`);
      showToast("Trainer unassigned.");
      loadData();
      onRefresh();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to remove trainer.", "error");
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="text-base font-semibold text-slate-900">Assigned Trainers</h3>
        {role === "HR_ADMIN" && (
          <Button size="sm" onClick={() => setOpen(true)}>
            <UserPlus className="h-4 w-4" /> Assign Trainer
          </Button>
        )}
      </div>

      {assignments.length === 0 ? (
        <EmptyState
          icon={Users}
          title="No trainers assigned"
          description="Assign trainers to batches so they can schedule classes, track attendance, and grade work."
        />
      ) : (
        <DataTable
          data={assignments}
          rowKey={(r) => r.assignment_id}
          columns={[
            {
              key: "name",
              header: "Trainer",
              render: (r) => (
                <div>
                  <div className="font-medium text-slate-900">{r.full_name}</div>
                  <div className="text-xs text-slate-500">{r.email}</div>
                </div>
              ),
            },
            {
              key: "batch",
              header: "Batch",
              render: (r) => `${r.batch_name} (${r.batch_code})`,
            },
            ...(role === "HR_ADMIN"
              ? [
                  {
                    key: "actions",
                    header: "",
                    align: "right" as const,
                    render: (r: TrainerAssignment) => (
                      <Button variant="ghost" size="sm" onClick={() => handleUnassign(r.assignment_id)}>
                        <Trash2 className="h-4 w-4 text-rose-500" />
                      </Button>
                    ),
                  },
                ]
              : []),
          ]}
        />
      )}

      <Modal open={open} onClose={() => setOpen(false)} title="Assign Trainer to Batch">
        <form onSubmit={handleAssign} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Trainer</label>
            <select
              required
              value={trainerId}
              onChange={(e) => setTrainerId(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              <option value="">Select trainer...</option>
              {allTrainers.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.full_name} ({t.email})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Batch</label>
            <select
              required
              value={batchId}
              onChange={(e) => setBatchId(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              <option value="">Select batch...</option>
              {batches.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name} ({b.code})
                </option>
              ))}
            </select>
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setOpen(false)}>
              Cancel
            </Button>
            <Button type="submit">Assign</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
