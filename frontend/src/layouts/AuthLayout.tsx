import React from "react";

export const AuthLayout: React.FC<{
  title: string;
  subtitle?: string;
  children: React.ReactNode;
}> = ({ title, subtitle, children }) => (
  <div className="min-h-screen bg-slate-50 flex flex-col justify-center py-12 px-4 sm:px-6 lg:px-8">
    <div className="sm:mx-auto sm:w-full sm:max-w-md text-center">
      <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-xl bg-slate-900 text-white font-bold text-lg shadow-sm">
        T
      </div>
      <h1 className="mt-4 text-2xl font-semibold tracking-tight text-slate-900">{title}</h1>
      {subtitle && <p className="mt-1.5 text-sm text-slate-500">{subtitle}</p>}
    </div>
    <div className="mt-7 sm:mx-auto sm:w-full sm:max-w-md">
      <div className="rounded-2xl border border-slate-200 bg-white px-6 py-7 shadow-sm">
        {children}
      </div>
      <p className="mt-6 text-center text-xs text-slate-400">
        TEKNARA IT SOLUTIONS &middot; Teknara Training Hub
      </p>
    </div>
  </div>
);
