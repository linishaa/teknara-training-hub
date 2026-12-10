import React from "react";

type Variant = "neutral" | "success" | "warning" | "danger" | "info";

const STYLES: Record<Variant, string> = {
  neutral: "bg-slate-100 text-slate-700 border-slate-200",
  success: "bg-emerald-50 text-emerald-700 border-emerald-200",
  warning: "bg-amber-50 text-amber-700 border-amber-200",
  danger: "bg-rose-50 text-rose-700 border-rose-200",
  info: "bg-indigo-50 text-indigo-700 border-indigo-200",
};

export const Badge: React.FC<{ variant?: Variant; children: React.ReactNode }> = ({
  variant = "neutral",
  children,
}) => (
  <span
    className={`inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-medium ${STYLES[variant]}`}
  >
    {children}
  </span>
);
