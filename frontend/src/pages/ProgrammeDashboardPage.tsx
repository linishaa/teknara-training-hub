import React, { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { api } from "../services/api";
import { useAuth } from "../hooks/useAuth";
import type { Batch, ClassSession, ProgrammeCard } from "../types";
import { OverviewTab } from "../components/programmes/OverviewTab";
import { StudentsTab } from "../components/programmes/StudentsTab";
import { BatchesTab } from "../components/programmes/BatchesTab";
import { TrainersTab } from "../components/programmes/TrainersTab";
import { SessionsTab } from "../components/programmes/SessionsTab";
import { AttendanceTab } from "../components/programmes/AttendanceTab";
import { AssignmentsTab } from "../components/programmes/AssignmentsTab";
import { SubmissionsTab } from "../components/programmes/SubmissionsTab";
import { EvaluationsTab } from "../components/programmes/EvaluationsTab";
import { ProjectsTab } from "../components/programmes/ProjectsTab";
import { PerformanceTab, type BatchMetric } from "../components/programmes/PerformanceTab";

const TABS = [
  { id: "overview", label: "Overview" },
  { id: "students", label: "Students" },
  { id: "batches", label: "Batches" },
  { id: "trainers", label: "Trainers" },
  { id: "sessions", label: "Sessions" },
  { id: "attendance", label: "Attendance" },
  { id: "assignments", label: "Tasks & Assignments" },
  { id: "submissions", label: "Submissions" },
  { id: "evaluations", label: "Evaluations" },
  { id: "projects", label: "Projects" },
  { id: "performance", label: "Performance" },
];

export const ProgrammeDashboardPage: React.FC = () => {
  const { slug } = useParams<{ slug: string }>();
  const { user } = useAuth();

  const [activeTab, setActiveTab] = useState("overview");
  const [selectedSessionId, setSelectedSessionId] = useState<number | null>(null);
  const [programme, setProgramme] = useState<ProgrammeCard | null>(null);
  const [overview, setOverview] = useState({
    total_assignments: 0,
    total_projects: 0,
    completed_projects: 0,
    average_published_marks: 0,
    published_evaluations_count: 0,
  });
  const [batchMetrics, setBatchMetrics] = useState<BatchMetric[]>([]);
  const [batches, setBatches] = useState<Batch[]>([]);
  const [sessions, setSessions] = useState<ClassSession[]>([]);
  const [error, setError] = useState("");

  const loadDashboard = useCallback(async () => {
    if (!slug) return;
    setError("");
    try {
      const detail = await api.get<{
        programme: ProgrammeCard;
        overview: typeof overview;
        batch_metrics: BatchMetric[];
      }>(`/api/programmes/${slug}`);
      setProgramme(detail.programme);
      setOverview(detail.overview);
      setBatchMetrics(detail.batch_metrics);

      const [bRes, sRes] = await Promise.all([
        api.get<{ batches: Batch[] }>(`/api/programmes/${detail.programme.id}/batches`),
        api.get<{ sessions: ClassSession[] }>(`/api/programmes/${detail.programme.id}/sessions`),
      ]);
      setBatches(bRes.batches);
      setSessions(sRes.sessions);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load programme dashboard.");
    }
  }, [slug]);

  useEffect(() => {
    setActiveTab("overview");
    loadDashboard();
  }, [loadDashboard]);

  if (error) {
    return (
      <div className="rounded-xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-700">
        {error}
      </div>
    );
  }

  if (!programme || !user) {
    return <div className="h-64 animate-pulse rounded-2xl bg-white border border-slate-200" />;
  }

  return (
    <div className="space-y-6">
      <div>
        <div className="flex items-center gap-2.5">
          <span
            className="inline-block h-3 w-3 rounded-full"
            style={{ backgroundColor: programme.accent_color }}
          />
          <h1 className="text-xl font-semibold tracking-tight text-slate-900">
            {programme.name}
          </h1>
        </div>
        <p className="mt-1 text-sm text-slate-500 max-w-3xl">{programme.description}</p>
      </div>

      {/* 11-tab horizontal navigation */}
      <div className="border-b border-slate-200 overflow-x-auto">
        <nav className="-mb-px flex gap-5">
          {TABS.map((t) => {
            const active = activeTab === t.id;
            return (
              <button
                key={t.id}
                onClick={() => setActiveTab(t.id)}
                className={`whitespace-nowrap border-b-2 pb-3 text-sm font-medium transition-colors ${
                  active
                    ? "border-slate-900 text-slate-900"
                    : "border-transparent text-slate-500 hover:border-slate-300 hover:text-slate-700"
                }`}
              >
                {t.label}
              </button>
            );
          })}
        </nav>
      </div>

      {activeTab === "overview" && (
        <OverviewTab
          programme={programme}
          overview={overview}
          sessions={sessions}
          batches={batches}
          onNavigateTab={setActiveTab}
        />
      )}
      {activeTab === "students" && (
        <StudentsTab
          programmeId={programme.id}
          batches={batches}
          role={user.role}
          onRefreshParent={loadDashboard}
        />
      )}
      {activeTab === "batches" && (
        <BatchesTab
          programmeId={programme.id}
          batches={batches}
          role={user.role}
          onRefresh={loadDashboard}
        />
      )}
      {activeTab === "trainers" && (
        <TrainersTab
          programmeId={programme.id}
          batches={batches}
          role={user.role}
          onRefresh={loadDashboard}
        />
      )}
      {activeTab === "sessions" && (
        <SessionsTab
          programmeId={programme.id}
          sessions={sessions}
          batches={batches}
          role={user.role}
          onRefresh={loadDashboard}
          onOpenAttendance={(sid) => {
            setSelectedSessionId(sid);
            setActiveTab("attendance");
          }}
        />
      )}
      {activeTab === "attendance" && (
        <AttendanceTab
          programmeId={programme.id}
          sessions={sessions}
          initialSessionId={selectedSessionId}
          role={user.role}
          onRefreshParent={loadDashboard}
        />
      )}
      {activeTab === "assignments" && (
        <AssignmentsTab
          programmeId={programme.id}
          batches={batches}
          role={user.role}
          onRefreshParent={loadDashboard}
        />
      )}
      {activeTab === "submissions" && (
        <SubmissionsTab programmeId={programme.id} role={user.role} />
      )}
      {activeTab === "evaluations" && (
        <EvaluationsTab programmeId={programme.id} role={user.role} />
      )}
      {activeTab === "projects" && (
        <ProjectsTab
          programmeId={programme.id}
          batches={batches}
          role={user.role}
          onRefreshParent={loadDashboard}
        />
      )}
      {activeTab === "performance" && (
        <PerformanceTab
          batchMetrics={batchMetrics}
          overview={overview}
          accentColor={programme.accent_color}
        />
      )}
    </div>
  );
};
