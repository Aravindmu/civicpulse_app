import { StatusBadge } from "./UI";

/**
 * Interactive SVG + DOM Ward Priority & 50m Geo-Cluster Map (Zero HTML5 <canvas>).
 */
export function WardGeoMap({ pins = [], onSelectPin }) {
  // Deterministic viewport placement from lat/lng so pins never jump across renders
  const getCoords = (pin, idx) => {
    const lat = Number(pin.latitude || 8.55);
    const lng = Number(pin.longitude || 76.88);
    const x = 14 + Math.abs(Math.round(((lng * 10000) % 72) + idx * 7)) % 72;
    const y = 16 + Math.abs(Math.round(((lat * 10000) % 64) + idx * 9)) % 64;
    return { x, y };
  };

  return (
    <div className="relative h-80 w-full select-none overflow-hidden rounded-lg border border-slate-200 bg-slate-100 sm:h-96">
      <svg className="pointer-events-none absolute inset-0 h-full w-full" viewBox="0 0 800 500" preserveAspectRatio="none">
        <defs>
          <pattern id="wardGrid" width="32" height="32" patternUnits="userSpaceOnUse">
            <path d="M 32 0 L 0 0 0 32" fill="none" stroke="#cbd5e1" strokeWidth="0.6" />
          </pattern>
        </defs>
        <rect width="800" height="500" fill="url(#wardGrid)" />
        <path d="M 0 140 Q 350 160 800 110" stroke="#cbd5e1" strokeWidth="26" fill="none" />
        <path d="M 0 140 Q 350 160 800 110" stroke="#ffffff" strokeWidth="20" fill="none" />
        <path d="M 240 0 L 290 500" stroke="#cbd5e1" strokeWidth="22" fill="none" />
        <path d="M 240 0 L 290 500" stroke="#ffffff" strokeWidth="16" fill="none" />
        <path d="M 560 0 Q 520 260 610 500" stroke="#cbd5e1" strokeWidth="20" fill="none" />
        <path d="M 560 0 Q 520 260 610 500" stroke="#ffffff" strokeWidth="14" fill="none" />
        <text x="32" y="38" fill="#64748b" fontSize="13" fontWeight="700">MUNICIPAL WARD PRIORITY GRID (50M GEO-CLUSTERS)</text>
      </svg>

      {pins.map((pin, idx) => {
        const { x, y } = getCoords(pin, idx);
        const isResolved = pin.status === "RESOLVED";
        const isCritical = pin.severity === "CRITICAL";
        const pinBg = isResolved
          ? "bg-emerald-600 border-emerald-200"
          : isCritical
            ? "bg-rose-600 border-rose-200"
            : "bg-amber-500 border-amber-200";
        const ringCls = isResolved
          ? "border-emerald-500/40 bg-emerald-400/15"
          : isCritical
            ? "border-rose-500/50 bg-rose-500/15"
            : "border-amber-500/40 bg-amber-400/15";

        return (
          <button
            key={pin.id}
            type="button"
            onClick={() => onSelectPin?.(pin)}
            style={{ left: `${x}%`, top: `${y}%` }}
            className="group absolute z-10 -translate-x-1/2 -translate-y-1/2 focus:outline-none"
            aria-label={`${pin.pin_code} ${pin.categoryName} at ${pin.landmark}`}
          >
            <div className={`flex h-14 w-14 items-center justify-center rounded-full border border-dashed ${ringCls} transition-transform group-hover:scale-110`}>
              <span className={`flex items-center gap-1 rounded-full border-2 px-2 py-0.5 text-[11px] font-bold text-white shadow ${pinBg}`}>
                <span>{pin.pin_code}</span>
                <span className="rounded-full bg-black/25 px-1 text-[10px]">{pin.report_count}x</span>
              </span>
            </div>
            <div className="pointer-events-none absolute bottom-full left-1/2 z-20 mb-1 hidden w-52 -translate-x-1/2 rounded-lg bg-slate-900 p-2.5 text-left text-[11px] text-white shadow-xl group-hover:block group-focus:block">
              <div className="flex items-center justify-between gap-1">
                <span className="font-semibold text-amber-300">{pin.categoryName}</span>
                <span>Score {pin.priority_score}</span>
              </div>
              <p className="mt-0.5 text-slate-200">{pin.landmark}</p>
              <div className="mt-1.5">
                <StatusBadge status={pin.status} />
              </div>
            </div>
          </button>
        );
      })}

      <div className="absolute bottom-2.5 left-2.5 right-2.5 flex flex-wrap items-center justify-between gap-2 rounded-md border border-slate-200 bg-white/95 px-3 py-1.5 text-[11px] text-slate-700">
        <span className="font-medium">Dashed rings = 50m duplicate geo-cluster radius</span>
        <span className="text-slate-500">{pins.length} master pins displayed</span>
      </div>
    </div>
  );
}
