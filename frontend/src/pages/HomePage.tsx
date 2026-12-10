import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight, Calendar, CheckCircle2, Layers, Users } from "lucide-react";
import { api } from "../services/api";
import { useAuth } from "../hooks/useAuth";
import type { ProgrammeCard } from "../types";
import { Button } from "../components/ui/Button";

export const HomePage: React.FC = () => {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [programmes, setProgrammes] = useState<ProgrammeCard[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get<{ programmes: ProgrammeCard[] }>("/api/programmes")
      .then((res) => setProgrammes(res.programmes))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-8">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between border-b border-slate-200 pb-6">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            TEKNARA IT SOLUTIONS
          </p>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight text-slate-900">
            Teknara Training Hub
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Select a training programme to manage batches, sessions, attendance, assignments, and projects.
          </p>
        </div>
        {user?.role === "HR_ADMIN" && (
          <Button variant="secondary" onClick={() => navigate("/reports")}>
            HR Performance Overview
          </Button>
        )}
      </div>

      {loading ? (
        <div className="grid gap-6 lg:grid-cols-3">
          {[1, 2, 3].map((i) => (
            <div key={i} className="h-72 rounded-2xl border border-slate-200 bg-white p-6 animate-pulse" />
          ))}
        </div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          {programmes.map((prog) => {
            const hasAccess =
              user?.role === "HR_ADMIN" ||
              (user?.role === "TRAINER" && user.assigned_programme_ids?.includes(prog.id)) ||
              (user?.role === "STUDENT" && user.enrolled_programme_ids?.includes(prog.id));

            return (
              <div
                key={prog.id}
                className="group flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-6 shadow-sm transition-all hover:border-slate-300 hover:shadow-md"
              >
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <span
                      className="inline-block h-2.5 w-2.5 rounded-full"
                      style={{ backgroundColor: prog.accent_color }}
                    />
                    <span className="text-xs font-medium text-slate-400">
                      {prog.active_batches} active {prog.active_batches === 1 ? "batch" : "batches"}
                    </span>
                  </div>

                  <h2 className="mt-4 text-lg font-semibold tracking-tight text-slate-900">
                    {prog.name}
                  </h2>
                  <p className="mt-2 text-sm text-slate-600 leading-relaxed line-clamp-3">
                    {prog.description}
                  </p>

                  <div className="mt-6 grid grid-cols-2 gap-3 border-t border-slate-100 pt-5">
                    <div className="rounded-lg bg-slate-50 p-3">
                      <div className="flex items-center gap-1.5 text-xs text-slate-500">
                        <Users className="h-3.5 w-3.5" /> Total Students
                      </div>
                      <div className="mt-1 text-lg font-semibold text-slate-900 tabular-nums">
                        {prog.total_students}
                      </div>
                    </div>

                    <div className="rounded-lg bg-slate-50 p-3">
                      <div className="flex items-center gap-1.5 text-xs text-slate-500">
                        <Layers className="h-3.5 w-3.5" /> Active Batches
                      </div>
                      <div className="mt-1 text-lg font-semibold text-slate-900 tabular-nums">
                        {prog.active_batches}
                      </div>
                    </div>

                    <div className="rounded-lg bg-slate-50 p-3">
                      <div className="flex items-center gap-1.5 text-xs text-slate-500">
                        <Calendar className="h-3.5 w-3.5" /> Upcoming Sessions
                      </div>
                      <div className="mt-1 text-lg font-semibold text-slate-900 tabular-nums">
                        {prog.upcoming_sessions}
                      </div>
                    </div>

                    <div className="rounded-lg bg-slate-50 p-3">
                      <div className="flex items-center gap-1.5 text-xs text-slate-500">
                        <CheckCircle2 className="h-3.5 w-3.5" /> Attendance Rate
                      </div>
                      <div className="mt-1 text-lg font-semibold text-slate-900 tabular-nums">
                        {prog.attendance_summary.attendance_rate}%
                      </div>
                    </div>
                  </div>
                </div>

                <div className="mt-6">
                  {hasAccess ? (
                    <Button
                      className="w-full justify-between"
                      onClick={() => navigate(`/programmes/${prog.slug}`)}
                    >
                      <span>Open Dashboard</span>
                      <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" />
                    </Button>
                  ) : (
                    <Button variant="secondary" disabled className="w-full justify-center">
                      Not Enrolled / Assigned
                    </Button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
