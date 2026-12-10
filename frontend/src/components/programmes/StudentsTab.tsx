import React, { useEffect, useState } from "react";
import { Check, Copy, Link2, Share2, UserPlus, Users, X } from "lucide-react";
import { api } from "../../services/api";
import { useToast } from "../../hooks/useToast";
import type {
  Batch,
  EnrolmentLinkItem,
  EnrolmentRequestItem,
  StudentRecord,
  UserRole,
} from "../../types";
import { Button } from "../ui/Button";
import { Badge } from "../ui/Badge";
import { Card } from "../ui/Card";
import { DataTable } from "../ui/DataTable";
import { EmptyState } from "../ui/EmptyState";
import { Modal } from "../ui/Modal";

export const StudentsTab: React.FC<{
  programmeId: number;
  batches: Batch[];
  role: UserRole;
  onRefreshParent: () => void;
}> = ({ programmeId, batches, role, onRefreshParent }) => {
  const { showToast } = useToast();
  const canManage = role === "HR_ADMIN" || role === "TRAINER";

  const [students, setStudents] = useState<StudentRecord[]>([]);
  const [links, setLinks] = useState<EnrolmentLinkItem[]>([]);
  const [requests, setRequests] = useState<EnrolmentRequestItem[]>([]);
  const [batchFilter, setBatchFilter] = useState("");

  // Manual Add Modal
  const [manualOpen, setManualOpen] = useState(false);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [manualBatchId, setManualBatchId] = useState("");

  // Enrolment Link Modal
  const [linkOpen, setLinkOpen] = useState(false);
  const [linkBatchId, setLinkBatchId] = useState("");
  const [linkHours, setLinkHours] = useState("72");
  const [generatedUrl, setGeneratedUrl] = useState("");

  const loadAll = async () => {
    const stuRes = await api.get<{ students: StudentRecord[] }>(
      `/api/programmes/${programmeId}/students${batchFilter ? `?batch_id=${batchFilter}` : ""}`
    );
    setStudents(stuRes.students);
    if (canManage) {
      const [lnkRes, reqRes] = await Promise.all([
        api.get<{ links: EnrolmentLinkItem[] }>(`/api/programmes/${programmeId}/enrolment-links`),
        api.get<{ requests: EnrolmentRequestItem[] }>(
          `/api/programmes/${programmeId}/enrolment-requests`
        ),
      ]);
      setLinks(lnkRes.links);
      setRequests(reqRes.requests);
    }
  };

  useEffect(() => {
    loadAll();
  }, [programmeId, batchFilter]);

  const handleManualAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post(`/api/programmes/${programmeId}/students/manual`, {
        full_name: fullName,
        email,
        phone,
        batch_id: Number(manualBatchId),
      });
      showToast("Student enrolled successfully.");
      setManualOpen(false);
      setFullName("");
      setEmail("");
      setPhone("");
      loadAll();
      onRefreshParent();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to enrol student.", "error");
    }
  };

  const handleGenerateLink = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await api.post<{ share_url: string }>(
        `/api/programmes/${programmeId}/enrolment-links`,
        {
          batch_id: Number(linkBatchId),
          expires_in_hours: Number(linkHours) || 72,
        }
      );
      setGeneratedUrl(res.share_url);
      showToast("Enrolment link generated.");
      loadAll();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to generate link.", "error");
    }
  };

  const handleRevokeLink = async (linkId: number) => {
    await api.post(`/api/programmes/${programmeId}/enrolment-links/${linkId}/revoke`);
    showToast("Enrolment link revoked.");
    loadAll();
  };

  const handleApprove = async (reqId: number) => {
    try {
      const res = await api.post<{ message: string; temporary_password?: string }>(
        `/api/programmes/${programmeId}/enrolment-requests/${reqId}/approve`
      );
      showToast(
        res.temporary_password
          ? `Approved! Temp password: ${res.temporary_password}`
          : res.message
      );
      loadAll();
      onRefreshParent();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Approval failed.", "error");
    }
  };

  const handleReject = async (reqId: number) => {
    await api.post(`/api/programmes/${programmeId}/enrolment-requests/${reqId}/reject`, {});
    showToast("Enrolment request rejected.");
    loadAll();
  };

  const pendingRequests = requests.filter((r) => r.status === "PENDING");

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <h3 className="text-base font-semibold text-slate-900">Enrolled Students</h3>
          <select
            value={batchFilter}
            onChange={(e) => setBatchFilter(e.target.value)}
            className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs text-slate-700"
          >
            <option value="">All Batches</option>
            {batches.map((b) => (
              <option key={b.id} value={b.id}>
                {b.name}
              </option>
            ))}
          </select>
        </div>

        {canManage && (
          <div className="flex items-center gap-2">
            <Button variant="secondary" size="sm" onClick={() => setManualOpen(true)}>
              <UserPlus className="h-4 w-4" /> Add Student
            </Button>
            <Button
              size="sm"
              onClick={() => {
                setGeneratedUrl("");
                setLinkOpen(true);
              }}
            >
              <Link2 className="h-4 w-4" /> Generate Enrolment Link
            </Button>
          </div>
        )}
      </div>

      {canManage && pendingRequests.length > 0 && (
        <Card className="p-4 border-amber-200 bg-amber-50/40">
          <h4 className="text-sm font-semibold text-slate-900 mb-3">
            Pending Enrolment Requests ({pendingRequests.length})
          </h4>
          <div className="space-y-2">
            {pendingRequests.map((req) => (
              <div
                key={req.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 bg-white p-3"
              >
                <div>
                  <div className="text-sm font-medium text-slate-900">
                    {req.full_name}{" "}
                    <span className="text-xs font-normal text-slate-500">({req.email})</span>
                  </div>
                  <div className="text-xs text-slate-500">
                    Batch: {req.batch_name} &middot; {req.qualification || "No qualification noted"}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <Button size="sm" onClick={() => handleApprove(req.id)}>
                    <Check className="h-3.5 w-3.5" /> Approve
                  </Button>
                  <Button size="sm" variant="secondary" onClick={() => handleReject(req.id)}>
                    <X className="h-3.5 w-3.5" /> Reject
                  </Button>
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

      {students.length === 0 ? (
        <EmptyState
          icon={Users}
          title="No students enrolled"
          description="Add a student manually or generate a shareable enrolment link for a batch."
        />
      ) : (
        <DataTable
          data={students}
          rowKey={(s) => s.enrolment_id}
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
            {
              key: "batch",
              header: "Batch",
              render: (s) => `${s.batch_name} (${s.batch_code})`,
            },
            {
              key: "source",
              header: "Source",
              render: (s) => <Badge variant="neutral">{s.enrolment_source}</Badge>,
            },
            {
              key: "status",
              header: "Status",
              render: (s) => (
                <Badge variant={s.status === "ACTIVE" ? "success" : "neutral"}>{s.status}</Badge>
              ),
            },
          ]}
        />
      )}

      {canManage && links.length > 0 && (
        <Card className="p-4">
          <h4 className="text-sm font-semibold text-slate-900 mb-3">Active & Past Enrolment Links</h4>
          <div className="divide-y divide-slate-100">
            {links.map((lnk) => (
              <div key={lnk.id} className="py-2.5 flex items-center justify-between gap-4 text-xs">
                <div>
                  <span className="font-medium text-slate-900">{lnk.batch_name}</span> &middot; Uses:{" "}
                  {lnk.use_count}
                  {lnk.max_uses ? `/${lnk.max_uses}` : ""} &middot; Expires:{" "}
                  {new Date(lnk.expires_at).toLocaleString()}
                </div>
                {lnk.is_revoked ? (
                  <Badge variant="danger">Revoked</Badge>
                ) : (
                  <Button variant="ghost" size="sm" onClick={() => handleRevokeLink(lnk.id)}>
                    Revoke
                  </Button>
                )}
              </div>
            ))}
          </div>
        </Card>
      )}

      {/* Manual Addition Modal */}
      <Modal open={manualOpen} onClose={() => setManualOpen(false)} title="Add Student Manually">
        <form onSubmit={handleManualAdd} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Full Name *</label>
            <input
              type="text"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Email *</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Phone</label>
            <input
              type="tel"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Batch *</label>
            <select
              required
              value={manualBatchId}
              onChange={(e) => setManualBatchId(e.target.value)}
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
            <Button type="button" variant="secondary" onClick={() => setManualOpen(false)}>
              Cancel
            </Button>
            <Button type="submit">Enrol Student</Button>
          </div>
        </form>
      </Modal>

      {/* Generate Enrolment Link Modal */}
      <Modal
        open={linkOpen}
        onClose={() => setLinkOpen(false)}
        title="Generate Enrolment Link"
        subtitle="Students registering via this link are locked to the selected programme and batch."
      >
        <form onSubmit={handleGenerateLink} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Batch *</label>
            <select
              required
              value={linkBatchId}
              onChange={(e) => setLinkBatchId(e.target.value)}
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
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Expires In (Hours)
            </label>
            <input
              type="number"
              min={1}
              max={720}
              value={linkHours}
              onChange={(e) => setLinkHours(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <Button type="submit" className="w-full justify-center">
            Generate Enrolment Link
          </Button>
        </form>

        {generatedUrl && (
          <div className="mt-4 rounded-xl border border-emerald-200 bg-emerald-50 p-3 space-y-2">
            <div className="text-xs font-semibold text-emerald-900">Shareable Enrolment URL</div>
            <div className="break-all rounded bg-white px-2.5 py-1.5 text-xs text-slate-700 border border-emerald-200">
              {generatedUrl}
            </div>
            <div className="flex gap-2">
              <Button
                size="sm"
                variant="secondary"
                onClick={() => {
                  navigator.clipboard.writeText(generatedUrl);
                  showToast("Link copied to clipboard.");
                }}
              >
                <Copy className="h-3.5 w-3.5" /> Copy Link
              </Button>
              <a
                href={`https://wa.me/?text=${encodeURIComponent(
                  `Register for Teknara Training Hub here: ${generatedUrl}`
                )}`}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-2.5 py-1.5 text-xs font-medium text-white hover:bg-emerald-700"
              >
                <Share2 className="h-3.5 w-3.5" /> Share on WhatsApp
              </a>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
};
