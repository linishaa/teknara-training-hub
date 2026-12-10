import React, { useEffect, useState } from "react";
import { CheckCircle2, Download, FolderGit2, Plus, Upload } from "lucide-react";
import { api } from "../../services/api";
import { useToast } from "../../hooks/useToast";
import type { Batch, ProjectItem, StudentRecord, UserRole } from "../../types";
import { Badge } from "../ui/Badge";
import { Button } from "../ui/Button";
import { Card } from "../ui/Card";
import { EmptyState } from "../ui/EmptyState";
import { Modal } from "../ui/Modal";

export const ProjectsTab: React.FC<{
  programmeId: number;
  batches: Batch[];
  role: UserRole;
  onRefreshParent: () => void;
}> = ({ programmeId, batches, role, onRefreshParent }) => {
  const { showToast } = useToast();
  const canManage = role === "HR_ADMIN" || role === "TRAINER";

  const [projects, setProjects] = useState<ProjectItem[]>([]);
  const [students, setStudents] = useState<StudentRecord[]>([]);
  const [createOpen, setCreateOpen] = useState(false);

  const [batchId, setBatchId] = useState("");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [projectType, setProjectType] = useState<"INDIVIDUAL" | "GROUP">("INDIVIDUAL");
  const [selectedStudents, setSelectedStudents] = useState<number[]>([]);
  const [milestoneText, setMilestoneText] = useState("Proposal & Architecture\nCore Implementation\nFinal Presentation");
  const [deadline, setDeadline] = useState("");

  // Progress update modal
  const [updateProject, setUpdateProject] = useState<ProjectItem | null>(null);
  const [updateContent, setUpdateContent] = useState("");
  const [progressPercent, setProgressPercent] = useState("50");

  const loadProjects = async () => {
    const res = await api.get<{ projects: ProjectItem[] }>(
      `/api/programmes/${programmeId}/projects`
    );
    setProjects(res.projects);
    if (canManage) {
      const stuRes = await api.get<{ students: StudentRecord[] }>(
        `/api/programmes/${programmeId}/students`
      );
      setStudents(stuRes.students);
    }
  };

  useEffect(() => {
    loadProjects();
  }, [programmeId]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    const milestones = milestoneText
      .split("\n")
      .map((line) => line.trim())
      .filter(Boolean)
      .map((t) => ({ title: t }));

    try {
      await api.post(`/api/programmes/${programmeId}/projects`, {
        batch_id: Number(batchId),
        title,
        description,
        project_type: projectType,
        student_ids: selectedStudents,
        deadline: deadline ? new Date(deadline).toISOString() : null,
        milestones,
      });
      showToast("Project created.");
      setCreateOpen(false);
      setTitle("");
      setDescription("");
      setSelectedStudents([]);
      loadProjects();
      onRefreshParent();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to create project.", "error");
    }
  };

  const handleSubmitMilestone = async (projectId: number, milestoneId: number) => {
    const notes = window.prompt("Milestone submission summary / GitHub or deliverable notes:");
    if (!notes) return;
    try {
      await api.post(`/api/projects/${projectId}/milestones/${milestoneId}/submit`, { notes });
      showToast("Milestone submitted for review.");
      loadProjects();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to submit milestone.", "error");
    }
  };

  const handleReviewMilestone = async (
    projectId: number,
    milestoneId: number,
    status: "APPROVED" | "REVISION_REQUESTED"
  ) => {
    const feedback = window.prompt("Trainer feedback (optional):") || "";
    try {
      await api.patch(`/api/projects/${projectId}/milestones/${milestoneId}/review`, {
        status,
        trainer_feedback: feedback,
      });
      showToast(`Milestone marked ${status}.`);
      loadProjects();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to review milestone.", "error");
    }
  };

  const handlePostUpdate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!updateProject) return;
    try {
      await api.post(`/api/projects/${updateProject.id}/updates`, {
        content: updateContent,
        progress_percent: Number(progressPercent) || 0,
      });
      showToast("Progress update posted.");
      setUpdateProject(null);
      setUpdateContent("");
      loadProjects();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to post update.", "error");
    }
  };

  const handleFileUpload = async (projectId: number, file: File | null) => {
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    try {
      await api.post(`/api/projects/${projectId}/files`, fd);
      showToast("Project file uploaded.");
      loadProjects();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Upload failed.", "error");
    }
  };

  const batchStudents = students.filter((s) => !batchId || s.batch_id === Number(batchId));

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="text-base font-semibold text-slate-900">Student Projects</h3>
        {canManage && (
          <Button size="sm" onClick={() => setCreateOpen(true)}>
            <Plus className="h-4 w-4" /> New Project
          </Button>
        )}
      </div>

      {projects.length === 0 ? (
        <EmptyState
          icon={FolderGit2}
          title="No projects assigned"
          description="Assign individual or group capstone projects with milestones and progress tracking."
        />
      ) : (
        <div className="space-y-5">
          {projects.map((p) => (
            <Card key={p.id} className="p-5 space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                  <div className="flex items-center gap-2">
                    <h4 className="text-base font-semibold text-slate-900">{p.title}</h4>
                    <Badge variant="info">{p.project_type}</Badge>
                    <Badge variant={p.status === "COMPLETED" ? "success" : "neutral"}>
                      {p.status.replace("_", " ")}
                    </Badge>
                  </div>
                  <p className="mt-1 text-sm text-slate-600">{p.description}</p>
                  <div className="mt-2 text-xs text-slate-500">
                    Batch: {p.batch_name} &middot; Members:{" "}
                    {p.members.map((m) => m.full_name).join(", ") || "None"}
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  <Button size="sm" variant="secondary" onClick={() => setUpdateProject(p)}>
                    Post Update
                  </Button>
                  <label className="cursor-pointer inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50">
                    <Upload className="h-3.5 w-3.5" /> Upload File
                    <input
                      type="file"
                      className="hidden"
                      accept=".pdf,.docx,.zip,.png,.jpg,.jpeg,.webp"
                      onChange={(e) => handleFileUpload(p.id, e.target.files?.[0] || null)}
                    />
                  </label>
                </div>
              </div>

              {/* Completion Progress */}
              <div>
                <div className="flex justify-between text-xs mb-1">
                  <span className="text-slate-500">Milestone Completion</span>
                  <span className="font-semibold text-slate-900 tabular-nums">
                    {p.completion_percent}%
                  </span>
                </div>
                <div className="h-2 rounded-full bg-slate-100 overflow-hidden">
                  <div
                    className="h-full bg-slate-900 rounded-full"
                    style={{ width: `${p.completion_percent}%` }}
                  />
                </div>
              </div>

              {/* Milestones */}
              {p.milestones.length > 0 && (
                <div className="border-t border-slate-100 pt-3 space-y-2">
                  <div className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                    Milestones
                  </div>
                  {p.milestones.map((m) => (
                    <div
                      key={m.id}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-slate-50 px-3 py-2 text-xs"
                    >
                      <div className="flex items-center gap-2">
                        <CheckCircle2
                          className={`h-4 w-4 ${
                            m.is_completed ? "text-emerald-600" : "text-slate-300"
                          }`}
                        />
                        <span className="font-medium text-slate-800">{m.title}</span>
                        <Badge
                          variant={
                            m.status === "APPROVED"
                              ? "success"
                              : m.status === "SUBMITTED"
                              ? "info"
                              : m.status === "REVISION_REQUESTED"
                              ? "warning"
                              : "neutral"
                          }
                        >
                          {m.status}
                        </Badge>
                      </div>
                      <div className="flex items-center gap-1.5">
                        {role === "STUDENT" && m.status !== "APPROVED" && (
                          <Button
                            size="sm"
                            variant="secondary"
                            onClick={() => handleSubmitMilestone(p.id, m.id)}
                          >
                            Submit
                          </Button>
                        )}
                        {canManage && m.status === "SUBMITTED" && (
                          <>
                            <Button
                              size="sm"
                              variant="secondary"
                              onClick={() => handleReviewMilestone(p.id, m.id, "APPROVED")}
                            >
                              Approve
                            </Button>
                            <Button
                              size="sm"
                              variant="ghost"
                              onClick={() => handleReviewMilestone(p.id, m.id, "REVISION_REQUESTED")}
                            >
                              Request Revision
                            </Button>
                          </>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {/* Files */}
              {p.files.length > 0 && (
                <div className="flex flex-wrap gap-2 border-t border-slate-100 pt-3">
                  {p.files.map((f) => (
                    <a
                      key={f.id}
                      href={`/api/project-files/${f.id}/download`}
                      className="inline-flex items-center gap-1.5 rounded border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs text-slate-700 hover:bg-slate-100"
                    >
                      <Download className="h-3.5 w-3.5" /> {f.original_filename}
                    </a>
                  ))}
                </div>
              )}
            </Card>
          ))}
        </div>
      )}

      {/* Create Project Modal */}
      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Create Student Project">
        <form onSubmit={handleCreate} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Batch *</label>
            <select
              required
              value={batchId}
              onChange={(e) => {
                setBatchId(e.target.value);
                setSelectedStudents([]);
              }}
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
            <label className="block text-xs font-medium text-slate-700 mb-1">Project Title *</label>
            <input
              type="text"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Description *</label>
            <textarea
              rows={2}
              required
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Type</label>
              <select
                value={projectType}
                onChange={(e) => setProjectType(e.target.value as "INDIVIDUAL" | "GROUP")}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                <option value="INDIVIDUAL">Individual</option>
                <option value="GROUP">Group</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Deadline</label>
              <input
                type="datetime-local"
                value={deadline}
                onChange={(e) => setDeadline(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Assign Students *
            </label>
            <div className="max-h-32 overflow-y-auto rounded-lg border border-slate-200 p-2 space-y-1">
              {batchStudents.map((s) => (
                <label key={s.student_id} className="flex items-center gap-2 text-xs text-slate-700">
                  <input
                    type="checkbox"
                    checked={selectedStudents.includes(s.student_id)}
                    onChange={(e) =>
                      setSelectedStudents((prev) =>
                        e.target.checked
                          ? [...prev, s.student_id]
                          : prev.filter((id) => id !== s.student_id)
                      )
                    }
                  />
                  {s.full_name}
                </label>
              ))}
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Milestones (one per line)
            </label>
            <textarea
              rows={3}
              value={milestoneText}
              onChange={(e) => setMilestoneText(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit">Create Project</Button>
          </div>
        </form>
      </Modal>

      {/* Progress Update Modal */}
      <Modal
        open={Boolean(updateProject)}
        onClose={() => setUpdateProject(null)}
        title={`Progress Update: ${updateProject?.title || ""}`}
      >
        <form onSubmit={handlePostUpdate} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Update Notes *</label>
            <textarea
              rows={3}
              required
              value={updateContent}
              onChange={(e) => setUpdateContent(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Progress (%)
            </label>
            <input
              type="number"
              min={0}
              max={100}
              value={progressPercent}
              onChange={(e) => setProgressPercent(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setUpdateProject(null)}>
              Cancel
            </Button>
            <Button type="submit">Post Update</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
