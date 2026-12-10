import React, { useEffect, useState } from "react";
import { Download } from "lucide-react";
import { api } from "../services/api";
import { Button } from "../components/ui/Button";
import { DataTable } from "../components/ui/DataTable";
import { HorizontalBarChart } from "../components/charts/SimpleCharts";

interface HRReport {
  programmes: {
    programme_id: number;
    programme_name: string;
    total_students: number;
    total_batches: number;
    attendance_rate: number;
    average_published_marks: number;
    total_projects: number;
    completed_projects: number;
  }[];
  batches: {
    batch_id: number;
    batch_name: string;
    batch_code: string;
    programme_name: string;
    students: number;
    sessions: number;
    attendance_rate: number;
    assignments: number;
    submissions: number;
  }[];
  students: {
    student_id: number;
    full_name: string;
    email: string;
    programme_name: string;
    batch_name: string;
    attendance_rate: number;
    assignments_submitted: number;
    average_marks: number | null;
    last_login_at: string | null;
  }[];
}

export const HRReportsPage: React.FC = () => {
  const [report, setReport] = useState<HRReport | null>(null);
  const [programmeId, setProgrammeId] = useState("");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");

  const buildQuery = (extra = "") => {
    const params = new URLSearchParams();
    if (programmeId) params.set("programme_id", programmeId);
    if (startDate) params.set("start_date", new Date(startDate).toISOString());
    if (endDate) params.set("end_date", new Date(endDate).toISOString());
    if (extra) params.set("format", extra);
    const qs = params.toString();
    return qs ? `?${qs}` : "";
  };

  const loadReport = async () => {
    const res = await api.get<HRReport>(`/api/reports/hr-performance${buildQuery()}`);
    setReport(res);
  };

  useEffect(() => {
    loadReport();
  }, [programmeId, startDate, endDate]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-slate-200 pb-5">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-900">
            HR & Admin Performance Overview
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Programme-level metrics, batch comparisons, attendance, and published assessment marks.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={programmeId}
            onChange={(e) => setProgrammeId(e.target.value)}
            className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs"
          >
            <option value="">All Programmes</option>
            <option value="1">AI & ML with Python</option>
            <option value="2">Full Stack Python</option>
            <option value="3">Data Science</option>
          </select>
          <input
            type="date"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
            className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs"
          />
          <input
            type="date"
            value={endDate}
            onChange={(e) => setEndDate(e.target.value)}
            className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs"
          />
          <a
            href={`/api/reports/hr-performance${buildQuery("csv")}`}
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
          >
            <Download className="h-3.5 w-3.5" /> Export CSV
          </a>
        </div>
      </div>

      {report && (
        <>
          <div className="grid gap-6 lg:grid-cols-2">
            <HorizontalBarChart
              title="Programme Attendance Rate (%)"
              items={report.programmes.map((p) => ({
                label: p.programme_name,
                value: p.attendance_rate,
                max: 100,
                suffix: "%",
                color: "#2563eb",
              }))}
            />
            <HorizontalBarChart
              title="Average Published Marks by Programme"
              items={report.programmes.map((p) => ({
                label: p.programme_name,
                value: p.average_published_marks,
                max: 100,
                color: "#059669",
              }))}
            />
          </div>

          <div className="space-y-3">
            <h2 className="text-base font-semibold text-slate-900">Batch Comparisons</h2>
            <DataTable
              data={report.batches}
              rowKey={(b) => b.batch_id}
              columns={[
                { key: "prog", header: "Programme", render: (b) => b.programme_name },
                {
                  key: "batch",
                  header: "Batch",
                  render: (b) => `${b.batch_name} (${b.batch_code})`,
                },
                { key: "stu", header: "Students", render: (b) => b.students },
                { key: "sess", header: "Sessions", render: (b) => b.sessions },
                {
                  key: "att",
                  header: "Attendance %",
                  render: (b) => `${b.attendance_rate}%`,
                },
                { key: "subs", header: "Submissions", render: (b) => b.submissions },
              ]}
            />
          </div>

          <div className="space-y-3">
            <h2 className="text-base font-semibold text-slate-900">Student Activity</h2>
            <DataTable
              data={report.students}
              rowKey={(s) => `${s.student_id}-${s.batch_name}`}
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
                { key: "prog", header: "Programme", render: (s) => s.programme_name },
                { key: "batch", header: "Batch", render: (s) => s.batch_name },
                {
                  key: "att",
                  header: "Attendance %",
                  render: (s) => `${s.attendance_rate}%`,
                },
                {
                  key: "subs",
                  header: "Submitted Tasks",
                  render: (s) => s.assignments_submitted,
                },
                {
                  key: "avg",
                  header: "Avg Marks",
                  render: (s) => (s.average_marks !== null ? s.average_marks : "—"),
                },
              ]}
            />
          </div>
        </>
      )}
    </div>
  );
};
