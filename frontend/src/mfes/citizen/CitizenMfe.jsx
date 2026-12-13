import { useCallback, useEffect, useState } from "react";
import {
  AlertOctagon,
  Award,
  Camera,
  Check,
  CheckCircle2,
  Flame,
  GitMerge,
  Lightbulb,
  MapPin,
  MapPinPlus,
  Sparkles,
  Trash2,
  Waves,
  Zap,
} from "lucide-react";
import { apiClient, extractErrorMessage } from "../../api/client";
import { Card, CardHeader, EmptyState, SkeletonList, StatTile, StatusBadge } from "../../components/UI";
import { ReportLocationMap } from "../../components/ReportLocationMap";
import { MFE_EVENTS, mfeBus } from "../contracts";

const CATEGORY_ICON_MAP = {
  "water-logging": { Icon: Waves, color: "text-blue-600" },
  "exposed-wire": { Icon: Zap, color: "text-rose-600" },
  pothole: { Icon: AlertOctagon, color: "text-amber-600" },
  "broken-streetlight": { Icon: Lightbulb, color: "text-indigo-600" },
};

function canDeleteReport(report, allowedStatus, now) {
  const createdAt = Date.parse(report.created_at);
  return report.status === allowedStatus
    && Number.isFinite(createdAt)
    && createdAt <= now
    && now - createdAt < 60 * 60 * 1000;
}

function getLocationErrorMessage(error) {
  if (typeof window !== "undefined" && window.isSecureContext === false) {
    return "Location access requires HTTPS or localhost. Enter the site coordinates manually if needed.";
  }
  if (error?.code === 1) {
    return "Location permission was denied. Allow location access in your browser's site settings, or enter coordinates manually.";
  }
  if (error?.code === 2) {
    return "Your device could not determine its location. Check device location services, or enter coordinates manually.";
  }
  if (error?.code === 3) {
    return "Location lookup timed out. Try again or enter coordinates manually.";
  }
  return "Could not determine your location. Check browser and device location settings, or enter coordinates manually.";
}

export default function CitizenMfe({
  tab,
  user,
  refreshUser,
  notifications,
  wsConnected,
  markRead,
  markAllRead,
  onNavigateTab,
}) {
  const [loading, setLoading] = useState(true);
  const [banner, setBanner] = useState({ type: "", text: "" });
  const [now, setNow] = useState(Date.now());
  const [deletingRecord, setDeletingRecord] = useState("");
  const [bootstrap, setBootstrap] = useState({
    summary: null,
    wards: [],
    categories: [],
    snaps: [],
    masterPins: [],
    complaints: [],
  });
  const [proximity, setProximity] = useState(null);

  const [snapForm, setSnapForm] = useState({
    category: "",
    ward: user?.ward ? String(user.ward) : "",
    title: "",
    description: "",
    location_text: "",
    gps_consent: true,
    latitude: "8.55812",
    longitude: "76.88154",
    image: null,
  });
  const [cmpForm, setCmpForm] = useState({
    title: "",
    category: "Sanitation",
    ward: user?.ward ? String(user.ward) : "",
    location_text: "",
    latitude: "",
    longitude: "",
    priority: "MEDIUM",
    description: "",
  });
  const [profileForm, setProfileForm] = useState({
    display_name: user?.display_name || "",
    ward: user?.ward ? String(user.ward) : "",
    is_public_on_leaderboard: user?.is_public_on_leaderboard ?? true,
  });

  const loadBootstrap = useCallback(async () => {
    try {
      const res = await apiClient.get("/bff/citizen/bootstrap/");
      setBootstrap(res.data);
      if (!snapForm.category && res.data.categories?.length) {
        setSnapForm((f) => ({
          ...f,
          category: String(res.data.categories[0].id),
          ward: f.ward || (res.data.wards?.[0]?.id ? String(res.data.wards[0].id) : ""),
        }));
      }
    } catch (err) {
      setBanner({ type: "error", text: extractErrorMessage(err, "Failed to load citizen portal.") });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadBootstrap();
    return mfeBus.on(MFE_EVENTS.POINTS_UPDATED, loadBootstrap);
  }, [loadBootstrap]);

  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 10000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    if (!snapForm.category || !snapForm.gps_consent || !snapForm.latitude || !snapForm.longitude) {
      setProximity(null);
      return;
    }
    const timer = setTimeout(() => {
      apiClient
        .get("/contributions/proximity-check/", {
          params: {
            lat: snapForm.latitude,
            lng: snapForm.longitude,
            category: snapForm.category,
          },
        })
        .then((res) => setProximity(res.data))
        .catch(() => setProximity(null));
    }, 250);
    return () => clearTimeout(timer);
  }, [snapForm.category, snapForm.gps_consent, snapForm.latitude, snapForm.longitude]);

  const requestGps = () => {
    if (typeof window !== "undefined" && window.isSecureContext === false) {
      setBanner({ type: "error", text: getLocationErrorMessage() });
      return;
    }
    if (!navigator.geolocation) {
      setBanner({ type: "error", text: getLocationErrorMessage() });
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
        setBanner({ type: "", text: "" });
      },
      (error) => setBanner({ type: "error", text: getLocationErrorMessage(error) }),
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 30000 }
    );
  };

  const requestComplaintGps = () => {
    if (typeof window !== "undefined" && window.isSecureContext === false) {
      setBanner({ type: "error", text: getLocationErrorMessage() });
      return;
    }
    if (!navigator.geolocation) {
      setBanner({ type: "error", text: getLocationErrorMessage() });
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setCmpForm((form) => ({
          ...form,
          latitude: pos.coords.latitude.toFixed(6),
          longitude: pos.coords.longitude.toFixed(6),
        }));
        setBanner({ type: "", text: "" });
      },
      (error) => setBanner({ type: "error", text: getLocationErrorMessage(error) }),
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 30000 }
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
      const res = await apiClient.post("/contributions/snaps/", fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setBanner({
        type: "success",
        text: `Snap submitted (${res.data.pinCode || res.data.reference_code})! Engagement credits & scratch card milestones unlock once verified by an officer.`,
      });
      setSnapForm((f) => ({
        ...f,
        title: "",
        description: "",
        location_text: "",
        image: null,
      }));
      loadBootstrap();
    } catch (err) {
      setBanner({ type: "error", text: extractErrorMessage(err) });
    }
  };

  const handleConfirmPinResolution = async (pinId) => {
    try {
      await apiClient.post(`/contributions/pins/${pinId}/confirm/`);
      setBanner({ type: "success", text: "Issue closure confirmed! +5 bonus verification credits added." });
      await Promise.all([loadBootstrap(), refreshUser()]);
      mfeBus.emit(MFE_EVENTS.POINTS_UPDATED);
    } catch (err) {
      setBanner({ type: "error", text: extractErrorMessage(err) });
    }
  };

  const handleSubmitComplaint = async (e) => {
    e.preventDefault();
    setBanner({ type: "", text: "" });
    const hasLatitude = cmpForm.latitude !== "";
    const hasLongitude = cmpForm.longitude !== "";
    if (hasLatitude !== hasLongitude) {
      setBanner({ type: "error", text: "Enter both latitude and longitude, or leave both blank." });
      return;
    }
    if (
      hasLatitude
      && (
        !Number.isFinite(Number(cmpForm.latitude))
        || Number(cmpForm.latitude) < -90
        || Number(cmpForm.latitude) > 90
        || !Number.isFinite(Number(cmpForm.longitude))
        || Number(cmpForm.longitude) < -180
        || Number(cmpForm.longitude) > 180
      )
    ) {
      setBanner({ type: "error", text: "Enter valid coordinates: latitude from -90 to 90 and longitude from -180 to 180." });
      return;
    }
    try {
      await apiClient.post("/complaints/", {
        ...cmpForm,
        ward: Number(cmpForm.ward),
        latitude: cmpForm.latitude || null,
        longitude: cmpForm.longitude || null,
      });
      setBanner({ type: "success", text: "Complaint submitted and routed to your municipal ward." });
      setCmpForm({
        title: "",
        category: "Sanitation",
        ward: user?.ward ? String(user.ward) : "",
        location_text: "",
        latitude: "",
        longitude: "",
        priority: "MEDIUM",
        description: "",
      });
      loadBootstrap();
    } catch (err) {
      setBanner({ type: "error", text: extractErrorMessage(err) });
    }
  };

  const handleDeleteReport = async (type, report) => {
    const label = type === "snap" ? "snap" : "complaint";
    if (!window.confirm(`Delete this ${label}? This cannot be undone.`)) return;

    const key = `${type}-${report.id}`;
    setDeletingRecord(key);
    setBanner({ type: "", text: "" });
    try {
      const endpoint = type === "snap" ? `/contributions/snaps/${report.id}/` : `/complaints/${report.id}/`;
      await apiClient.delete(endpoint);
      setBanner({ type: "success", text: `Your ${label} was deleted.` });
      await loadBootstrap();
    } catch (err) {
      setBanner({ type: "error", text: extractErrorMessage(err, `Could not delete the ${label}.`) });
    } finally {
      setDeletingRecord("");
    }
  };

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    try {
      await apiClient.patch("/auth/me/", {
        ...profileForm,
        ward: profileForm.ward ? Number(profileForm.ward) : null,
      });
      setBanner({ type: "success", text: "Profile and leaderboard privacy settings saved." });
      refreshUser();
      loadBootstrap();
    } catch (err) {
      setBanner({ type: "error", text: extractErrorMessage(err) });
    }
  };

  if (loading) return <SkeletonList count={4} />;

  const { summary, wards, categories, snaps, masterPins = [], complaints } = bootstrap;
  const lvl = summary?.level;
  const levelProgress = lvl?.nextLevelPoints
    ? Math.min(100, Math.round(((lvl.currentPoints - lvl.minPoints) / (lvl.nextLevelPoints - lvl.minPoints)) * 100))
    : 100;

  const selectedCatObj = categories.find((c) => String(c.id) === String(snapForm.category));

  return (
    <div className="space-y-6" data-mfe="mfe-citizen">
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

      {tab === "overview" && (
        <>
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
                  Snap potholes, streetlights, water-logging &amp; exposed wires to earn credits, scratch cards, and gifts.
                </p>
              </div>
              <button
                type="button"
                onClick={() => onNavigateTab("snap")}
                className="inline-flex items-center gap-2 rounded-md bg-emerald-700 px-4 py-2 text-xs font-medium text-white hover:bg-emerald-800"
              >
                <Camera className="h-4 w-4" aria-hidden="true" />
                Snap Issue &amp; Earn Credits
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
            <StatTile label="Reward Credits Balance" value={summary?.totalPoints ?? 0} hint={`${summary?.lifetimePoints ?? 0} lifetime`} Icon={Award} />
            <StatTile label="Available Scratch Cards" value={summary?.unscratchedCards ?? 0} hint="Play in Scratch Cards" Icon={Sparkles} accent="text-amber-700 bg-amber-50" />
            <StatTile label="Verified Snaps" value={summary?.verifiedSnaps ?? 0} hint={`${summary?.totalSnaps ?? 0} submitted`} Icon={Camera} accent="text-sky-700 bg-sky-50" />
            <StatTile label="Participation Streak" value={`${summary?.streakDays ?? 0}d`} hint={`${summary?.giftsRedeemed ?? 0} gifts redeemed`} Icon={Flame} accent="text-rose-700 bg-rose-50" />
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader title="Earned Achievement Badges" />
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
                  <EmptyState title="No badges yet" description="Get your first issue snap verified to unlock civic badges." />
                )}
              </div>
            </Card>

            <Card>
              <CardHeader title="Subscribed 50m Street Pins" subtitle="Live crew dispatch &amp; repair feed" />
              <div className="divide-y divide-slate-100">
                {masterPins.slice(0, 5).map((pin) => (
                  <div key={pin.id} className="flex items-center justify-between px-4 py-2.5 text-xs">
                    <div>
                      <p className="font-semibold text-slate-800">{pin.pin_code} · {pin.categoryName}</p>
                      <p className="text-[11px] text-slate-500">{pin.landmark} ({pin.report_count}x reports)</p>
                    </div>
                    <StatusBadge status={pin.status} />
                  </div>
                ))}
                {!masterPins.length && <p className="p-4 text-xs text-slate-500">No street pins tracked yet.</p>}
              </div>
            </Card>
          </div>
        </>
      )}

      {tab === "snap" && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <Card className="lg:col-span-7">
            <CardHeader
              title="Snap Civic Issue &amp; Earn Credits"
              subtitle="50m Geo-Deduplication clusters nearby reports automatically"
            />
            <form onSubmit={handleSubmitSnap} className="space-y-4 p-4">
              <div>
                <p className="mb-2 text-xs font-semibold text-slate-700">1. Select Civic Issue / Contribution Category</p>
                <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                  {categories.slice(0, 8).map((c) => {
                    const iconCfg = CATEGORY_ICON_MAP[c.slug] || { Icon: Camera, color: "text-emerald-700" };
                    const CatIcon = iconCfg.Icon;
                    const active = String(snapForm.category) === String(c.id);
                    return (
                      <button
                        key={c.id}
                        type="button"
                        onClick={() => setSnapForm({ ...snapForm, category: String(c.id), title: snapForm.title || `${c.name} report` })}
                        className={`flex flex-col items-center justify-center rounded-lg border p-2.5 text-center transition ${
                          active
                            ? "border-emerald-600 bg-emerald-50 text-emerald-900"
                            : "border-slate-200 bg-white text-slate-700 hover:border-slate-300"
                        }`}
                      >
                        <CatIcon className={`mb-1 h-5 w-5 ${iconCfg.color}`} aria-hidden="true" />
                        <span className="line-clamp-1 text-[11px] font-semibold">{c.name}</span>
                        <span className="mt-0.5 text-[10px] font-medium text-emerald-700">+{c.default_points} credits</span>
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="space-y-3 rounded-lg border border-slate-200 bg-slate-50 p-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-slate-700">2. Geo-Tagged Location (50m Smart Radius)</span>
                  <button
                    type="button"
                    onClick={requestGps}
                    className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-100"
                  >
                    <MapPin className="h-3 w-3 text-emerald-700" aria-hidden="true" />
                    Refresh Device GPS
                  </button>
                </div>

                <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                  <div>
                    <label className="block text-[11px] text-slate-500">Latitude</label>
                    <input
                      type="number"
                      step="0.000001"
                      value={snapForm.latitude}
                      onChange={(e) => setSnapForm({ ...snapForm, latitude: e.target.value, gps_consent: true })}
                      className="mt-0.5 w-full rounded border border-slate-300 bg-white px-2.5 py-1.5 font-mono text-xs"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] text-slate-500">Longitude</label>
                    <input
                      type="number"
                      step="0.000001"
                      value={snapForm.longitude}
                      onChange={(e) => setSnapForm({ ...snapForm, longitude: e.target.value, gps_consent: true })}
                      className="mt-0.5 w-full rounded border border-slate-300 bg-white px-2.5 py-1.5 font-mono text-xs"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] text-slate-500">Municipal Ward</label>
                    <select
                      required
                      value={snapForm.ward}
                      onChange={(e) => setSnapForm({ ...snapForm, ward: e.target.value })}
                      className="mt-0.5 w-full rounded border border-slate-300 bg-white px-2 py-1.5 text-xs"
                    >
                      <option value="">Select Ward</option>
                      {wards.map((w) => (
                        <option key={w.id} value={w.id}>{w.code} — {w.name}</option>
                      ))}
                    </select>
                  </div>
                </div>

                {proximity && (
                  <div
                    className={`flex items-start gap-2 rounded-md border p-2.5 text-xs ${
                      proximity.match
                        ? "border-amber-300 bg-amber-50 text-amber-900"
                        : "border-emerald-200 bg-emerald-50 text-emerald-900"
                    }`}
                  >
                    {proximity.match ? (
                      <GitMerge className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
                    ) : (
                      <MapPinPlus className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700" aria-hidden="true" />
                    )}
                    <div>
                      {proximity.match ? (
                        <>
                          <p className="font-semibold">
                            50m Cluster Match ({proximity.distanceMeters}m away) — Master Pin {proximity.masterPin.pin_code}
                          </p>
                          <p className="text-[11px]">
                            Submitting links your photo to {proximity.masterPin.landmark} ({proximity.masterPin.report_count} existing reports) and boosts priority!
                          </p>
                        </>
                      ) : (
                        <>
                          <p className="font-semibold">Clear 50m Radius — New Master Street Pin</p>
                          <p className="text-[11px]">
                            No open {selectedCatObj?.name} reports within 50m. A new pin will be created and dispatched.
                          </p>
                        </>
                      )}
                    </div>
                  </div>
                )}
              </div>

              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                <input
                  required
                  placeholder="Issue / Activity title"
                  value={snapForm.title}
                  onChange={(e) => setSnapForm({ ...snapForm, title: e.target.value })}
                  className="rounded-md border border-slate-300 px-3 py-1.5 text-xs"
                />
                <input
                  required
                  placeholder="Street / Landmark (e.g., Main Gate Pole #14)"
                  value={snapForm.location_text}
                  onChange={(e) => setSnapForm({ ...snapForm, location_text: e.target.value })}
                  className="rounded-md border border-slate-300 px-3 py-1.5 text-xs"
                />
              </div>

              <textarea
                required
                rows={2}
                placeholder="Describe severity, hazard details, or cleanup activity"
                value={snapForm.description}
                onChange={(e) => setSnapForm({ ...snapForm, description: e.target.value })}
                className="w-full rounded-md border border-slate-300 px-3 py-1.5 text-xs"
              />

              <div>
                <label className="block text-xs font-medium text-slate-700">3. Evidence Photo (Camera or Gallery)</label>
                <input
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  capture="environment"
                  required
                  onChange={(e) => setSnapForm({ ...snapForm, image: e.target.files?.[0] || null })}
                  className="mt-1 block w-full text-xs text-slate-600 file:mr-3 file:rounded-md file:border file:border-slate-300 file:bg-slate-50 file:px-3 file:py-1.5 file:text-xs"
                />
              </div>

              <button type="submit" className="w-full rounded-md bg-emerald-700 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-800">
                {proximity?.match
                  ? `Link to Master Pin ${proximity.masterPin.pin_code} & Earn +${selectedCatObj?.default_points || 20} Credits on Verify`
                  : `Create Geo-Tagged Pin & Earn +${selectedCatObj?.default_points || 20} Credits on Verify`}
              </button>
            </form>
          </Card>

          <Card className="lg:col-span-5">
            <CardHeader title="Your Snaps &amp; Subscribed Pins" subtitle="Track officer verification &amp; crew dispatch" />
            <div className="divide-y divide-slate-100">
              {snaps.map((s) => (
                <div key={s.id} className="flex flex-wrap items-center justify-between gap-3 p-3.5">
                  <div className="flex items-center gap-3">
                    {s.image && <img src={s.image} alt={s.title} className="h-12 w-12 rounded border border-slate-200 object-cover" />}
                    <div>
                      <p className="text-xs font-semibold text-slate-900">{s.title}</p>
                      <p className="text-[11px] text-slate-500">
                        {s.pinCode || s.reference_code} · {s.categoryName}
                      </p>
                    </div>
                  </div>
                  <div className="text-right">
                    <StatusBadge status={s.status} />
                    {s.points_awarded > 0 && <p className="mt-1 text-xs font-semibold text-emerald-700">+{s.points_awarded} credits</p>}
                    {canDeleteReport(s, "PENDING", now) && (
                      <button
                        type="button"
                        disabled={deletingRecord === `snap-${s.id}`}
                        onClick={() => handleDeleteReport("snap", s)}
                        className="mt-1 inline-flex items-center gap-1 rounded border border-rose-200 px-2 py-1 text-[11px] font-medium text-rose-700 hover:bg-rose-50 disabled:opacity-50"
                      >
                        <Trash2 className="h-3 w-3" aria-hidden="true" />
                        {deletingRecord === `snap-${s.id}` ? "Deleting..." : "Delete"}
                      </button>
                    )}
                  </div>
                </div>
              ))}
              {!snaps.length && <p className="p-6 text-center text-xs text-slate-500">No snaps uploaded yet.</p>}
            </div>
          </Card>
        </div>
      )}

      {tab === "resolution" && (
        <div className="space-y-4">
          <div>
            <h2 className="text-base font-semibold text-slate-900">Before / After Repair Proof</h2>
            <p className="text-xs text-slate-500">Verify municipal crew fixes and earn +5 bonus civic verification credits.</p>
          </div>
          {masterPins.length ? (
            <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
              {masterPins.map((pin) => (
                <Card key={pin.id} className="overflow-hidden">
                  <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
                    <div>
                      <span className="font-mono text-xs font-bold text-slate-900">{pin.pin_code}</span>
                      <span className="ml-2 text-xs font-semibold text-slate-700">{pin.categoryName}</span>
                      <p className="text-[11px] text-slate-500">{pin.landmark} · {pin.wardName}</p>
                    </div>
                    <StatusBadge status={pin.status} />
                  </div>
                  <div className="grid grid-cols-2 gap-2 bg-slate-50 p-3">
                    <div>
                      <span className="mb-1 inline-block rounded bg-rose-100 px-1.5 py-0.5 text-[10px] font-bold text-rose-800">BEFORE</span>
                      {pin.before_photo ? (
                        <img src={pin.before_photo} alt="Before repair" className="h-32 w-full rounded border border-slate-200 object-cover" />
                      ) : (
                        <div className="flex h-32 items-center justify-center rounded border border-dashed border-slate-300 bg-white text-[11px] text-slate-400">No photo</div>
                      )}
                    </div>
                    <div>
                      <span className="mb-1 inline-block rounded bg-emerald-100 px-1.5 py-0.5 text-[10px] font-bold text-emerald-800">AFTER</span>
                      {pin.after_photo ? (
                        <img src={pin.after_photo} alt="After repair" className="h-32 w-full rounded border border-emerald-300 object-cover" />
                      ) : (
                        <div className="flex h-32 items-center justify-center rounded border border-dashed border-slate-300 bg-white px-2 text-center text-[11px] text-slate-500">
                          {pin.assigned_van ? `${pin.assigned_van} en route` : "Awaiting dispatch"}
                        </div>
                      )}
                    </div>
                  </div>
                  <div className="space-y-2 p-3 text-xs">
                    {pin.resolution_note && <p className="text-slate-600"><strong>Crew log:</strong> {pin.resolution_note}</p>}
                    {pin.status === "RESOLVED" && (
                      pin.citizen_confirmed ? (
                        <div className="flex items-center justify-center gap-1.5 rounded-md border border-emerald-200 bg-emerald-50 py-2 font-semibold text-emerald-800">
                          <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                          Verified &amp; Confirmed by Citizen
                        </div>
                      ) : (
                        <button
                          type="button"
                          onClick={() => handleConfirmPinResolution(pin.id)}
                          className="w-full rounded-md bg-emerald-700 py-2 font-semibold text-white hover:bg-emerald-800"
                        >
                          Confirm Issue Resolved (+5 Bonus Credits)
                        </button>
                      )
                    )}
                  </div>
                </Card>
              ))}
            </div>
          ) : (
            <EmptyState title="No street issue pins yet" description="Snap a pothole, streetlight, water-logging, or exposed wire to start tracking." />
          )}
        </div>
      )}

      {tab === "complaints" && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
          <Card className="lg:col-span-2">
            <CardHeader title="Submit Municipal Complaint" />
            <form onSubmit={handleSubmitComplaint} className="space-y-3 p-4">
              <input required placeholder="Title" value={cmpForm.title} onChange={(e) => setCmpForm({ ...cmpForm, title: e.target.value })} className="w-full rounded-md border border-slate-300 px-3 py-1.5 text-xs" />
              <div className="grid grid-cols-2 gap-2">
                <select required value={cmpForm.ward} onChange={(e) => setCmpForm({ ...cmpForm, ward: e.target.value })} className="rounded-md border border-slate-300 bg-white px-2 py-1.5 text-xs">
                  <option value="">Ward</option>
                  {wards.map((w) => <option key={w.id} value={w.id}>{w.code} — {w.name}</option>)}
                </select>
                <select value={cmpForm.priority} onChange={(e) => setCmpForm({ ...cmpForm, priority: e.target.value })} className="rounded-md border border-slate-300 bg-white px-2 py-1.5 text-xs">
                  <option value="LOW">Low</option>
                  <option value="MEDIUM">Medium</option>
                  <option value="HIGH">High</option>
                  <option value="URGENT">Urgent</option>
                </select>
              </div>
              <input required placeholder="Category" value={cmpForm.category} onChange={(e) => setCmpForm({ ...cmpForm, category: e.target.value })} className="w-full rounded-md border border-slate-300 px-3 py-1.5 text-xs" />
              <input required placeholder="Location" value={cmpForm.location_text} onChange={(e) => setCmpForm({ ...cmpForm, location_text: e.target.value })} className="w-full rounded-md border border-slate-300 px-3 py-1.5 text-xs" />
              <div className="space-y-2 rounded-md border border-slate-200 bg-slate-50 p-2.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-[11px] text-slate-600">
                    {cmpForm.latitude && cmpForm.longitude
                      ? `Complaint location: ${cmpForm.latitude}, ${cmpForm.longitude}`
                      : "Attach your location or enter the reported site's coordinates (optional)."}
                  </p>
                  <button
                    type="button"
                    onClick={requestComplaintGps}
                    className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-100"
                  >
                    <MapPin className="h-3 w-3 text-emerald-700" aria-hidden="true" />
                    Use my location
                  </button>
                </div>
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  <div>
                    <label htmlFor="complaint-latitude" className="block text-[11px] font-medium text-slate-600">Latitude</label>
                    <input
                      id="complaint-latitude"
                      type="number"
                      min="-90"
                      max="90"
                      step="0.000001"
                      value={cmpForm.latitude}
                      onChange={(e) => setCmpForm({ ...cmpForm, latitude: e.target.value })}
                      className="mt-1 w-full rounded border border-slate-300 bg-white px-2.5 py-1.5 font-mono text-xs"
                      placeholder="e.g. 8.558120"
                    />
                  </div>
                  <div>
                    <label htmlFor="complaint-longitude" className="block text-[11px] font-medium text-slate-600">Longitude</label>
                    <input
                      id="complaint-longitude"
                      type="number"
                      min="-180"
                      max="180"
                      step="0.000001"
                      value={cmpForm.longitude}
                      onChange={(e) => setCmpForm({ ...cmpForm, longitude: e.target.value })}
                      className="mt-1 w-full rounded border border-slate-300 bg-white px-2.5 py-1.5 font-mono text-xs"
                      placeholder="e.g. 76.881540"
                    />
                  </div>
                </div>
                {cmpForm.latitude && cmpForm.longitude && (
                  <ReportLocationMap latitude={cmpForm.latitude} longitude={cmpForm.longitude} label="Complaint location" />
                )}
              </div>
              <textarea required rows={3} placeholder="Description" value={cmpForm.description} onChange={(e) => setCmpForm({ ...cmpForm, description: e.target.value })} className="w-full rounded-md border border-slate-300 px-3 py-1.5 text-xs" />
              <button type="submit" className="w-full rounded-md bg-emerald-700 px-4 py-2 text-xs font-medium text-white hover:bg-emerald-800">Submit Complaint</button>
            </form>
          </Card>

          <Card className="lg:col-span-3">
            <CardHeader title="My Complaints &amp; Tracking" />
            <div className="divide-y divide-slate-100">
              {complaints.map((c) => (
                <div key={c.id} className="space-y-1.5 p-4">
                  <div className="flex items-center justify-between gap-2">
                    <div>
                      <span className="font-mono text-[11px] text-slate-500">{c.reference_code}</span>
                      <h4 className="text-xs font-semibold text-slate-900">{c.title}</h4>
                    </div>
                    <StatusBadge status={c.status} />
                  </div>
                  <p className="text-xs text-slate-600">{c.description}</p>
                  <p className="text-[11px] text-slate-500">Ward: {c.wardName} · Priority: {c.priority}{c.assignedToName ? ` · Assigned: ${c.assignedToName}` : ""}</p>
                  {c.latitude != null && c.longitude != null && (
                    <ReportLocationMap latitude={c.latitude} longitude={c.longitude} label={`Complaint ${c.reference_code}`} />
                  )}
                  {canDeleteReport(c, "SUBMITTED", now) && (
                    <button
                      type="button"
                      disabled={deletingRecord === `complaint-${c.id}`}
                      onClick={() => handleDeleteReport("complaint", c)}
                      className="inline-flex items-center gap-1 rounded border border-rose-200 px-2 py-1 text-[11px] font-medium text-rose-700 hover:bg-rose-50 disabled:opacity-50"
                    >
                      <Trash2 className="h-3 w-3" aria-hidden="true" />
                      {deletingRecord === `complaint-${c.id}` ? "Deleting..." : "Delete"}
                    </button>
                  )}
                </div>
              ))}
              {!complaints.length && <p className="p-6 text-center text-xs text-slate-500">No complaints filed.</p>}
            </div>
          </Card>
        </div>
      )}

      {tab === "notifications" && (
        <Card>
          <CardHeader
            title="Live Notifications"
            subtitle={wsConnected ? "WebSocket active via BFF ticket" : "Syncing"}
            action={
              <button type="button" onClick={markAllRead} className="inline-flex items-center gap-1 rounded border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700">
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
                  <button type="button" onClick={() => markRead(n.id)} className="rounded border border-slate-300 px-2 py-1 text-[11px] font-medium text-slate-700">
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
          <CardHeader title="Profile &amp; Leaderboard Privacy" />
          <form onSubmit={handleSaveProfile} className="space-y-4 p-4">
            <div>
              <label htmlFor="prof-display" className="block text-xs font-medium text-slate-700">Public Display Name</label>
              <input id="prof-display" value={profileForm.display_name} onChange={(e) => setProfileForm({ ...profileForm, display_name: e.target.value })} className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-xs" />
            </div>
            <div>
              <label htmlFor="prof-ward" className="block text-xs font-medium text-slate-700">Home Ward</label>
              <select id="prof-ward" value={profileForm.ward} onChange={(e) => setProfileForm({ ...profileForm, ward: e.target.value })} className="mt-1 w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs">
                <option value="">Unassigned</option>
                {wards.map((w) => <option key={w.id} value={w.id}>{w.code} — {w.name}</option>)}
              </select>
            </div>
            <label className="flex items-center gap-2 text-xs text-slate-700">
              <input type="checkbox" checked={profileForm.is_public_on_leaderboard} onChange={(e) => setProfileForm({ ...profileForm, is_public_on_leaderboard: e.target.checked })} />
              Show my display name publicly on leaderboards
            </label>
            <button type="submit" className="rounded-md bg-emerald-700 px-4 py-2 text-xs font-medium text-white hover:bg-emerald-800">Save Preferences</button>
          </form>
        </Card>
      )}
    </div>
  );
}
