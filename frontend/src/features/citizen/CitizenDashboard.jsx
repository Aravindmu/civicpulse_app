import { useCallback, useEffect, useState } from "react";
import {
  Award,
  Bell,
  Camera,
  Check,
  ClipboardList,
  Flame,
  Gift,
  LayoutDashboard,
  MapPin,
  Sparkles,
  Trophy,
  UserCheck,
} from "lucide-react";
import { apiClient, extractErrorMessage } from "../../api/client";
import { ScratchCardTile } from "../../components/ScratchCardTile";
import { Card, CardHeader, EmptyState, SkeletonList, StatTile, StatusBadge } from "../../components/UI";
import { useAuth } from "../../context/AuthContext";
import { useNotifications } from "../../hooks/useNotifications";
import { PortalLayout } from "../../layouts/PortalLayout";

export function CitizenDashboard() {
  const { user, logout, refreshUser } = useAuth();
  const [tab, setTab] = useState("overview");
  const { notifications, unreadCount, wsConnected, markRead, markAllRead } = useNotifications(Boolean(user));

  const [loading, setLoading] = useState(true);
  const [banner, setBanner] = useState({ type: "", text: "" });
  const [summary, setSummary] = useState(null);
  const [wards, setWards] = useState([]);
  const [categories, setCategories] = useState([]);
  const [snaps, setSnaps] = useState([]);
  const [complaints, setComplaints] = useState([]);
  const [cards, setCards] = useState([]);
  const [gifts, setGifts] = useState([]);
  const [redemptions, setRedemptions] = useState([]);
  const [ledger, setLedger] = useState([]);
  const [leaderboard, setLeaderboard] = useState({ topCitizens: [], wardRankings: [] });
  const [lbPeriod, setLbPeriod] = useState("monthly");
  const [lbWard, setLbWard] = useState("");

  // Forms
  const [snapForm, setSnapForm] = useState({
    category: "",
    ward: "",
    title: "",
    description: "",
    location_text: "",
    gps_consent: false,
    latitude: "",
    longitude: "",
    image: null,
  });
  const [cmpForm, setCmpForm] = useState({
    title: "",
    category: "Sanitation",
    ward: "",
    location_text: "",
    priority: "MEDIUM",
    description: "",
  });
  const [profileForm, setProfileForm] = useState({
    display_name: "",
    ward: "",
    is_public_on_leaderboard: true,
    show_avatar_publicly: false,
  });

  const loadData = useCallback(async () => {
    try {
      const [sumR, wardR, catR, snapR, cmpR, cardR, giftR, rdmR, ledR] = await Promise.all([
        apiClient.get("/rewards/summary/"),
        apiClient.get("/municipal/wards/"),
        apiClient.get("/contributions/categories/"),
        apiClient.get("/contributions/snaps/"),
        apiClient.get("/complaints/"),
        apiClient.get("/rewards/scratch-cards/"),
        apiClient.get("/rewards/gifts/"),
        apiClient.get("/rewards/redemptions/"),
        apiClient.get("/rewards/ledger/"),
      ]);
      setSummary(sumR.data);
      const wardList = wardR.data.data || wardR.data || [];
      setWards(wardList);
      setCategories(catR.data.data || catR.data || []);
      setSnaps(snapR.data.data || []);
      setComplaints(cmpR.data.data || []);
      setCards(cardR.data.data || []);
      setGifts(giftR.data.data || []);
      setRedemptions(rdmR.data.data || []);
      setLedger(ledR.data.data || []);
      if (user?.ward && !snapForm.ward) {
        setSnapForm((f) => ({ ...f, ward: String(user.ward) }));
        setCmpForm((f) => ({ ...f, ward: String(user.ward) }));
      }
    } catch (err) {
      setBanner({ type: "error", text: extractErrorMessage(err, "Failed to load dashboard data.") });
    } finally {
      setLoading(false);
    }
  }, [user?.ward]);

  const loadLeaderboard = useCallback(async () => {
    try {
      const params = { period: lbPeriod };
      if (lbWard) params.ward = lbWard;
      const res = await apiClient.get("/rewards/leaderboard/", { params });
      setLeaderboard(res.data);
    } catch {
      // Ignore transient failure
    }
  }, [lbPeriod, lbWard]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  useEffect(() => {
    loadLeaderboard();
  }, [loadLeaderboard]);

  useEffect(() => {
    if (user) {
      setProfileForm({
        display_name: user.display_name || "",
        ward: user.ward ? String(user.ward) : "",
        is_public_on_leaderboard: user.is_public_on_leaderboard,
        show_avatar_publicly: user.show_avatar_publicly,
      });
    }
  }, [user]);

  const requestGps = () => {
    if (!navigator.geolocation) {
      setBanner({ type: "error", text: "Geolocation is not supported in this browser." });
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setSnapForm((f) => ({
          ...f,
          gps_consent: true,
          latitude: pos.coords.latitude.toFixed(6),
          longitude: pos.coords.longitude.toFixed(6),
        }));
      },
      () => setBanner({ type: "error", text: "Location permission denied or unavailable." }),
      { enableHighAccuracy: true, timeout: 8000 }
    );
  };

  const handleSubmitSnap = async (e) => {
    e.preventDefault();
    setBanner({ type: "", text: "" });
    const fd = new FormData();
    fd.append("category", snapForm.category);
    fd.append("ward", snapForm.ward);
    fd.append("title", snapForm.title);
    fd.append("description", snapForm.description);
    fd.append("location_text", snapForm.location_text);
    fd.append("gps_consent", String(snapForm.gps_consent));
    if (snapForm.gps_consent && snapForm.latitude && snapForm.longitude) {
      fd.append("latitude", snapForm.latitude);
      fd.append("longitude", snapForm.longitude);
    }
    if (snapForm.image) fd.append("image", snapForm.image);

    try {
      await apiClient.post("/contributions/snaps/", fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setBanner({ type: "success", text: "Snap submitted! Points are awarded after municipal officer verification." });
      setSnapForm({
        category: "",
        ward: user?.ward ? String(user.ward) : "",
        title: "",
        description: "",
        location_text: "",
        gps_consent: false,
        latitude: "",
        longitude: "",
        image: null,
      });
      loadData();
    } catch (err) {
      setBanner({ type: "error", text: extractErrorMessage(err) });
    }
  };

  const handleSubmitComplaint = async (e) => {
    e.preventDefault();
    setBanner({ type: "", text: "" });
    try {
      await apiClient.post("/complaints/", {
        ...cmpForm,
        ward: Number(cmpForm.ward),
      });
      setBanner({ type: "success", text: "Complaint submitted and assigned a tracking ID." });
      setCmpForm({ title: "", category: "Sanitation", ward: user?.ward ? String(user.ward) : "", location_text: "", priority: "MEDIUM", description: "" });
      loadData();
    } catch (err) {
      setBanner({ type: "error", text: extractErrorMessage(err) });
    }
  };

  const handleRevealCard = async (cardId) => {
    try {
      await apiClient.post(`/rewards/scratch-cards/${cardId}/reveal/`);
      await loadData();
    } catch (err) {
      setBanner({ type: "error", text: extractErrorMessage(err) });
    }
  };

  const handleClaimCard = async (cardId) => {
    try {
      await apiClient.post(`/rewards/scratch-cards/${cardId}/claim/`);
      setBanner({ type: "success", text: "Scratch card reward claimed!" });
      await Promise.all([loadData(), refreshUser()]);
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
      await Promise.all([loadData(), refreshUser()]);
    } catch (err) {
      setBanner({ type: "error", text: extractErrorMessage(err) });
    }
  };

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    try {
      await apiClient.patch("/auth/me/", {
        ...profileForm,
        ward: profileForm.ward ? Number(profileForm.ward) : null,
      });
      setBanner({ type: "success", text: "Profile & privacy preferences updated." });
      refreshUser();
      loadLeaderboard();
    } catch (err) {
      setBanner({ type: "error", text: extractErrorMessage(err) });
    }
  };

  const navItems = [
    { id: "overview", label: "Dashboard", Icon: LayoutDashboard },
    { id: "snap", label: "Snap & Contribute", Icon: Camera },
    { id: "complaints", label: "My Complaints", Icon: ClipboardList },
    { id: "scratch", label: "Scratch Cards", Icon: Sparkles, badge: summary?.unscratchedCards || 0 },
    { id: "marketplace", label: "Rewards Store", Icon: Gift },
    { id: "leaderboard", label: "Leaderboard", Icon: Trophy },
    { id: "notifications", label: "Notifications", Icon: Bell, badge: unreadCount },
    { id: "profile", label: "Profile & Privacy", Icon: UserCheck },
  ];

  const lvl = summary?.level;
  const levelProgress = lvl?.nextLevelPoints
    ? Math.min(100, Math.round(((lvl.currentPoints - lvl.minPoints) / (lvl.nextLevelPoints - lvl.minPoints)) * 100))
    : 100;

  return (
    <PortalLayout
      title="Citizen Portal"
      user={user}
      navItems={navItems}
      activeTab={tab}
      onSelectTab={setTab}
      unreadCount={unreadCount}
      wsConnected={wsConnected}
      onOpenNotifications={() => setTab("notifications")}
      onLogout={logout}
    >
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

      {loading ? (
        <SkeletonList count={4} />
      ) : (
        <>
          {tab === "overview" && (
            <div className="space-y-6">
              <Card className="p-5">
                <div className="flex flex-wrap items-center justify-between gap-4">
                  <div>
                    <p className="text-xs font-medium uppercase tracking-wider text-emerald-700">
                      {lvl?.name || "Community Beginner"}
                    </p>
                    <h1 className="mt-1 text-xl font-semibold text-slate-900">
                      Welcome back, {user?.first_name || user?.username}
                    </h1>
                    <p className="mt-0.5 text-xs text-slate-500">
                      {user?.wardName ? `Assigned to ${user.wardName}` : "Select your ward in Profile to join local drives."}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setTab("snap")}
                    className="inline-flex items-center gap-2 rounded-md bg-emerald-700 px-4 py-2 text-xs font-medium text-white hover:bg-emerald-800"
                  >
                    <Camera className="h-4 w-4" aria-hidden="true" />
                    Snap &amp; Contribute
                  </button>
                </div>

                {lvl && (
                  <div className="mt-4">
                    <div className="flex justify-between text-xs text-slate-600">
                      <span>Level Progress ({lvl.currentPoints} lifetime pts)</span>
                      <span>
                        {lvl.nextLevelPoints
                          ? `${lvl.nextLevelPoints - lvl.currentPoints} pts to ${lvl.nextLevelName}`
                          : "Max Level Reached"}
                      </span>
                    </div>
                    <div className="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-slate-100">
                      <div className="h-full bg-emerald-600 transition-all" style={{ width: `${levelProgress}%` }} />
                    </div>
                  </div>
                )}
              </Card>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <StatTile label="Reward Points Balance" value={summary?.totalPoints ?? 0} hint={`${summary?.lifetimePoints ?? 0} lifetime`} Icon={Award} />
                <StatTile label="Available Scratch Cards" value={summary?.unscratchedCards ?? 0} hint="Tap Scratch Cards to play" Icon={Sparkles} accent="text-amber-700 bg-amber-50" />
                <StatTile label="Verified Snaps" value={summary?.verifiedSnaps ?? 0} hint={`${summary?.totalSnaps ?? 0} total submitted`} Icon={Camera} accent="text-sky-700 bg-sky-50" />
                <StatTile label="Participation Streak" value={`${summary?.streakDays ?? 0}d`} hint={`${summary?.giftsRedeemed ?? 0} gifts redeemed`} Icon={Flame} accent="text-rose-700 bg-rose-50" />
              </div>

              <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
                <Card>
                  <CardHeader title="Earned Badges" subtitle="Unlocked through verified community action" />
                  <div className="p-4">
                    {summary?.badges?.length ? (
                      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                        {summary.badges.map((cb) => (
                          <div key={cb.id} className="flex items-start gap-2.5 rounded-md border border-slate-200 p-2.5">
                            <Award className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700" aria-hidden="true" />
                            <div>
                              <p className="text-xs font-semibold text-slate-900">{cb.badge.name}</p>
                              <p className="text-[11px] text-slate-500">{cb.badge.description}</p>
                            </div>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <EmptyState title="No badges yet" description="Submit your first verified snap to unlock your first civic badge." />
                    )}
                  </div>
                </Card>

                <Card>
                  <CardHeader title="Recent Points &amp; Activities" subtitle="Immutable reward ledger" />
                  <div className="divide-y divide-slate-100">
                    {ledger.slice(0, 5).map((entry) => (
                      <div key={entry.id} className="flex items-center justify-between px-4 py-2.5 text-xs">
                        <div>
                          <p className="font-medium text-slate-800">{entry.description}</p>
                          <p className="text-[11px] text-slate-400">{new Date(entry.created_at).toLocaleString()}</p>
                        </div>
                        <span className={`font-semibold ${entry.points_delta >= 0 ? "text-emerald-700" : "text-rose-700"}`}>
                          {entry.points_delta >= 0 ? `+${entry.points_delta}` : entry.points_delta} pts
                        </span>
                      </div>
                    ))}
                    {!ledger.length && <p className="p-4 text-xs text-slate-500">No points transactions yet.</p>}
                  </div>
                </Card>
              </div>
            </div>
          )}

          {tab === "snap" && (
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
              <Card className="lg:col-span-2">
                <CardHeader title="Snap &amp; Contribute" subtitle="Points credited after officer verification" />
                <form onSubmit={handleSubmitSnap} className="space-y-3 p-4">
                  <div>
                    <label htmlFor="snap-cat" className="block text-xs font-medium text-slate-700">Category</label>
                    <select
                      id="snap-cat"
                      required
                      value={snapForm.category}
                      onChange={(e) => setSnapForm({ ...snapForm, category: e.target.value })}
                      className="mt-1 w-full rounded-md border border-slate-300 bg-white px-2.5 py-2 text-xs"
                    >
                      <option value="">Choose civic activity</option>
                      {categories.map((c) => (
                        <option key={c.id} value={c.id}>
                          {c.name} (+{c.default_points} pts{c.requires_gps ? ", GPS req" : ""})
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label htmlFor="snap-ward" className="block text-xs font-medium text-slate-700">Ward</label>
                    <select
                      id="snap-ward"
                      required
                      value={snapForm.ward}
                      onChange={(e) => setSnapForm({ ...snapForm, ward: e.target.value })}
                      className="mt-1 w-full rounded-md border border-slate-300 bg-white px-2.5 py-2 text-xs"
                    >
                      <option value="">Select ward</option>
                      {wards.map((w) => (
                        <option key={w.id} value={w.id}>{w.code} — {w.name}</option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label htmlFor="snap-title" className="block text-xs font-medium text-slate-700">Title</label>
                    <input
                      id="snap-title"
                      required
                      value={snapForm.title}
                      onChange={(e) => setSnapForm({ ...snapForm, title: e.target.value })}
                      className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-xs"
                      placeholder="e.g., Cleaned roadside litter near Gate 2"
                    />
                  </div>
                  <div>
                    <label htmlFor="snap-loc" className="block text-xs font-medium text-slate-700">Location / Landmark</label>
                    <input
                      id="snap-loc"
                      required
                      value={snapForm.location_text}
                      onChange={(e) => setSnapForm({ ...snapForm, location_text: e.target.value })}
                      className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-xs"
                    />
                  </div>
                  <div>
                    <label htmlFor="snap-desc" className="block text-xs font-medium text-slate-700">Description</label>
                    <textarea
                      id="snap-desc"
                      required
                      rows={3}
                      value={snapForm.description}
                      onChange={(e) => setSnapForm({ ...snapForm, description: e.target.value })}
                      className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-xs"
                    />
                  </div>
                  <div>
                    <label htmlFor="snap-file" className="block text-xs font-medium text-slate-700">
                      Capture Photo or Upload from Device
                    </label>
                    <input
                      id="snap-file"
                      type="file"
                      accept="image/jpeg,image/png,image/webp"
                      capture="environment"
                      required
                      onChange={(e) => setSnapForm({ ...snapForm, image: e.target.files?.[0] || null })}
                      className="mt-1 block w-full text-xs text-slate-600 file:mr-3 file:rounded-md file:border file:border-slate-300 file:bg-slate-50 file:px-3 file:py-1.5 file:text-xs file:font-medium"
                    />
                  </div>
                  <div className="flex items-center justify-between rounded-md border border-slate-200 bg-slate-50 p-2.5">
                    <div className="text-[11px] text-slate-600">
                      {snapForm.gps_consent ? `GPS attached (${snapForm.latitude}, ${snapForm.longitude})` : "Optional GPS location (consent required)"}
                    </div>
                    <button
                      type="button"
                      onClick={requestGps}
                      className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-100"
                    >
                      <MapPin className="h-3 w-3" aria-hidden="true" />
                      Attach GPS
                    </button>
                  </div>
                  <button type="submit" className="w-full rounded-md bg-emerald-700 px-4 py-2 text-xs font-medium text-white hover:bg-emerald-800">
                    Submit Contribution
                  </button>
                </form>
              </Card>

              <Card className="lg:col-span-3">
                <CardHeader title="Contribution Verification History" subtitle="Live review status from municipal officers" />
                <div className="divide-y divide-slate-100">
                  {snaps.map((s) => (
                    <div key={s.id} className="flex flex-wrap items-center justify-between gap-3 p-4">
                      <div className="flex items-center gap-3">
                        {s.image && (
                          <img src={s.image} alt={s.title} className="h-14 w-14 rounded-md border border-slate-200 object-cover" />
                        )}
                        <div>
                          <p className="text-xs font-semibold text-slate-900">{s.title}</p>
                          <p className="text-[11px] text-slate-500">
                            {s.reference_code} · {s.categoryName} · {s.wardName}
                          </p>
                          {s.review_notes && <p className="mt-0.5 text-[11px] text-slate-600">Officer note: {s.review_notes}</p>}
                        </div>
                      </div>
                      <div className="text-right">
                        <StatusBadge status={s.status} />
                        {s.points_awarded > 0 && (
                          <p className="mt-1 text-xs font-semibold text-emerald-700">+{s.points_awarded} pts</p>
                        )}
                      </div>
                    </div>
                  ))}
                  {!snaps.length && <p className="p-6 text-center text-xs text-slate-500">No snap contributions submitted yet.</p>}
                </div>
              </Card>
            </div>
          )}

          {tab === "complaints" && (
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
              <Card className="lg:col-span-2">
                <CardHeader title="Submit Service Complaint" subtitle="Routed to your ward &amp; municipal department" />
                <form onSubmit={handleSubmitComplaint} className="space-y-3 p-4">
                  <input
                    required
                    placeholder="Issue title (e.g., Streetlight outage)"
                    value={cmpForm.title}
                    onChange={(e) => setCmpForm({ ...cmpForm, title: e.target.value })}
                    className="w-full rounded-md border border-slate-300 px-3 py-1.5 text-xs"
                  />
                  <div className="grid grid-cols-2 gap-2">
                    <select
                      required
                      value={cmpForm.ward}
                      onChange={(e) => setCmpForm({ ...cmpForm, ward: e.target.value })}
                      className="rounded-md border border-slate-300 bg-white px-2 py-1.5 text-xs"
                    >
                      <option value="">Select Ward</option>
                      {wards.map((w) => (
                        <option key={w.id} value={w.id}>{w.code} — {w.name}</option>
                      ))}
                    </select>
                    <select
                      value={cmpForm.priority}
                      onChange={(e) => setCmpForm({ ...cmpForm, priority: e.target.value })}
                      className="rounded-md border border-slate-300 bg-white px-2 py-1.5 text-xs"
                    >
                      <option value="LOW">Low Priority</option>
                      <option value="MEDIUM">Medium Priority</option>
                      <option value="HIGH">High Priority</option>
                      <option value="URGENT">Urgent</option>
                    </select>
                  </div>
                  <input
                    required
                    placeholder="Category (Sanitation, Roads, Water, Lighting)"
                    value={cmpForm.category}
                    onChange={(e) => setCmpForm({ ...cmpForm, category: e.target.value })}
                    className="w-full rounded-md border border-slate-300 px-3 py-1.5 text-xs"
                  />
                  <input
                    required
                    placeholder="Exact street / landmark"
                    value={cmpForm.location_text}
                    onChange={(e) => setCmpForm({ ...cmpForm, location_text: e.target.value })}
                    className="w-full rounded-md border border-slate-300 px-3 py-1.5 text-xs"
                  />
                  <textarea
                    required
                    rows={3}
                    placeholder="Describe the issue"
                    value={cmpForm.description}
                    onChange={(e) => setCmpForm({ ...cmpForm, description: e.target.value })}
                    className="w-full rounded-md border border-slate-300 px-3 py-1.5 text-xs"
                  />
                  <button type="submit" className="w-full rounded-md bg-emerald-700 px-4 py-2 text-xs font-medium text-white hover:bg-emerald-800">
                    Submit Complaint
                  </button>
                </form>
              </Card>

              <Card className="lg:col-span-3">
                <CardHeader title="Complaint Tracking" subtitle="Real-time status &amp; municipal officer updates" />
                <div className="divide-y divide-slate-100">
                  {complaints.map((c) => (
                    <div key={c.id} className="space-y-2 p-4">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div>
                          <span className="font-mono text-[11px] text-slate-500">{c.reference_code}</span>
                          <h4 className="text-xs font-semibold text-slate-900">{c.title}</h4>
                        </div>
                        <StatusBadge status={c.status} />
                      </div>
                      <p className="text-xs text-slate-600">{c.description}</p>
                      <div className="flex flex-wrap gap-3 text-[11px] text-slate-500">
                        <span>Ward: {c.wardName}</span>
                        <span>Priority: {c.priority}</span>
                        {c.assignedToName && <span>Assigned to: {c.assignedToName}</span>}
                      </div>
                      {c.resolution_notes && (
                        <p className="rounded bg-emerald-50 px-2.5 py-1.5 text-[11px] text-emerald-800">
                          Resolution: {c.resolution_notes}
                        </p>
                      )}
                    </div>
                  ))}
                  {!complaints.length && <p className="p-6 text-center text-xs text-slate-500">No complaints filed.</p>}
                </div>
              </Card>
            </div>
          )}

          {tab === "scratch" && (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="text-base font-semibold text-slate-900">Scratch Card Vault</h2>
                  <p className="text-xs text-slate-500">Earn 1 scratch card per 50 lifetime civic points. Outcomes are securely pre-assigned.</p>
                </div>
              </div>
              {cards.length ? (
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
                  {cards.map((card) => (
                    <ScratchCardTile key={card.id} card={card} onReveal={handleRevealCard} onClaim={handleClaimCard} />
                  ))}
                </div>
              ) : (
                <EmptyState
                  title="No scratch cards yet"
                  description="Submit verified civic snaps to earn points and unlock scratch cards automatically."
                />
              )}
            </div>
          )}

          {tab === "marketplace" && (
            <div className="space-y-6">
              <Card className="p-4">
                <div className="flex items-center justify-between">
                  <div>
                    <h2 className="text-sm font-semibold text-slate-900">Municipal Rewards Marketplace</h2>
                    <p className="text-xs text-slate-500">Redeem your verified points for eco-friendly gifts and local vouchers.</p>
                  </div>
                  <div className="rounded-md bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-800">
                    Available Balance: {user?.total_points ?? 0} pts
                  </div>
                </div>
              </Card>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {gifts.map((g) => {
                  const canAfford = (user?.total_points ?? 0) >= g.points_required;
                  const inStock = g.stock_quantity > 0;
                  return (
                    <Card key={g.id} className="flex flex-col justify-between p-4">
                      <div>
                        <div className="flex items-center justify-between gap-2">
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

              <Card>
                <CardHeader title="Redemption History" />
                <div className="divide-y divide-slate-100">
                  {redemptions.map((r) => (
                    <div key={r.id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 text-xs">
                      <div>
                        <p className="font-semibold text-slate-900">{r.giftName} × {r.quantity}</p>
                        <p className="text-[11px] text-slate-500">{r.reference_code} · {r.points_spent} pts</p>
                      </div>
                      <StatusBadge status={r.status} />
                    </div>
                  ))}
                  {!redemptions.length && <p className="p-4 text-xs text-slate-500">No redemptions yet.</p>}
                </div>
              </Card>
            </div>
          )}

          {tab === "leaderboard" && (
            <div className="space-y-6">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 className="text-base font-semibold text-slate-900">Community Impact Leaderboard</h2>
                <div className="flex gap-2">
                  <select
                    aria-label="Filter leaderboard by ward"
                    value={lbWard}
                    onChange={(e) => setLbWard(e.target.value)}
                    className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                  >
                    <option value="">All Wards</option>
                    {wards.map((w) => (
                      <option key={w.id} value={w.id}>{w.name}</option>
                    ))}
                  </select>
                  <select
                    aria-label="Leaderboard period"
                    value={lbPeriod}
                    onChange={(e) => setLbPeriod(e.target.value)}
                    className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                  >
                    <option value="monthly">Monthly</option>
                    <option value="yearly">Yearly</option>
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
                <Card>
                  <CardHeader title="Top Contributing Citizens" subtitle="Privacy-respecting display names only" />
                  <div className="divide-y divide-slate-100">
                    {leaderboard.topCitizens.map((c) => (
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
                    {leaderboard.wardRankings.map((w) => (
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
                          <p className="text-[11px] text-slate-500">{w.verifiedSnaps} verified snaps</p>
                        </div>
                      </div>
                    ))}
                  </div>
                </Card>
              </div>
            </div>
          )}

          {tab === "notifications" && (
            <Card>
              <CardHeader
                title="Notifications"
                subtitle={wsConnected ? "Live WebSocket updates active" : "Syncing notifications"}
                action={
                  <button
                    type="button"
                    onClick={markAllRead}
                    className="inline-flex items-center gap-1 rounded border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    <Check className="h-3.5 w-3.5" aria-hidden="true" />
                    Mark all read
                  </button>
                }
              />
              <div className="divide-y divide-slate-100">
                {notifications.map((n) => (
                  <div key={n.id} className={`flex items-start justify-between gap-3 p-4 ${n.is_read ? "bg-white" : "bg-emerald-50/40"}`}>
                    <div>
                      <p className="text-xs font-semibold text-slate-900">{n.title}</p>
                      <p className="mt-0.5 text-xs text-slate-600">{n.message}</p>
                      <p className="mt-1 text-[11px] text-slate-400">{new Date(n.created_at).toLocaleString()}</p>
                    </div>
                    {!n.is_read && (
                      <button
                        type="button"
                        onClick={() => markRead(n.id)}
                        className="shrink-0 rounded border border-slate-300 px-2 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-100"
                      >
                        Mark read
                      </button>
                    )}
                  </div>
                ))}
                {!notifications.length && <p className="p-6 text-center text-xs text-slate-500">No notifications yet.</p>}
              </div>
            </Card>
          )}

          {tab === "profile" && (
            <Card className="max-w-lg">
              <CardHeader title="Profile &amp; Leaderboard Privacy" subtitle="Control how your identity appears publicly" />
              <form onSubmit={handleSaveProfile} className="space-y-4 p-4">
                <div>
                  <label htmlFor="prof-display" className="block text-xs font-medium text-slate-700">Public Display Name</label>
                  <input
                    id="prof-display"
                    value={profileForm.display_name}
                    onChange={(e) => setProfileForm({ ...profileForm, display_name: e.target.value })}
                    className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-xs"
                  />
                </div>
                <div>
                  <label htmlFor="prof-ward" className="block text-xs font-medium text-slate-700">Home Ward</label>
                  <select
                    id="prof-ward"
                    value={profileForm.ward}
                    onChange={(e) => setProfileForm({ ...profileForm, ward: e.target.value })}
                    className="mt-1 w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                  >
                    <option value="">Unassigned</option>
                    {wards.map((w) => (
                      <option key={w.id} value={w.id}>{w.code} — {w.name}</option>
                    ))}
                  </select>
                </div>
                <label className="flex items-center gap-2 text-xs text-slate-700">
                  <input
                    type="checkbox"
                    checked={profileForm.is_public_on_leaderboard}
                    onChange={(e) => setProfileForm({ ...profileForm, is_public_on_leaderboard: e.target.checked })}
                  />
                  Show my display name on community leaderboards (uncheck to appear as Anonymous Citizen #ID)
                </label>
                <button type="submit" className="rounded-md bg-emerald-700 px-4 py-2 text-xs font-medium text-white hover:bg-emerald-800">
                  Save Preferences
                </button>
              </form>
            </Card>
          )}
        </>
      )}
    </PortalLayout>
  );
}
