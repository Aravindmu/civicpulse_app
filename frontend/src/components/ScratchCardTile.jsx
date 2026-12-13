import { useId, useRef, useState } from "react";
import { Gift, Sparkles, CheckCircle2 } from "lucide-react";
import { StatusBadge } from "./UI";

/**
 * Interactive Scratch Card using pure SVG mask + pointer events (ZERO HTML5 <canvas>).
 * Reward outcome is strictly determined and stored by the backend prior to scratching.
 */
export function ScratchCardTile({ card, onReveal, onClaim }) {
  const maskId = useId();
  const svgRef = useRef(null);
  const [scratchPoints, setScratchPoints] = useState([]);
  const [isScratching, setIsScratching] = useState(false);
  const [busy, setBusy] = useState(false);
  const [showConfetti, setShowConfetti] = useState(false);
  const cellsHitRef = useRef(new Set());
  const revealedRef = useRef(card.status !== "UNSCRATCHED");

  const isUnscratched = card.status === "UNSCRATCHED";
  const isRevealed = card.status === "REVEALED";
  const isClaimed = card.status === "CLAIMED";

  const triggerReveal = async () => {
    if (revealedRef.current || busy) return;
    revealedRef.current = true;
    setBusy(true);
    try {
      await onReveal(card.id);
      setShowConfetti(true);
      setTimeout(() => setShowConfetti(false), 1600);
    } finally {
      setBusy(false);
    }
  };

  const handlePointer = (e) => {
    if (!isUnscratched || revealedRef.current || !svgRef.current) return;
    const rect = svgRef.current.getBoundingClientRect();
    const x = ((e.clientX - rect.left) / rect.width) * 320;
    const y = ((e.clientY - rect.top) / rect.height) * 160;
    setScratchPoints((prev) => [...prev.slice(-120), { x, y }]);

    const col = Math.min(7, Math.max(0, Math.floor(x / 40)));
    const row = Math.min(3, Math.max(0, Math.floor(y / 40)));
    cellsHitRef.current.add(`${col}-${row}`);
    if (cellsHitRef.current.size >= 14) {
      triggerReveal();
    }
  };

  const handleClaim = async () => {
    setBusy(true);
    try {
      await onClaim(card.id);
      setShowConfetti(true);
      setTimeout(() => setShowConfetti(false), 1600);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="relative overflow-hidden rounded-lg border border-slate-200 bg-white p-4">
      {showConfetti && (
        <div className="pointer-events-none absolute inset-0 z-20 overflow-hidden" aria-hidden="true">
          {Array.from({ length: 14 }).map((_, i) => (
            <span
              key={i}
              className="confetti-piece absolute top-0 h-2.5 w-1.5 rounded-sm"
              style={{
                left: `${(i * 7 + 5) % 95}%`,
                backgroundColor: ["#059669", "#f59e0b", "#0284c7", "#e11d48"][i % 4],
                animationDelay: `${(i % 5) * 80}ms`,
              }}
            />
          ))}
        </div>
      )}

      <div className="mb-3 flex items-center justify-between gap-2">
        <span className="font-mono text-xs font-medium text-slate-500">{card.card_code}</span>
        <StatusBadge status={card.status} />
      </div>

      <div className="relative h-40 w-full select-none overflow-hidden rounded-md border border-slate-200 bg-emerald-50">
        {/* Underlying Reward Layer (always populated only after backend reveal) */}
        <div className="flex h-full flex-col items-center justify-center p-4 text-center">
          <Gift className="h-7 w-7 text-emerald-700" aria-hidden="true" />
          <p className="mt-2 text-sm font-semibold text-slate-900">{card.reward_label}</p>
          {card.voucher_code && (
            <p className="mt-1 rounded bg-white px-2 py-0.5 font-mono text-xs text-emerald-800 border border-emerald-200">
              {card.voucher_code}
            </p>
          )}
        </div>

        {/* SVG Foil Scratch Mask Layer (No <canvas>) */}
        {isUnscratched && (
          <svg
            ref={svgRef}
            viewBox="0 0 320 160"
            className="absolute inset-0 h-full w-full touch-none cursor-crosshair"
            role="img"
            aria-label={`Scratch card ${card.card_code}. Drag to scratch or use Quick Reveal button below.`}
            onPointerDown={(e) => {
              setIsScratching(true);
              handlePointer(e);
            }}
            onPointerMove={(e) => {
              if (isScratching) handlePointer(e);
            }}
            onPointerUp={() => setIsScratching(false)}
            onPointerLeave={() => setIsScratching(false)}
          >
            <defs>
              <mask id={maskId}>
                <rect x="0" y="0" width="320" height="160" fill="white" />
                {scratchPoints.map((pt, idx) => (
                  <circle key={idx} cx={pt.x} cy={pt.y} r="22" fill="black" />
                ))}
              </mask>
            </defs>
            <g mask={`url(#${maskId})`}>
              <rect x="0" y="0" width="320" height="160" fill="#0f766e" />
              <rect x="8" y="8" width="304" height="144" rx="6" fill="none" stroke="#5eead4" strokeDasharray="6 4" strokeWidth="1.5" />
              <text x="160" y="76" textAnchor="middle" fill="#ffffff" fontSize="14" fontWeight="600">
                SCRATCH HERE
              </text>
              <text x="160" y="98" textAnchor="middle" fill="#ccfbf1" fontSize="11">
                Drag finger or cursor to reveal
              </text>
            </g>
          </svg>
        )}
      </div>

      <div className="mt-3 flex items-center justify-between gap-2 text-xs text-slate-500">
        <span>Expires {new Date(card.expires_at).toLocaleDateString()}</span>
        {isUnscratched && (
          <button
            type="button"
            disabled={busy}
            onClick={triggerReveal}
            className="inline-flex items-center gap-1 rounded-md bg-emerald-700 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-800 disabled:opacity-50"
          >
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            {busy ? "Revealing..." : "Quick Reveal"}
          </button>
        )}
        {isRevealed && (
          <button
            type="button"
            disabled={busy}
            onClick={handleClaim}
            className="inline-flex items-center gap-1 rounded-md bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
          >
            {busy ? "Claiming..." : "Claim Reward"}
          </button>
        )}
        {isClaimed && (
          <span className="inline-flex items-center gap-1 font-medium text-emerald-700">
            <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
            Claimed
          </span>
        )}
      </div>
    </div>
  );
}
