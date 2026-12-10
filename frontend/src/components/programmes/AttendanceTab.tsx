import React, { useEffect, useState } from "react";
import { CheckCircle2 } from "lucide-react";
import { api } from "../../services/api";
import { useToast } from "../../hooks/useToast";
import type { AttendanceRecordItem, ClassSession, UserRole } from "../../types";
import { Badge } from "../ui/Badge";
import { Button } from "../ui/Button";
import { DataTable } from "../ui/DataTable";
import { EmptyState } from "../ui/EmptyState";

interface StudentSummary {
  student_id: number;
  full_name: string;
  email: string;
  present: number;
  absent: number;
  pending_review: number;
  attendance_percentage: number;
}

export const AttendanceTab: React.FC<{
  programmeId: number;
  sessions: ClassSession[];
  initialSessionId: number | null;
  role: UserRole;
  onRefreshParent: () => void;
}> = ({ programmeId, sessions, initialSessionId, role, onRefreshParent }) => {
  const { showToast } = useToast();
  const canReview = role === "HR_ADMIN" || role === "TRAINER";
  const [selectedSessionId, setSelectedSessionId] = useState<string>(
    initialSessionId ? String(initialSessionId) : sessions[0] ? String(sessions[0].id) : ""
  );
  const [records, setRecords] = useState<AttendanceRecordItem[]>([]);
  const [studentSummary, setStudentSummary] = useState<StudentSummary[]>([]);
  const [viewMode, setViewMode] = useState<"session" | "student">("session");

  useEffect(() => {
    if (initialSessionId) setSelectedSessionId(String(initialSessionId));
  }, [initialSessionId]);

  const loadSessionAttendance = async (sid: string) => {
    if (!sid) return;
    const res = await api.get<{ records: AttendanceRecordItem[] }>(
      `/api/sessions/${sid}/attendance`
    );
    setRecords(res.records);
  };

  const loadStudentReport = async () => {
    const res = await api.get<{ student_summary: StudentSummary[] }>(
      `/api/programmes/${programmeId}/attendance/report`
    );
    setStudentSummary(res.student_summary);
  };

  useEffect(() => {
    if (viewMode === "session" && selectedSessionId) {
      loadSessionAttendance(selectedSessionId);
    } else if (viewMode === "student") {
      loadStudentReport();
    }
  }, [viewMode, selectedSessionId, programmeId]);

  const handleStatusChange = async (
    recordId: number,
    newStatus: "PRESENT" | "ABSENT" | "PENDING_REVIEW"
  ) => {
    const reason = window.prompt(`Reason for marking ${newStatus}:`, "Trainer session review");
    if (reason === null) return;
    try {
      await api.patch(`/api/attendance/records/${recordId}`, {
        status: newStatus,
        reason: reason || "Trainer review",
      });
      showToast(`Attendance updated to ${newStatus}.`);
      loadSessionAttendance(selectedSessionId);
      onRefreshParent();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to update attendance.", "error");
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Button
            size="sm"
            variant={viewMode === "session" ? "primary" : "secondary"}
            onClick={() => setViewMode("session")}
          >
            Session-wise
          </Button>
          <Button
            size="sm"
            variant={viewMode === "student" ? "primary" : "secondary"}
            onClick={() => setViewMode("student")}
          >
            Student-wise Summary
          </Button>
        </div>

        {viewMode === "session" && (
          <select
            value={selectedSessionId}
            onChange={(e) => setSelectedSessionId(e.target.value)}
            className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-sm text-slate-700"
          >
            <option value="">Select session...</option>
            {sessions.map((s) => (
              <option key={s.id} value={s.id}>
                {s.topic} ({new Date(s.scheduled_start).toLocaleDateString()})
              </option>
            ))}
          </select>
        )}
      </div>

      {viewMode === "session" ? (
        !selectedSessionId || records.length === 0 ? (
          <EmptyState
            icon={CheckCircle2}
            title="No attendance records"
            description="Select a scheduled session to monitor check-ins and review pending students."
          />
        ) : (
          <DataTable
            data={records}
            rowKey={(r) => r.id}
            columns={[
              {
                key: "student",
                header: "Student",
                render: (r) => (
                  <div>
                    <div className="font-medium text-slate-900">{r.student_name}</div>
                    <div className="text-xs text-slate-500">{r.student_email}</div>
                  </div>
                ),
              },
              {
                key: "checkin",
                header: "Check-in Time",
                render: (r) =>
                  r.checked_in_at ? new Date(r.checked_in_at).toLocaleTimeString() : "—",
              },
              {
                key: "status",
                header: "Status",
                render: (r) => (
                  <Badge
                    variant={
                      r.status === "PRESENT"
                        ? "success"
                        : r.status === "ABSENT"
                        ? "danger"
                        : "warning"
                    }
                  >
                    {r.status.replace("_", " ")}
                  </Badge>
                ),
              },
              ...(canReview
                ? [
                    {
                      key: "review",
                      header: "Trainer Review",
                      align: "right" as const,
                      render: (r: AttendanceRecordItem) => (
                        <div className="flex justify-end gap-1.5">
                          <Button
                            size="sm"
                            variant="secondary"
                            onClick={() => handleStatusChange(r.id, "PRESENT")}
                          >
                            Present
                          </Button>
                          <Button
                            size="sm"
                            variant="secondary"
                            onClick={() => handleStatusChange(r.id, "ABSENT")}
                          >
                            Absent
                          </Button>
                        </div>
                      ),
                    },
                  ]
                : []),
            ]}
          />
        )
      ) : (
        <DataTable
          data={studentSummary}
          rowKey={(s) => s.student_id}
          columns={[
            {
              key: "name",
              header: "Student",
              render: (s) => (
                <div>
                  <div className="font-medium text-slate-900">{s.full_name}</div>
                  <div className="text-xs text-slate-500">{s.email}</div>
                </div>
              ),
            },
            { key: "present", header: "Present", render: (s) => s.present },
            { key: "absent", header: "Absent", render: (s) => s.absent },
            { key: "pending", header: "Pending Review", render: (s) => s.pending_review },
            {
              key: "pct",
              header: "Attendance %",
              render: (s) => (
                <span className="font-semibold text-slate-900 tabular-nums">
                  {s.attendance_percentage}%
                </span>
              ),
            },
          ]}
        />
      )}
    </div>
  );
};
