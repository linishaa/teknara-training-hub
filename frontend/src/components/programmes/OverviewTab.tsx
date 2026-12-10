import React from "react";
import { Calendar, CheckCircle2, ClipboardList, FolderGit2, Layers, Users } from "lucide-react";
import type { Batch, ClassSession, ProgrammeCard } from "../../types";
import { StatCard } from "../ui/StatCard";
import { Card } from "../ui/Card";
import { Badge } from "../ui/Badge";

export const OverviewTab: React.FC<{
  programme: ProgrammeCard;
  overview: {
    total_assignments: number;
    total_projects: number;
    completed_projects: number;
    average_published_marks: number;
    published_evaluations_count: number;
  };
  sessions: ClassSession[];
  batches: Batch[];
  onNavigateTab: (tab: string) => void;
}> = ({ programme, overview, sessions, batches, onNavigateTab }) => {
  const upcoming = sessions.filter((s) => s.is_upcoming).slice(0, 5);

  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Total Students" value={programme.total_students} icon={Users} />
        <StatCard label="Active Batches" value={programme.active_batches} icon={Layers} />
        <StatCard
          label="Attendance Rate"
          value={`${programme.attendance_summary.attendance_rate}%`}
          sublabel={`${programme.attendance_summary.pending_review} pending review`}
          icon={CheckCircle2}
        />
        <StatCard
          label="Assignments & Projects"
          value={`${overview.total_assignments} / ${overview.total_projects}`}
          sublabel={`Avg published marks: ${overview.average_published_marks}`}
          icon={ClipboardList}
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="p-5">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
              <Calendar className="h-4 w-4 text-slate-400" />
              Upcoming Sessions
            </h3>
            <button
              onClick={() => onNavigateTab("sessions")}
              className="text-xs font-medium text-slate-600 hover:text-slate-900"
            >
              View all
            </button>
          </div>
          {upcoming.length === 0 ? (
            <p className="text-xs text-slate-500 py-4">No upcoming sessions scheduled.</p>
          ) : (
            <div className="divide-y divide-slate-100">
              {upcoming.map((s) => (
                <div key={s.id} className="py-3 flex items-center justify-between gap-4">
                  <div>
                    <div className="text-sm font-medium text-slate-900">{s.topic}</div>
                    <div className="text-xs text-slate-500">
                      {s.batch_name} &middot; {new Date(s.scheduled_start).toLocaleString()}
                    </div>
                  </div>
                  <Badge variant="info">Scheduled</Badge>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
              <FolderGit2 className="h-4 w-4 text-slate-400" />
              Active Batches
            </h3>
            <button
              onClick={() => onNavigateTab("batches")}
              className="text-xs font-medium text-slate-600 hover:text-slate-900"
            >
              Manage batches
            </button>
          </div>
          {batches.length === 0 ? (
            <p className="text-xs text-slate-500 py-4">No batches created in this programme yet.</p>
          ) : (
            <div className="divide-y divide-slate-100">
              {batches.map((b) => (
                <div key={b.id} className="py-3 flex items-center justify-between gap-4">
                  <div>
                    <div className="text-sm font-medium text-slate-900">
                      {b.name} <span className="text-xs text-slate-400">({b.code})</span>
                    </div>
                    <div className="text-xs text-slate-500">
                      {b.student_count || 0} enrolled students
                    </div>
                  </div>
                  <Badge variant={b.status === "ACTIVE" ? "success" : "neutral"}>{b.status}</Badge>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
};
