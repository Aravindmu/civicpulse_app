/**
 * Accessible SVG Bar Chart (zero HTML5 <canvas>).
 */
export function SvgBarChart({ items = [], labelKey = "name", valueKey = "value", secondaryKey = null }) {
  if (!items.length) {
    return <p className="py-6 text-center text-xs text-slate-500">No analytics data available yet.</p>;
  }

  const maxVal = Math.max(
    1,
    ...items.map((d) => Math.max(Number(d[valueKey] || 0), secondaryKey ? Number(d[secondaryKey] || 0) : 0))
  );

  return (
    <div className="space-y-3" role="img" aria-label="Ward engagement bar chart">
      {items.map((item, idx) => {
        const val = Number(item[valueKey] || 0);
        const pct = Math.round((val / maxVal) * 100);
        const secVal = secondaryKey ? Number(item[secondaryKey] || 0) : 0;
        const secPct = secondaryKey ? Math.round((secVal / maxVal) * 100) : 0;
        return (
          <div key={idx} className="space-y-1">
            <div className="flex items-center justify-between text-xs">
              <span className="font-medium text-slate-700">{item[labelKey]}</span>
              <span className="text-slate-500">
                {val}
                {secondaryKey ? ` / ${secVal}` : ""}
              </span>
            </div>
            <svg viewBox="0 0 100 6" className="h-2.5 w-full overflow-hidden rounded bg-slate-100" preserveAspectRatio="none">
              <rect x="0" y="0" width={pct} height={secondaryKey ? "3" : "6"} fill="#0f766e" rx="1" />
              {secondaryKey && <rect x="0" y="3.2" width={secPct} height="2.8" fill="#0284c7" rx="1" />}
            </svg>
          </div>
        );
      })}
    </div>
  );
}
