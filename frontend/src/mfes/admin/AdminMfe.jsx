import { useCallback, useEffect, useState } from "react";
import { AlertTriangle, Award, Building2, Camera, CheckCircle2, ClipboardList, Copy, Gift, Truck, Users } from "lucide-react";
import { apiClient, extractErrorMessage } from "../../api/client";
import { SvgBarChart } from "../../components/SvgBarChart";
import { Card, CardHeader, SkeletonList, StatTile, StatusBadge } from "../../components/UI";
import { WardGeoMap } from "../../components/WardGeoMap";
import { ReportLocationMap } from "../../components/ReportLocationMap";

export default function AdminMfe({ tab, user }) {
  const [loading, setLoading] = useState(true);
  const [banner, setBanner] = useState({ type: "", text: "" });
  const [data, setData] = useState(null);
  const [auditLogs, setAuditLogs] = useState([]);
  const [announceForm, setAnnounceForm] = useState({ title: "", message: "", ward_id: "" });
  const [giftForm, setGiftForm] = useState({ name: "", slug: "", description: "", category: "Eco Goods", points_required: 50, stock_quantity: 25 });
  const [empForm, setEmpForm] = useState({ username: "", email: "", password: "", first_name: "", last_name: "", municipal_role: "WARD_OFFICER", ward: "", department: "" });
  const [inviteForm, setInviteForm] = useState({ email: "", municipal_role: "WARD_OFFICER", ward: "", department: "" });
  const [staffInvite, setStaffInvite] = useState(null);
  const [policyForm, setPolicyForm] = useState(null);
  const [resolvePinModal, setResolvePinModal] = useState(null);
  const [resolveNote, setResolveNote] = useState("Field repair completed and verified safe.");
  const [resolvePhoto, setResolvePhoto] = useState(null);

  const isAdmin = ["SUPER_ADMIN", "MUNICIPAL_ADMIN"].includes(user?.municipal_role);

  const loadAdminBootstrap = useCallback(async () => {
    try {
      const res = await apiClient.get("/bff/admin/bootstrap/");
      setData(res.data);
      setPolicyForm(res.data.policy);
      if (["SUPER_ADMIN", "MUNICIPAL_ADMIN"].includes(user?.municipal_role)) {
        apiClient.get("/auth/audit-logs/").then((r) => setAuditLogs(r.data.data || [])).catch(() => {});
      }
    } catch (err) {
      setBanner({ type: "error", text: extractErrorMessage(err, "Failed to load Municipal Admin portal.") });
    } finally {
      setLoading(false);
    }
  }, [user?.municipal_role]);

  useEffect(() => {
    loadAdminBootstrap();
  }, [loadAdminBootstrap]);

  const handleReviewSnap = async (snapId, action) => {
    const note = action === "REJECT" ? window.prompt("Reason for rejection:", "Image unclear or duplicate") : "Verified by municipal officer";
    if (action === "REJECT" && note === null) return;
    try {
      await apiClient.post(`/contributions/snaps/${snapId}/review/`, { action, review_notes: note });
      setBanner({ type: "success", text: `Snap ${action.toLowerCase()} processed.` });
      loadAdminBootstrap();
    } catch (err) {
      setBanner({ type: "error", text: extractErrorMessage(err) });
    }
  };

  const handleComplaintStatus = async (cmpId, nextStatus) => {
    try {
      await apiClient.post(`/complaints/${cmpId}/status/`, { status: nextStatus, note: `Updated to ${nextStatus}` });
      setBanner({ type: "success", text: `Complaint marked ${nextStatus}.` });
      loadAdminBootstrap();
    } catch (err) {
      setBanner({ type: "error", text: extractErrorMessage(err) });
    }
  };

  const handleRedemptionDecision = async (rdmId, decision) => {
    try {
      await apiClient.post(`/rewards/redemptions/${rdmId}/decision/`, { decision });
      setBanner({ type: "success", text: `Redemption ${decision.toLowerCase()} saved.` });
      loadAdminBootstrap();
    } catch (err) {
      setBanner({ type: "error", text: extractErrorMessage(err) });
    }
  };

  const handleCreateGift = async (e) => {
    e.preventDefault();
    try {
      await apiClient.post("/rewards/gifts/", giftForm);
      setBanner({ type: "success", text: "Gift item created." });
      setGiftForm({ name: "", slug: "", description: "", category: "Eco Goods", points_required: 50, stock_quantity: 25 });
      loadAdminBootstrap();
    } catch (err) {
      setBanner({ type: "error", text: extractErrorMessage(err) });
    }
  };

  const handleCreateEmployee = async (e) => {
    e.preventDefault();
    try {
      await apiClient.post("/auth/employees/", {
        ...empForm,
        ward: empForm.ward ? Number(empForm.ward) : null,
        department: empForm.department ? Number(empForm.department) : null,
      });
      setBanner({ type: "success", text: "Municipal employee account created." });
      setEmpForm({ username: "", email: "", password: "", first_name: "", last_name: "", municipal_role: "WARD_OFFICER", ward: "", department: "" });
      loadAdminBootstrap();
    } catch (err) {
      setBanner({ type: "error", text: extractErrorMessage(err) });
    }
  };

  const handleCreateStaffInvite = async (e) => {
    e.preventDefault();
    try {
      const res = await apiClient.post("/auth/employee-invitations/", {
        ...inviteForm,
        ward: inviteForm.ward ? Number(inviteForm.ward) : null,
        department: inviteForm.department ? Number(inviteForm.department) : null,
      });
      setStaffInvite(res.data);
      setBanner({ type: "success", text: `Invitation created for ${res.data.email}.` });
      setInviteForm({ email: "", municipal_role: "WARD_OFFICER", ward: "", department: "" });
    } catch (err) {
      setBanner({ type: "error", text: extractErrorMessage(err) });
    }
  };

  const handleStaffApproval = async (employeeId, action) => {
    try {
      await apiClient.post(`/auth/employees/${employeeId}/approval/`, { action });
      setBanner({
        type: "success",
        text: action === "approve" ? "Municipal staff access approved." : "Staff registration rejected.",
      });
      loadAdminBootstrap();
    } catch (err) {
      setBanner({ type: "error", text: extractErrorMessage(err) });
    }
  };

  const handleSavePolicy = async (e) => {
    e.preventDefault();
    try {
      await apiClient.put("/rewards/policy/", policyForm);
      setBanner({ type: "success", text: "Reward & scratch card policy updated." });
      loadAdminBootstrap();
    } catch (err) {
      setBanner({ type: "error", text: extractErrorMessage(err) });
    }
  };

  const handleAnnounce = async (e) => {
    e.preventDefault();
    try {
      await apiClient.post("/notifications/announce/", {
        ...announceForm,
        ward_id: announceForm.ward_id ? Number(announceForm.ward_id) : null,
      });
      setBanner({ type: "success", text: "Municipal announcement queued via Celery." });
      setAnnounceForm({ title: "", message: "", ward_id: "" });
    } catch (err) {
      setBanner({ type: "error", text: extractErrorMessage(err) });
    }
  };

  const handleDispatchPin = async (pinId, vanName) => {
    if (!vanName) return;
    try {
      await apiClient.post(`/contributions/pins/${pinId}/dispatch/`, { assigned_van: vanName });
      setBanner({ type: "success", text: `${vanName} dispatched and subscribers notified.` });
      loadAdminBootstrap();
    } catch (err) {
      setBanner({ type: "error", text: extractErrorMessage(err) });
    }
  };

  const handleResolvePin = async (e) => {
    e.preventDefault();
    if (!resolvePinModal) return;
    const fd = new FormData();
    fd.append("resolution_note", resolveNote);
    if (resolvePhoto) fd.append("after_photo", resolvePhoto);
    try {
      await apiClient.post(`/contributions/pins/${resolvePinModal.id}/resolve/`, fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setBanner({ type: "success", text: `Before/After proof published for ${resolvePinModal.pin_code}!` });
      setResolvePinModal(null);
      setResolvePhoto(null);
      loadAdminBootstrap();
    } catch (err) {
      setBanner({ type: "error", text: extractErrorMessage(err) });
    }
  };

  if (loading) return <SkeletonList count={5} />;
  if (!data) return null;

  const { kpis, complaints, snaps, masterPins = [], wards, departments, gifts, redemptions, employees, citizens, operationalAlerts } = data;

  return (
    <div className="space-y-6" data-mfe="mfe-admin">
      {banner.text && (
        <div
          role="status"
          className={`rounded-md border px-4 py-2.5 text-xs font-medium ${
            banner.type === "error" ? "border-rose-200 bg-rose-50 text-rose-800" : "border-emerald-200 bg-emerald-50 text-emerald-800"
          }`}
        >
          {banner.text}
        </div>
      )}

      {tab === "overview" && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatTile label="Registered Citizens" value={kpis.totalCitizens} hint={`${kpis.activeEmployees} active staff`} Icon={Users} />
            <StatTile label="Complaints Pending / Total" value={`${kpis.pendingComplaints} / ${kpis.complaintsReceived}`} hint={`${kpis.resolvedComplaints} resolved`} Icon={ClipboardList} accent="text-sky-700 bg-sky-50" />
            <StatTile label="Pending Snap Reviews" value={kpis.pendingSnapVerification} hint={`${kpis.approvedContributions} approved`} Icon={Camera} accent="text-amber-700 bg-amber-50" />
            <StatTile label="Points Distributed" value={kpis.totalRewardPointsDistributed} hint={`${kpis.scratchCardsGenerated} cards · ${kpis.rewardsRedeemed} gifts`} Icon={Award} />
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader title="Ward-Wise Engagement Analytics" subtitle="Approved Snaps vs Total Complaints (SVG Chart)" />
              <div className="p-4">
                <SvgBarChart items={kpis.wardAnalytics} labelKey="name" valueKey="approved_snaps_count" secondaryKey="complaints_count" />
              </div>
            </Card>

            <Card>
              <CardHeader title="Municipal Infrastructure &amp; Alertmanager" subtitle="Technical operational alerts (isolated from citizens)" />
              <div className="divide-y divide-slate-100">
                {operationalAlerts.slice(0, 5).map((a) => (
                  <div key={a.id} className="flex items-center justify-between px-4 py-2.5 text-xs">
                    <div className="flex items-center gap-2">
                      <AlertTriangle className="h-4 w-4 text-amber-600" aria-hidden="true" />
                      <div>
                        <p className="font-semibold text-slate-900">{a.alertName}</p>
                        <p className="text-[11px] text-slate-500">{a.service} · {a.summary}</p>
                      </div>
                    </div>
                    <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-medium uppercase text-slate-700">{a.severity}</span>
                  </div>
                ))}
                {!operationalAlerts.length && (
                  <div className="flex items-center gap-2 p-4 text-xs text-emerald-700">
                    <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                    All monitored services nominal. Grafana available on port 3001.
                  </div>
                )}
              </div>
            </Card>
          </div>
        </div>
      )}

      {tab === "dispatch" && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            <Card className="p-4 lg:col-span-7">
              <CardHeader title="Live Ward Priority &amp; 50m Geo-Cluster Map" subtitle="Flooded roads &amp; exposed wires ranked highest" />
              <div className="pt-3">
                <WardGeoMap pins={masterPins} />
              </div>
            </Card>
            <Card className="lg:col-span-5">
              <CardHeader title="Priority Dispatch Queue" subtitle="Assign repair vans &amp; upload Before/After proof" />
              <div className="max-h-96 divide-y divide-slate-100 overflow-y-auto">
                {masterPins.map((pin) => (
                  <div key={pin.id} className="space-y-2 p-3.5 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono font-bold text-slate-900">{pin.pin_code} · {pin.categoryName}</span>
                      <StatusBadge status={pin.status} />
                    </div>
                    <p className="text-slate-600">{pin.landmark} ({pin.report_count} merged reports · Score {pin.priority_score})</p>
                    {pin.status !== "RESOLVED" && (
                      <div className="flex flex-wrap gap-2">
                        <select
                          aria-label={`Assign van to ${pin.pin_code}`}
                          value={pin.assigned_van || ""}
                          onChange={(e) => handleDispatchPin(pin.id, e.target.value)}
                          className="flex-1 rounded border border-slate-300 bg-white px-2 py-1 text-[11px]"
                        >
                          <option value="">Assign Repair Van...</option>
                          <option value="Van-01 (Drain & Pump)">Van-01 (Drain &amp; Pump)</option>
                          <option value="Van-02 (Electrical)">Van-02 (Electrical)</option>
                          <option value="Van-03 (Road Patch)">Van-03 (Road Patch)</option>
                        </select>
                        <button
                          type="button"
                          onClick={() => setResolvePinModal(pin)}
                          className="inline-flex items-center gap-1 rounded bg-emerald-700 px-2.5 py-1 text-[11px] font-medium text-white hover:bg-emerald-800"
                        >
                          <Truck className="h-3 w-3" aria-hidden="true" />
                          Upload Fix
                        </button>
                      </div>
                    )}
                  </div>
                ))}
                {!masterPins.length && <p className="p-6 text-center text-xs text-slate-500">No active geo-clustered pins.</p>}
              </div>
            </Card>
          </div>
        </div>
      )}

      {resolvePinModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <Card className="w-full max-w-md p-5">
            <h3 className="text-sm font-semibold text-slate-900">Upload After-Repair Proof ({resolvePinModal.pin_code})</h3>
            <form onSubmit={handleResolvePin} className="mt-3 space-y-3">
              <input
                required
                value={resolveNote}
                onChange={(e) => setResolveNote(e.target.value)}
                className="w-full rounded border border-slate-300 px-3 py-1.5 text-xs"
                placeholder="Resolution summary"
              />
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp"
                onChange={(e) => setResolvePhoto(e.target.files?.[0] || null)}
                className="block w-full text-xs text-slate-600"
              />
              <div className="flex justify-end gap-2">
                <button type="button" onClick={() => setResolvePinModal(null)} className="rounded border border-slate-300 px-3 py-1.5 text-xs">Cancel</button>
                <button type="submit" className="rounded bg-emerald-700 px-3 py-1.5 text-xs font-medium text-white">Publish Proof &amp; Resolve</button>
              </div>
            </form>
          </Card>
        </div>
      )}

      {tab === "snaps" && (
        <Card>
          <CardHeader title="Snap Verification Queue" subtitle="Approve verified civic contributions to credit points" />
          <div className="divide-y divide-slate-100">
            {snaps.map((s) => (
              <div key={s.id} className="flex flex-wrap items-center justify-between gap-4 p-4">
                <div className="flex items-center gap-3">
                  {s.image && <img src={s.image} alt={s.title} className="h-16 w-16 rounded-md border border-slate-200 object-cover" />}
                  <div className="min-w-[220px] flex-1">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-[11px] text-slate-500">{s.reference_code}</span>
                      <StatusBadge status={s.status} />
                      {s.is_flagged_suspicious && (
                        <span className="rounded bg-rose-100 px-1.5 py-0.5 text-[10px] font-semibold text-rose-800">
                          Flagged: {s.suspicious_reason}
                        </span>
                      )}
                    </div>
                    <p className="mt-0.5 text-xs font-semibold text-slate-900">{s.title}</p>
                    <p className="text-[11px] text-slate-500">By {s.citizenName} · {s.categoryName} · {s.wardName} · {s.location_text}</p>
                  </div>
                </div>
                {(s.status === "PENDING" || s.status === "UNDER_REVIEW") && (
                  <div className="flex gap-2">
                    <button type="button" onClick={() => handleReviewSnap(s.id, "APPROVE")} className="rounded-md bg-emerald-700 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-800">
                      Approve &amp; Reward
                    </button>
                    <button type="button" onClick={() => handleReviewSnap(s.id, "REJECT")} className="rounded-md border border-rose-300 px-3 py-1.5 text-xs font-medium text-rose-700 hover:bg-rose-50">
                      Reject
                    </button>
                  </div>
                )}
              </div>
            ))}
            {!snaps.length && <p className="p-6 text-center text-xs text-slate-500">No snaps in your assigned scope.</p>}
          </div>
        </Card>
      )}

      {tab === "complaints" && (
        <Card>
          <CardHeader title="Complaint Management" subtitle="Scoped to your municipal role, department, and ward" />
          <div className="divide-y divide-slate-100">
            {complaints.map((c) => (
              <div key={c.id} className="flex flex-wrap items-center justify-between gap-3 p-4">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-[11px] text-slate-500">{c.reference_code}</span>
                    <StatusBadge status={c.status} />
                  </div>
                  <p className="mt-1 text-xs font-semibold text-slate-900">{c.title}</p>
                  <p className="text-[11px] text-slate-500">{c.wardName} · {c.location_text} · Priority: {c.priority}</p>
                  {c.latitude != null && c.longitude != null && (
                    <div className="mt-2 max-w-xl">
                      <ReportLocationMap latitude={c.latitude} longitude={c.longitude} label={`Complaint ${c.reference_code}`} />
                    </div>
                  )}
                </div>
                <div className="flex gap-1.5">
                  <button type="button" onClick={() => handleComplaintStatus(c.id, "IN_PROGRESS")} className="rounded border border-slate-300 px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-50">
                    In Progress
                  </button>
                  <button type="button" onClick={() => handleComplaintStatus(c.id, "RESOLVED")} className="rounded bg-emerald-700 px-2.5 py-1 text-[11px] font-medium text-white hover:bg-emerald-800">
                    Resolve
                  </button>
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

      {tab === "rewards" && isAdmin && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader title="Reward &amp; Scratch Card Policy" />
            {policyForm && (
              <form onSubmit={handleSavePolicy} className="space-y-3 p-4">
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-[11px] font-medium text-slate-600">Points per Scratch Card</label>
                    <input type="number" value={policyForm.points_per_scratch_card} onChange={(e) => setPolicyForm({ ...policyForm, points_per_scratch_card: Number(e.target.value) })} className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs" />
                  </div>
                  <div>
                    <label className="block text-[11px] font-medium text-slate-600">Bonus Threshold Points</label>
                    <input type="number" value={policyForm.bonus_threshold_points} onChange={(e) => setPolicyForm({ ...policyForm, bonus_threshold_points: Number(e.target.value) })} className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs" />
                  </div>
                  <div>
                    <label className="block text-[11px] font-medium text-slate-600">Daily Citizen Max Points</label>
                    <input type="number" value={policyForm.max_daily_points_per_citizen} onChange={(e) => setPolicyForm({ ...policyForm, max_daily_points_per_citizen: Number(e.target.value) })} className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs" />
                  </div>
                  <div>
                    <label className="block text-[11px] font-medium text-slate-600">Card Expiry (Days)</label>
                    <input type="number" value={policyForm.scratch_card_expiry_days} onChange={(e) => setPolicyForm({ ...policyForm, scratch_card_expiry_days: Number(e.target.value) })} className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs" />
                  </div>
                </div>
                <button type="submit" className="rounded-md bg-emerald-700 px-4 py-2 text-xs font-medium text-white hover:bg-emerald-800">
                  Save Reward Policy
                </button>
              </form>
            )}
          </Card>

          <Card>
            <CardHeader title="Add Gift Inventory Item" />
            <form onSubmit={handleCreateGift} className="space-y-2.5 p-4">
              <div className="grid grid-cols-2 gap-2">
                <input required placeholder="Gift name" value={giftForm.name} onChange={(e) => setGiftForm({ ...giftForm, name: e.target.value })} className="rounded border border-slate-300 px-2.5 py-1.5 text-xs" />
                <input required placeholder="Slug (unique)" value={giftForm.slug} onChange={(e) => setGiftForm({ ...giftForm, slug: e.target.value })} className="rounded border border-slate-300 px-2.5 py-1.5 text-xs" />
              </div>
              <input required placeholder="Description" value={giftForm.description} onChange={(e) => setGiftForm({ ...giftForm, description: e.target.value })} className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs" />
              <div className="grid grid-cols-3 gap-2">
                <input type="number" required placeholder="Points" value={giftForm.points_required} onChange={(e) => setGiftForm({ ...giftForm, points_required: Number(e.target.value) })} className="rounded border border-slate-300 px-2.5 py-1.5 text-xs" />
                <input type="number" required placeholder="Stock" value={giftForm.stock_quantity} onChange={(e) => setGiftForm({ ...giftForm, stock_quantity: Number(e.target.value) })} className="rounded border border-slate-300 px-2.5 py-1.5 text-xs" />
                <input placeholder="Category" value={giftForm.category} onChange={(e) => setGiftForm({ ...giftForm, category: e.target.value })} className="rounded border border-slate-300 px-2.5 py-1.5 text-xs" />
              </div>
              <button type="submit" className="rounded-md bg-slate-900 px-4 py-2 text-xs font-medium text-white hover:bg-slate-800">
                Add Gift Item
              </button>
            </form>
          </Card>

          <Card className="lg:col-span-2">
            <CardHeader title="Gift Redemptions Fulfillment" subtitle={`${gifts.length} catalog items · ${kpis.availableGiftInventory} units total`} />
            <div className="divide-y divide-slate-100">
              {redemptions.map((r) => (
                <div key={r.id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 text-xs">
                  <div>
                    <p className="font-semibold text-slate-900">{r.giftName} — {r.citizenName}</p>
                    <p className="text-[11px] text-slate-500">{r.reference_code} · {r.points_spent} pts</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={r.status} />
                    {r.status !== "DISTRIBUTED" && r.status !== "REJECTED" && (
                      <>
                        <button type="button" onClick={() => handleRedemptionDecision(r.id, "DISTRIBUTE")} className="rounded bg-emerald-700 px-2.5 py-1 text-[11px] font-medium text-white">Mark Distributed</button>
                        <button type="button" onClick={() => handleRedemptionDecision(r.id, "REJECT")} className="rounded border border-rose-300 px-2.5 py-1 text-[11px] font-medium text-rose-700">Reject &amp; Refund</button>
                      </>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </Card>
        </div>
      )}

      {tab === "org" && isAdmin && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader title="Invite Municipal Personnel" subtitle="One-time, email-bound invitation · expires in 7 days" />
            <p className="px-4 pt-3 text-xs leading-relaxed text-slate-500">
              Invitations assign the role and service area. Staff must verify their email and wait for your approval before signing in.
            </p>
            <form onSubmit={handleCreateStaffInvite} className="space-y-2.5 p-4">
              <input required type="email" placeholder="Municipal email address" value={inviteForm.email} onChange={(e) => setInviteForm({ ...inviteForm, email: e.target.value })} className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs" />
              <select value={inviteForm.municipal_role} onChange={(e) => setInviteForm({ ...inviteForm, municipal_role: e.target.value })} className="w-full rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs">
                <option value="MUNICIPAL_ADMIN">Municipal Administrator</option>
                <option value="DEPARTMENT_OFFICER">Department Officer</option>
                <option value="WARD_OFFICER">Ward Officer</option>
                <option value="FIELD_WORKER">Field Worker</option>
                <option value="DATA_ENTRY_OPERATOR">Data Entry Operator</option>
              </select>
              <div className="grid grid-cols-2 gap-2">
                <select value={inviteForm.ward} onChange={(e) => setInviteForm({ ...inviteForm, ward: e.target.value })} className="rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs">
                  <option value="">All Wards</option>
                  {wards.map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}
                </select>
                <select value={inviteForm.department} onChange={(e) => setInviteForm({ ...inviteForm, department: e.target.value })} className="rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs">
                  <option value="">All Departments</option>
                  {departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
                </select>
              </div>
              <button type="submit" className="rounded-md bg-emerald-700 px-4 py-2 text-xs font-medium text-white hover:bg-emerald-800">Create Staff Invitation</button>
            </form>
            {staffInvite && (
              <div className="mx-4 mb-4 rounded-md border border-emerald-200 bg-emerald-50 p-3">
                <p className="text-xs font-semibold text-emerald-900">Share this code with {staffInvite.email}</p>
                <div className="mt-2 flex items-center gap-2">
                  <code className="min-w-0 flex-1 select-all break-all rounded bg-white px-2 py-2 text-xs text-slate-800">{staffInvite.invitation_code}</code>
                  <button
                    type="button"
                    aria-label="Copy invitation code"
                    onClick={async () => {
                      try {
                        await navigator.clipboard.writeText(staffInvite.invitation_code);
                        setBanner({ type: "success", text: "Invitation code copied." });
                      } catch {
                        setBanner({ type: "error", text: "Could not copy the code. Select and copy it manually." });
                      }
                    }}
                    className="rounded border border-emerald-300 bg-white p-2 text-emerald-800"
                  >
                    <Copy className="h-4 w-4" aria-hidden="true" />
                  </button>
                </div>
                <p className="mt-2 text-[11px] text-emerald-800">Expires {new Date(staffInvite.expires_at).toLocaleString()} · valid once for this email only.</p>
              </div>
            )}
          </Card>

          <Card>
            <CardHeader title="Register Municipal Personnel" subtitle="Administrator-managed role, department &amp; ward assignment" />
            <p className="px-4 pt-3 text-xs leading-relaxed text-slate-500">
              Create staff access for verified municipal personnel. Choose the role and service area that match their responsibilities.
            </p>
            <form onSubmit={handleCreateEmployee} className="space-y-2.5 p-4">
              <div className="grid grid-cols-2 gap-2">
                <input required placeholder="Username" value={empForm.username} onChange={(e) => setEmpForm({ ...empForm, username: e.target.value })} className="rounded border border-slate-300 px-2.5 py-1.5 text-xs" />
                <input required type="email" placeholder="Email" value={empForm.email} onChange={(e) => setEmpForm({ ...empForm, email: e.target.value })} className="rounded border border-slate-300 px-2.5 py-1.5 text-xs" />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <input required placeholder="First name" value={empForm.first_name} onChange={(e) => setEmpForm({ ...empForm, first_name: e.target.value })} className="rounded border border-slate-300 px-2.5 py-1.5 text-xs" />
                <input required placeholder="Last name" value={empForm.last_name} onChange={(e) => setEmpForm({ ...empForm, last_name: e.target.value })} className="rounded border border-slate-300 px-2.5 py-1.5 text-xs" />
              </div>
              <select value={empForm.municipal_role} onChange={(e) => setEmpForm({ ...empForm, municipal_role: e.target.value })} className="w-full rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs">
                <option value="MUNICIPAL_ADMIN">Municipal Administrator</option>
                <option value="DEPARTMENT_OFFICER">Department Officer</option>
                <option value="WARD_OFFICER">Ward Officer</option>
                <option value="FIELD_WORKER">Field Worker</option>
                <option value="DATA_ENTRY_OPERATOR">Data Entry Operator</option>
              </select>
              <div className="grid grid-cols-2 gap-2">
                <select value={empForm.ward} onChange={(e) => setEmpForm({ ...empForm, ward: e.target.value })} className="rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs">
                  <option value="">All Wards</option>
                  {wards.map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}
                </select>
                <select value={empForm.department} onChange={(e) => setEmpForm({ ...empForm, department: e.target.value })} className="rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs">
                  <option value="">All Departments</option>
                  {departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
                </select>
              </div>
              <input required type="password" minLength={8} placeholder="Initial password (min 8 chars)" value={empForm.password} onChange={(e) => setEmpForm({ ...empForm, password: e.target.value })} className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs" />
              <button type="submit" className="rounded-md bg-emerald-700 px-4 py-2 text-xs font-medium text-white hover:bg-emerald-800">Register Personnel</button>
            </form>
          </Card>

          <Card>
            <CardHeader title="Broadcast Municipal Announcement" subtitle="Dispatched via Celery + WebSockets" />
            <form onSubmit={handleAnnounce} className="space-y-2.5 p-4">
              <input required placeholder="Announcement title" value={announceForm.title} onChange={(e) => setAnnounceForm({ ...announceForm, title: e.target.value })} className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs" />
              <select value={announceForm.ward_id} onChange={(e) => setAnnounceForm({ ...announceForm, ward_id: e.target.value })} className="w-full rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs">
                <option value="">All Wards</option>
                {wards.map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}
              </select>
              <textarea required rows={3} placeholder="Message to citizens" value={announceForm.message} onChange={(e) => setAnnounceForm({ ...announceForm, message: e.target.value })} className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs" />
              <button type="submit" className="rounded-md bg-slate-900 px-4 py-2 text-xs font-medium text-white hover:bg-slate-800">Send Announcement</button>
            </form>
          </Card>

          <Card>
            <CardHeader title={`Municipal Personnel (${employees.length})`} />
            <div className="divide-y divide-slate-100">
              {employees.map((e) => (
                <div key={e.id} className="flex items-center justify-between px-4 py-2.5 text-xs">
                  <div>
                    <p className="font-semibold text-slate-900">{e.username} ({e.municipal_role.replaceAll("_", " ")})</p>
                    <p className="text-[11px] text-slate-500">{e.email} · {e.wardName || "City-wide"} · {e.departmentName || "All Depts"}</p>
                  </div>
                  <div className="flex flex-col items-end gap-1">
                    <span className={`rounded px-2 py-0.5 text-[11px] ${
                      e.staff_approval_status === "PENDING"
                        ? "bg-amber-100 text-amber-800"
                        : e.staff_approval_status === "REJECTED" || e.is_suspended || !e.is_active
                          ? "bg-rose-100 text-rose-700"
                          : "bg-emerald-50 text-emerald-700"
                    }`}>
                      {e.staff_approval_status === "PENDING"
                        ? "Pending approval"
                        : e.staff_approval_status === "REJECTED"
                          ? "Rejected"
                          : e.is_suspended
                            ? "Suspended"
                            : !e.is_active
                              ? "Inactive"
                            : "Active"}
                    </span>
                    {e.staff_approval_status === "PENDING" && (
                      <div className="flex gap-1">
                        <button
                          type="button"
                          disabled={!e.is_verified}
                          onClick={() => handleStaffApproval(e.id, "approve")}
                          className="rounded bg-emerald-700 px-2 py-1 text-[10px] font-medium text-white disabled:cursor-not-allowed disabled:opacity-40"
                        >
                          {e.is_verified ? "Approve" : "Verify email first"}
                        </button>
                        <button
                          type="button"
                          onClick={() => handleStaffApproval(e.id, "reject")}
                          className="rounded border border-rose-200 px-2 py-1 text-[10px] font-medium text-rose-700"
                        >
                          Reject
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </Card>

          <Card>
            <CardHeader title={`Audit Trail (MongoDB) & Citizens (${citizens.length})`} />
            <div className="divide-y divide-slate-100">
              {auditLogs.slice(0, 6).map((log, i) => (
                <div key={i} className="px-4 py-2 text-xs">
                  <p className="font-medium text-slate-800">{log.action} · {log.actor_role}</p>
                  <p className="text-[11px] text-slate-400">Target #{log.target} · {new Date(log.created_at).toLocaleString()}</p>
                </div>
              ))}
              {!auditLogs.length && <p className="p-4 text-xs text-slate-500">No audit entries recorded yet.</p>}
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
