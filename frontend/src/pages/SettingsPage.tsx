import React, { useEffect, useState } from "react";
import { api } from "../services/api";
import { useToast } from "../hooks/useToast";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { DataTable } from "../components/ui/DataTable";

interface AuditEntry {
  id: number;
  actor_name: string;
  action: string;
  entity_type: string;
  ip_address: string | null;
  created_at: string;
}

export const SettingsPage: React.FC = () => {
  const { showToast } = useToast();
  const [smtpHost, setSmtpHost] = useState("");
  const [smtpPort, setSmtpPort] = useState("587");
  const [smtpUser, setSmtpUser] = useState("");
  const [smtpPassword, setSmtpPassword] = useState("");
  const [smtpFromEmail, setSmtpFromEmail] = useState("");
  const [smtpFromName, setSmtpFromName] = useState("Teknara Training Hub");
  const [logs, setLogs] = useState<AuditEntry[]>([]);

  useEffect(() => {
    api
      .get<{ settings: Record<string, string> }>("/api/admin/settings")
      .then((res) => {
        setSmtpHost(res.settings.smtp_host || "");
        setSmtpPort(res.settings.smtp_port || "587");
        setSmtpUser(res.settings.smtp_username || "");
        setSmtpFromEmail(res.settings.smtp_from_email || "");
        setSmtpFromName(res.settings.smtp_from_name || "Teknara Training Hub");
      });
    api.get<{ logs: AuditEntry[] }>("/api/admin/audit-logs").then((res) => setLogs(res.logs));
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.put("/api/admin/settings", {
        smtp_host: smtpHost,
        smtp_port: smtpPort,
        smtp_username: smtpUser,
        smtp_password: smtpPassword || undefined,
        smtp_from_email: smtpFromEmail,
        smtp_from_name: smtpFromName,
      });
      showToast("SMTP settings saved.");
      setSmtpPassword("");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to save settings.", "error");
    }
  };

  const handleTestSmtp = async () => {
    try {
      const res = await api.post<{ message: string }>("/api/admin/settings/test-smtp", {});
      showToast(res.message);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "SMTP test failed.", "error");
    }
  };

  return (
    <div className="space-y-8">
      <div className="border-b border-slate-200 pb-5">
        <h1 className="text-xl font-semibold tracking-tight text-slate-900">
          Application Settings & Audit Logs
        </h1>
        <p className="mt-1 text-sm text-slate-500">
          Configure outbound SMTP email delivery and review security audit events.
        </p>
      </div>

      <Card className="p-6 max-w-2xl">
        <h2 className="text-base font-semibold text-slate-900 mb-4">SMTP Email Configuration</h2>
        <form onSubmit={handleSave} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div className="sm:col-span-2">
              <label className="block text-xs font-medium text-slate-700 mb-1">SMTP Host</label>
              <input
                type="text"
                value={smtpHost}
                onChange={(e) => setSmtpHost(e.target.value)}
                placeholder="smtp.gmail.com"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Port</label>
              <input
                type="number"
                value={smtpPort}
                onChange={(e) => setSmtpPort(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">SMTP Username</label>
              <input
                type="text"
                value={smtpUser}
                onChange={(e) => setSmtpUser(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                SMTP Password (leave blank to keep)
              </label>
              <input
                type="password"
                value={smtpPassword}
                onChange={(e) => setSmtpPassword(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">From Email</label>
              <input
                type="email"
                value={smtpFromEmail}
                onChange={(e) => setSmtpFromEmail(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">From Name</label>
              <input
                type="text"
                value={smtpFromName}
                onChange={(e) => setSmtpFromName(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>
          <div className="flex items-center gap-2 pt-2">
            <Button type="submit">Save Settings</Button>
            <Button type="button" variant="secondary" onClick={handleTestSmtp}>
              Send Test Email
            </Button>
          </div>
        </form>
      </Card>

      <div className="space-y-3">
        <h2 className="text-base font-semibold text-slate-900">Recent Security Audit Logs</h2>
        <DataTable
          data={logs}
          rowKey={(l) => l.id}
          columns={[
            {
              key: "time",
              header: "Time",
              render: (l) => (
                <span className="text-xs text-slate-500">
                  {new Date(l.created_at).toLocaleString()}
                </span>
              ),
            },
            { key: "actor", header: "Actor", render: (l) => l.actor_name },
            { key: "action", header: "Action", render: (l) => l.action },
            { key: "entity", header: "Entity", render: (l) => l.entity_type },
            { key: "ip", header: "IP", render: (l) => l.ip_address || "—" },
          ]}
        />
      </div>
    </div>
  );
};
