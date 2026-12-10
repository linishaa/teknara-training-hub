import React from "react";
import { HorizontalBarChart } from "../charts/SimpleCharts";
import { StatCard } from "../ui/StatCard";

export interface BatchMetric {
  id: number;
  name: string;
  code: string;
  student_count: number;
  attendance_rate: number;
  submission_count: number;
}

export const PerformanceTab: React.FC<{
  batchMetrics: BatchMetric[];
  overview: {
    total_assignments: number;
    total_projects: number;
    completed_projects: number;
    average_published_marks: number;
    published_evaluations_count: number;
  };
  accentColor: string;
}> = ({ batchMetrics, overview, accentColor }) => {
  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Published Evaluations"
          value={overview.published_evaluations_count}
        />
        <StatCard
          label="Avg Published Marks"
          value={overview.average_published_marks}
        />
        <StatCard label="Total Projects" value={overview.total_projects} />
        <StatCard label="Completed Projects" value={overview.completed_projects} />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <HorizontalBarChart
          title="Attendance Rate by Batch (%)"
          items={batchMetrics.map((b) => ({
            label: `${b.name} (${b.code})`,
            value: b.attendance_rate,
            max: 100,
            suffix: "%",
            color: accentColor,
          }))}
        />
        <HorizontalBarChart
          title="Enrolled Students by Batch"
          items={batchMetrics.map((b) => ({
            label: `${b.name} (${b.code})`,
            value: b.student_count,
            color: "#0f172a",
          }))}
        />
      </div>
    </div>
  );
};
