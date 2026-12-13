import { AlertTriangle, CheckCircle2, Clock, Info, XCircle } from "lucide-react";

export function Card({ children, className = "" }) {
  return (
    <div className={`rounded-lg border border-slate-200 bg-white ${className}`}>
      {children}
    </div>
  );
}

export function CardHeader({ title, subtitle, action }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-4 py-3">
      <div>
        <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
        {subtitle && <p className="text-xs text-slate-500">{subtitle}</p>}
      </div>
      {action}
    </div>
  );
}

const STATUS_MAP = {
  PENDING: { cls: "bg-amber-50 text-amber-800 border-amber-200", Icon: Clock, label: "Pending" },
  UNDER_REVIEW: { cls: "bg-sky-50 text-sky-800 border-sky-200", Icon: Info, label: "Under Review" },
  SUBMITTED: { cls: "bg-amber-50 text-amber-800 border-amber-200", Icon: Clock, label: "Submitted" },
  ASSIGNED: { cls: "bg-sky-50 text-sky-800 border-sky-200", Icon: Info, label: "Assigned" },
  IN_PROGRESS: { cls: "bg-indigo-50 text-indigo-800 border-indigo-200", Icon: Clock, label: "In Progress" },
  APPROVED: { cls: "bg-emerald-50 text-emerald-800 border-emerald-200", Icon: CheckCircle2, label: "Approved" },
  REWARDED: { cls: "bg-emerald-50 text-emerald-800 border-emerald-200", Icon: CheckCircle2, label: "Rewarded" },
  RESOLVED: { cls: "bg-emerald-50 text-emerald-800 border-emerald-200", Icon: CheckCircle2, label: "Resolved" },
  CONFIRMED: { cls: "bg-emerald-50 text-emerald-800 border-emerald-200", Icon: CheckCircle2, label: "Confirmed" },
  DISTRIBUTED: { cls: "bg-teal-50 text-teal-800 border-teal-200", Icon: CheckCircle2, label: "Distributed" },
  PENDING_APPROVAL: { cls: "bg-amber-50 text-amber-800 border-amber-200", Icon: Clock, label: "Pending Approval" },
  REJECTED: { cls: "bg-rose-50 text-rose-800 border-rose-200", Icon: XCircle, label: "Rejected" },
  UNSCRATCHED: { cls: "bg-amber-50 text-amber-800 border-amber-200", Icon: Clock, label: "Ready to Scratch" },
  REVEALED: { cls: "bg-sky-50 text-sky-800 border-sky-200", Icon: Info, label: "Revealed" },
  CLAIMED: { cls: "bg-emerald-50 text-emerald-800 border-emerald-200", Icon: CheckCircle2, label: "Claimed" },
  EXPIRED: { cls: "bg-slate-100 text-slate-600 border-slate-200", Icon: AlertTriangle, label: "Expired" },
};

export function StatusBadge({ status }) {
  const cfg = STATUS_MAP[status] || { cls: "bg-slate-100 text-slate-700 border-slate-200", Icon: Info, label: status };
  const Icon = cfg.Icon;
  return (
    <span className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-xs font-medium ${cfg.cls}`}>
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{cfg.label}</span>
    </span>
  );
}

export function StatTile({ label, value, hint, Icon, accent = "text-emerald-700 bg-emerald-50" }) {
  return (
    <Card className="p-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-medium text-slate-500">{label}</p>
          <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900">{value}</p>
          {hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
        </div>
        {Icon && (
          <div className={`rounded-md p-2 ${accent}`}>
            <Icon className="h-5 w-5" aria-hidden="true" />
          </div>
        )}
      </div>
    </Card>
  );
}

export function EmptyState({ title, description, action }) {
  return (
    <div role="status" className="rounded-lg border border-dashed border-slate-300 bg-white px-6 py-10 text-center">
      <h4 className="text-sm font-semibold text-slate-900">{title}</h4>
      <p className="mt-1 text-xs text-slate-500">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function SkeletonList({ count = 3 }) {
  return (
    <div className="space-y-3" role="status" aria-busy="true" aria-label="Loading">
      {Array.from({ length: count }).map((_, i) => (
        <div key={i} className="h-16 animate-pulse rounded-lg border border-slate-200 bg-slate-100" />
      ))}
    </div>
  );
}
