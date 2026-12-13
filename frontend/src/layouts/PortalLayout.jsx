import { useState } from "react";
import { Bell, LogOut, Menu, ShieldCheck, X } from "lucide-react";

export function PortalLayout({
  title,
  user,
  navItems,
  activeTab,
  onSelectTab,
  unreadCount = 0,
  wsConnected = false,
  onOpenNotifications,
  onLogout,
  children,
}) {
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-md focus:bg-slate-900 focus:px-3 focus:py-2 focus:text-xs focus:text-white"
      >
        Skip to main content
      </a>

      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white">
        <div className="mx-auto flex h-14 max-w-7xl items-center justify-between px-4 sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              aria-label="Toggle navigation menu"
              onClick={() => setMobileOpen((v) => !v)}
              className="rounded-md border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-100 lg:hidden"
            >
              {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
            <div className="flex items-center gap-2">
              <div className="flex h-8 w-8 items-center justify-center rounded-md bg-emerald-700 text-white">
                <ShieldCheck className="h-4 w-4" aria-hidden="true" />
              </div>
              <div>
                <span className="text-sm font-semibold tracking-tight text-slate-900">CivicPulse</span>
                <span className="ml-2 hidden rounded bg-slate-100 px-1.5 py-0.5 text-[11px] font-medium text-slate-600 sm:inline">
                  {title}
                </span>
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2 sm:gap-3">
            <button
              type="button"
              onClick={onOpenNotifications}
              aria-label={`Notifications (${unreadCount} unread)`}
              className="relative inline-flex items-center gap-1.5 rounded-md border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <Bell className="h-4 w-4 text-slate-600" aria-hidden="true" />
              <span
                title={wsConnected ? "Live WebSocket connected" : "Connecting"}
                className={`h-2 w-2 rounded-full ${wsConnected ? "bg-emerald-500" : "bg-amber-400"}`}
              />
              {unreadCount > 0 && (
                <span className="rounded-full bg-emerald-700 px-1.5 py-0.2 text-[11px] font-semibold text-white">
                  {unreadCount}
                </span>
              )}
            </button>

            <div className="hidden text-right sm:block">
              <p className="text-xs font-medium text-slate-900">{user?.display_name || user?.username}</p>
              <p className="text-[11px] text-slate-500">
                {user?.user_category === "MUNICIPAL" ? user?.municipal_role?.replaceAll("_", " ") : user?.wardName || "Citizen"}
              </p>
            </div>

            <button
              type="button"
              onClick={onLogout}
              aria-label="Sign out"
              className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
            >
              <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
              <span className="hidden sm:inline">Sign out</span>
            </button>
          </div>
        </div>
      </header>

      <div className="mx-auto flex max-w-7xl gap-6 px-4 py-6 sm:px-6">
        <aside
          className={`${
            mobileOpen ? "fixed inset-y-14 left-0 z-40 block w-64 border-r border-slate-200 bg-white p-4 shadow-lg" : "hidden"
          } lg:block lg:w-56 lg:shrink-0`}
        >
          <nav aria-label="Portal navigation" className="space-y-1">
            {navItems.map((item) => {
              const Icon = item.Icon;
              const active = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => {
                    onSelectTab(item.id);
                    setMobileOpen(false);
                  }}
                  className={`flex w-full items-center justify-between rounded-md px-3 py-2 text-left text-xs font-medium transition-colors ${
                    active
                      ? "bg-emerald-700 text-white"
                      : "text-slate-700 hover:bg-slate-100"
                  }`}
                >
                  <span className="flex items-center gap-2.5">
                    <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                    <span>{item.label}</span>
                  </span>
                  {item.badge > 0 && (
                    <span
                      className={`rounded-full px-1.5 py-0.5 text-[10px] font-semibold ${
                        active ? "bg-white/20 text-white" : "bg-amber-100 text-amber-800"
                      }`}
                    >
                      {item.badge}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>
        </aside>

        <main id="main-content" className="min-w-0 flex-1 space-y-6">
          {children}
        </main>
      </div>
    </div>
  );
}
