import React from "react";

export const HorizontalBarChart: React.FC<{
  title: string;
  items: { label: string; value: number; max?: number; suffix?: string; color?: string }[];
}> = ({ title, items }) => {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
      <div className="mt-4 space-y-3">
        {items.length === 0 ? (
          <p className="text-xs text-slate-400">No data available yet.</p>
        ) : (
          items.map((item) => {
            const maxVal = item.max || Math.max(...items.map((i) => i.value), 100);
            const pct = Math.min(100, Math.max(0, (item.value / maxVal) * 100));
            return (
              <div key={item.label}>
                <div className="flex items-center justify-between text-xs mb-1">
                  <span className="font-medium text-slate-700 truncate pr-2">{item.label}</span>
                  <span className="font-semibold text-slate-900 tabular-nums">
                    {item.value}
                    {item.suffix || ""}
                  </span>
                </div>
                <div className="h-2 w-full rounded-full bg-slate-100 overflow-hidden">
                  <div
                    className="h-full rounded-full transition-all duration-300"
                    style={{
                      width: `${pct}%`,
                      backgroundColor: item.color || "#0f172a",
                    }}
                  />
                </div>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
};
