import React from "react";
import type { LucideIcon } from "lucide-react";

export const StatCard: React.FC<{
  label: string;
  value: string | number;
  sublabel?: string;
  icon?: LucideIcon;
}> = ({ label, value, sublabel, icon: Icon }) => (
  <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
    <div className="flex items-center justify-between">
      <span className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</span>
      {Icon && <Icon className="h-4 w-4 text-slate-400" />}
    </div>
    <div className="mt-2 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">
      {value}
    </div>
    {sublabel && <p className="mt-1 text-xs text-slate-500">{sublabel}</p>}
  </div>
);
