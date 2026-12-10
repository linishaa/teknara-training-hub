import React, { useEffect, useState } from "react";
import { Award } from "lucide-react";
import { api } from "../../services/api";
import type { EvaluationItem, UserRole } from "../../types";
import { Badge } from "../ui/Badge";
import { DataTable } from "../ui/DataTable";
import { EmptyState } from "../ui/EmptyState";

export const EvaluationsTab: React.FC<{
  programmeId: number;
  role: UserRole;
}> = ({ programmeId, role }) => {
  const [evaluations, setEvaluations] = useState<EvaluationItem[]>([]);

  useEffect(() => {
    api
      .get<{ evaluations: EvaluationItem[] }>(`/api/programmes/${programmeId}/evaluations`)
      .then((res) => setEvaluations(res.evaluations));
  }, [programmeId]);

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="text-base font-semibold text-slate-900">Evaluations & Marks</h3>
        {role === "STUDENT" && (
          <span className="text-xs text-slate-500">
            Showing published results only.
          </span>
        )}
      </div>

      {evaluations.length === 0 ? (
        <EmptyState
          icon={Award}
          title="No evaluations available"
          description={
            role === "STUDENT"
              ? "Published marks and trainer feedback will appear here once released."
              : "Evaluate student submissions in the Submissions tab to record marks and feedback."
          }
        />
      ) : (
        <DataTable
          data={evaluations}
          rowKey={(e) => e.id}
          columns={[
            {
              key: "assignment",
              header: "Assignment",
              render: (e) => (
                <div>
                  <div className="font-medium text-slate-900">{e.assignment_title}</div>
                  <div className="text-xs text-slate-500">{e.assignment_type}</div>
                </div>
              ),
            },
            { key: "student", header: "Student", render: (e) => e.student_name },
            {
              key: "marks",
              header: "Marks",
              render: (e) => (
                <span className="font-semibold text-slate-900 tabular-nums">
                  {e.marks} / {e.max_marks}
                </span>
              ),
            },
            {
              key: "feedback",
              header: "Feedback",
              render: (e) => (
                <span className="text-xs text-slate-600">{e.feedback || "—"}</span>
              ),
            },
            {
              key: "status",
              header: "Status",
              render: (e) => (
                <Badge variant={e.status === "PUBLISHED" ? "success" : "warning"}>
                  {e.status}
                </Badge>
              ),
            },
          ]}
        />
      )}
    </div>
  );
};
