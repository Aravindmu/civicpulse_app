import { useCallback, useEffect, useState } from "react";
import { apiClient, extractErrorMessage } from "../../api/client";
import { ScratchCardTile } from "../../components/ScratchCardTile";
import { Card, CardHeader, EmptyState, SkeletonList, StatusBadge } from "../../components/UI";
import { MFE_EVENTS, mfeBus } from "../contracts";

export default function RewardsMfe({ tab, refreshUser }) {
  const [loading, setLoading] = useState(true);
  const [banner, setBanner] = useState({ type: "", text: "" });
  const [hub, setHub] = useState({
    balance: 0,
    lifetimePoints: 0,
    scratchCards: [],
    gifts: [],
    redemptions: [],
    ledger: [],
    leaderboard: { topCitizens: [], wardRankings: [] },
  });
  const [period, setPeriod] = useState("monthly");
  const [wardFilter, setWardFilter] = useState("");
  const [wards, setWards] = useState([]);

  const loadHub = useCallback(async () => {
    try {
      const params = { period };
      if (wardFilter) params.ward = wardFilter;
      const [hubRes, wardRes] = await Promise.all([
        apiClient.get("/bff/rewards/hub/", { params }),
        apiClient.get("/municipal/wards/"),
      ]);
      setHub(hubRes.data);
      setWards(wardRes.data.data || wardRes.data || []);
    } catch (err) {
      setBanner({ type: "error", text: extractErrorMessage(err, "Failed to load Rewards Hub.") });
    } finally {
      setLoading(false);
    }
  }, [period, wardFilter]);

  useEffect(() => {
    loadHub();
  }, [loadHub]);

  const handleRevealCard = async (cardId) => {
    try {
      await apiClient.post(`/rewards/scratch-cards/${cardId}/reveal/`);
      await loadHub();
    } catch (err) {
      setBanner({ type: "error", text: extractErrorMessage(err) });
    }
  };

  const handleClaimCard = async (cardId) => {
    try {
      await apiClient.post(`/rewards/scratch-cards/${cardId}/claim/`);
      setBanner({ type: "success", text: "Reward claimed and added to your ledger!" });
      await Promise.all([loadHub(), refreshUser()]);
      mfeBus.emit(MFE_EVENTS.POINTS_UPDATED);
    } catch (err) {
      setBanner({ type: "error", text: extractErrorMessage(err) });
    }
  };

  const handleRedeemGift = async (giftId) => {
    setBanner({ type: "", text: "" });
    try {
      const idemKey = crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random()}`;
      await apiClient.post(
        "/rewards/redemptions/",
        { gift_id: giftId, quantity: 1 },
        { headers: { "Idempotency-Key": idemKey } }
      );
      setBanner({ type: "success", text: "Gift redeemed successfully!" });
      await Promise.all([loadHub(), refreshUser()]);
      mfeBus.emit(MFE_EVENTS.POINTS_UPDATED);
    } catch (err) {
      setBanner({ type: "error", text: extractErrorMessage(err) });
    }
  };

  if (loading) return <SkeletonList count={4} />;

  return (
    <div className="space-y-6" data-mfe="mfe-rewards">
      {banner.text && (
        <div
          role="status"
          className={`rounded-md border px-4 py-2.5 text-xs font-medium ${
            banner.type === "error"
              ? "border-rose-200 bg-rose-50 text-rose-800"
              : "border-emerald-200 bg-emerald-50 text-emerald-800"
          }`}
        >
          {banner.text}
        </div>
      )}

      {tab === "scratch" && (
        <div className="space-y-4">
          <div>
            <h2 className="text-base font-semibold text-slate-900">Scratch Card Vault</h2>
            <p className="text-xs text-slate-500">
              Interactive SVG scratch reveal (no Canvas). Rewards are pre-determined securely on the server.
            </p>
          </div>
          {hub.scratchCards.length ? (
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {hub.scratchCards.map((card) => (
                <ScratchCardTile key={card.id} card={card} onReveal={handleRevealCard} onClaim={handleClaimCard} />
              ))}
            </div>
          ) : (
            <EmptyState
              title="No scratch cards unlocked yet"
              description="Submit verified snaps to earn points and automatically unlock scratch cards."
            />
          )}
        </div>
      )}

      {tab === "marketplace" && (
        <div className="space-y-6">
          <Card className="flex flex-wrap items-center justify-between gap-2 p-4">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Municipal Rewards Marketplace</h2>
              <p className="text-xs text-slate-500">Transaction-safe gift inventory with real-time stock locking.</p>
            </div>
            <div className="rounded-md bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-800">
              Available Balance: {hub.balance} pts
            </div>
          </Card>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {hub.gifts.map((g) => {
              const canAfford = hub.balance >= g.points_required;
              const inStock = g.stock_quantity > 0;
              return (
                <Card key={g.id} className="flex flex-col justify-between p-4">
                  <div>
                    <div className="flex items-center justify-between">
                      <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600">{g.category}</span>
                      <span className="text-xs font-semibold text-emerald-700">{g.points_required} pts</span>
                    </div>
                    <h3 className="mt-2 text-sm font-semibold text-slate-900">{g.name}</h3>
                    <p className="mt-1 text-xs text-slate-500">{g.description}</p>
                  </div>
                  <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3">
                    <span className="text-[11px] text-slate-500">{g.stock_quantity} in stock</span>
                    <button
                      type="button"
                      disabled={!canAfford || !inStock}
                      onClick={() => handleRedeemGift(g.id)}
                      className="rounded-md bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500"
                    >
                      {!inStock ? "Out of stock" : !canAfford ? "Need more pts" : "Redeem"}
                    </button>
                  </div>
                </Card>
              );
            })}
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader title="Redemption History" />
              <div className="divide-y divide-slate-100">
                {hub.redemptions.map((r) => (
                  <div key={r.id} className="flex items-center justify-between px-4 py-2.5 text-xs">
                    <div>
                      <p className="font-semibold text-slate-900">{r.giftName} × {r.quantity}</p>
                      <p className="text-[11px] text-slate-500">{r.reference_code} · {r.points_spent} pts</p>
                    </div>
                    <StatusBadge status={r.status} />
                  </div>
                ))}
                {!hub.redemptions.length && <p className="p-4 text-xs text-slate-500">No redemptions yet.</p>}
              </div>
            </Card>

            <Card>
              <CardHeader title="Points Ledger" />
              <div className="divide-y divide-slate-100">
                {hub.ledger.map((e) => (
                  <div key={e.id} className="flex items-center justify-between px-4 py-2.5 text-xs">
                    <div>
                      <p className="font-medium text-slate-800">{e.description}</p>
                      <p className="text-[11px] text-slate-400">{new Date(e.created_at).toLocaleString()}</p>
                    </div>
                    <span className={`font-semibold ${e.points_delta >= 0 ? "text-emerald-700" : "text-rose-700"}`}>
                      {e.points_delta >= 0 ? `+${e.points_delta}` : e.points_delta} pts
                    </span>
                  </div>
                ))}
                {!hub.ledger.length && <p className="p-4 text-xs text-slate-500">No transactions yet.</p>}
              </div>
            </Card>
          </div>
        </div>
      )}

      {tab === "leaderboard" && (
        <div className="space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-base font-semibold text-slate-900">Community Leaderboard</h2>
            <div className="flex gap-2">
              <select
                aria-label="Filter by ward"
                value={wardFilter}
                onChange={(e) => setWardFilter(e.target.value)}
                className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
              >
                <option value="">All Wards</option>
                {wards.map((w) => (
                  <option key={w.id} value={w.id}>{w.name}</option>
                ))}
              </select>
              <select
                aria-label="Period"
                value={period}
                onChange={(e) => setPeriod(e.target.value)}
                className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
              >
                <option value="monthly">Monthly</option>
                <option value="yearly">Yearly</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader title="Top Contributing Citizens" subtitle="Private details never exposed" />
              <div className="divide-y divide-slate-100">
                {hub.leaderboard.topCitizens.map((c) => (
                  <div key={c.citizenId} className="flex items-center justify-between px-4 py-2.5 text-xs">
                    <div className="flex items-center gap-3">
                      <span className="w-5 font-semibold text-slate-400">#{c.rank}</span>
                      <div>
                        <p className="font-semibold text-slate-900">{c.displayName}</p>
                        <p className="text-[11px] text-slate-500">{c.wardName} · {c.level}</p>
                      </div>
                    </div>
                    <div className="text-right">
                      <p className="font-semibold text-emerald-700">{c.periodPoints} pts</p>
                      <p className="text-[11px] text-slate-500">{c.verifiedSnaps} snaps</p>
                    </div>
                  </div>
                ))}
              </div>
            </Card>

            <Card>
              <CardHeader title="Most Active Wards" />
              <div className="divide-y divide-slate-100">
                {hub.leaderboard.wardRankings.map((w) => (
                  <div key={w.wardId} className="flex items-center justify-between px-4 py-2.5 text-xs">
                    <div className="flex items-center gap-3">
                      <span className="w-5 font-semibold text-slate-400">#{w.rank}</span>
                      <div>
                        <p className="font-semibold text-slate-900">{w.wardName}</p>
                        <p className="text-[11px] text-slate-500">{w.wardCode}</p>
                      </div>
                    </div>
                    <div className="text-right">
                      <p className="font-semibold text-emerald-700">{w.pointsEarned} pts</p>
                      <p className="text-[11px] text-slate-500">{w.verifiedSnaps} snaps</p>
                    </div>
                  </div>
                ))}
              </div>
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}
