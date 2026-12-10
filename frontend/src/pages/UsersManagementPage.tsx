import React, { useEffect, useState } from "react";
import { UserPlus } from "lucide-react";
import { api } from "../services/api";
import { useToast } from "../hooks/useToast";
import type { User, UserRole } from "../types";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { DataTable } from "../components/ui/DataTable";
import { Modal } from "../components/ui/Modal";

export const UsersManagementPage: React.FC = () => {
  const { showToast } = useToast();
  const [users, setUsers] = useState<User[]>([]);
  const [open, setOpen] = useState(false);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<UserRole>("TRAINER");

  const loadUsers = async () => {
    const res = await api.get<{ users: User[] }>("/api/admin/users");
    setUsers(res.users);
  };

  useEffect(() => {
    loadUsers();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/api/admin/users", {
        full_name: fullName,
        email,
        password,
        role,
      });
      showToast("Staff account created.");
      setOpen(false);
      setFullName("");
      setEmail("");
      setPassword("");
      loadUsers();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to create user.", "error");
    }
  };

  const toggleActive = async (u: User) => {
    await api.patch(`/api/admin/users/${u.id}`, { is_active: !u.is_active });
    showToast(`User ${u.is_active ? "deactivated" : "activated"}.`);
    loadUsers();
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between border-b border-slate-200 pb-5">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-900">
            Users & Trainer Accounts
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Create trainer or HR/Admin accounts and manage active access.
          </p>
        </div>
        <Button size="sm" onClick={() => setOpen(true)}>
          <UserPlus className="h-4 w-4" /> Create Staff Account
        </Button>
      </div>

      <DataTable
        data={users}
        rowKey={(u) => u.id}
        columns={[
          {
            key: "name",
            header: "User",
            render: (u) => (
              <div>
                <div className="font-medium text-slate-900">{u.full_name}</div>
                <div className="text-xs text-slate-500">{u.email}</div>
              </div>
            ),
          },
          {
            key: "role",
            header: "Role",
            render: (u) => (
              <Badge variant={u.role === "HR_ADMIN" ? "info" : u.role === "TRAINER" ? "success" : "neutral"}>
                {u.role.replace("_", " ")}
              </Badge>
            ),
          },
          {
            key: "status",
            header: "Status",
            render: (u) => (
              <Badge variant={u.is_active ? "success" : "danger"}>
                {u.is_active ? "Active" : "Disabled"}
              </Badge>
            ),
          },
          {
            key: "actions",
            header: "",
            align: "right",
            render: (u) => (
              <Button size="sm" variant="secondary" onClick={() => toggleActive(u)}>
                {u.is_active ? "Disable" : "Enable"}
              </Button>
            ),
          },
        ]}
      />

      <Modal open={open} onClose={() => setOpen(false)} title="Create Trainer / HR Account">
        <form onSubmit={handleCreate} className="space-y-4">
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
            <label className="block text-xs font-medium text-slate-700 mb-1">Role *</label>
            <select
              value={role}
              onChange={(e) => setRole(e.target.value as UserRole)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              <option value="TRAINER">Trainer</option>
              <option value="HR_ADMIN">HR / Admin</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Initial Password (min 8 chars) *
            </label>
            <input
              type="password"
              required
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setOpen(false)}>
              Cancel
            </Button>
            <Button type="submit">Create Account</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
