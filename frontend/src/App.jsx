import { useState } from "react";
import {
  Bell,
  Building2,
  Camera,
  CheckCircle2,
  ClipboardList,
  Gift,
  LayoutDashboard,
  Sparkles,
  Trophy,
  Truck,
  UserCheck,
} from "lucide-react";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { AuthPage } from "./features/auth/AuthPage";
import { SplashScreen } from "./features/auth/SplashScreen";
import { useNotifications } from "./hooks/useNotifications";
import { PortalLayout } from "./layouts/PortalLayout";
import { MfeMount } from "./mfes/registry";

function CitizenShell() {
  const { user, logout, refreshUser } = useAuth();
  const [tab, setTab] = useState("overview");
  const { notifications, unreadCount, wsConnected, markRead, markAllRead } = useNotifications(true);

  const navItems = [
    { id: "overview", label: "Dashboard", Icon: LayoutDashboard },
    { id: "snap", label: "Snap & Contribute", Icon: Camera },
    { id: "resolution", label: "Before / After", Icon: CheckCircle2 },
    { id: "complaints", label: "My Complaints", Icon: ClipboardList },
    { id: "scratch", label: "Scratch Cards", Icon: Sparkles },
    { id: "marketplace", label: "Rewards Store", Icon: Gift },
    { id: "leaderboard", label: "Leaderboard", Icon: Trophy },
    { id: "notifications", label: "Notifications", Icon: Bell, badge: unreadCount },
    { id: "profile", label: "Profile & Privacy", Icon: UserCheck },
  ];

  const isRewardsTab = ["scratch", "marketplace", "leaderboard"].includes(tab);

  return (
    <PortalLayout
      title={isRewardsTab ? "Rewards MFE" : "Citizen MFE"}
      user={user}
      navItems={navItems}
      activeTab={tab}
      onSelectTab={setTab}
      unreadCount={unreadCount}
      wsConnected={wsConnected}
      onOpenNotifications={() => setTab("notifications")}
      onLogout={logout}
    >
      {isRewardsTab ? (
        <MfeMount mfeKey="rewards" tab={tab} user={user} refreshUser={refreshUser} />
      ) : (
        <MfeMount
          mfeKey="citizen"
          tab={tab}
          user={user}
          refreshUser={refreshUser}
          notifications={notifications}
          wsConnected={wsConnected}
          markRead={markRead}
          markAllRead={markAllRead}
          onNavigateTab={setTab}
        />
      )}
    </PortalLayout>
  );
}

function MunicipalShell() {
  const { user, logout } = useAuth();
  const [tab, setTab] = useState("overview");
  const { unreadCount, wsConnected } = useNotifications(true);
  const isAdmin = ["SUPER_ADMIN", "MUNICIPAL_ADMIN"].includes(user?.municipal_role);

  const navItems = [
    { id: "overview", label: "Admin Overview", Icon: LayoutDashboard },
    { id: "dispatch", label: "Ward Dispatch Map", Icon: Truck },
    { id: "snaps", label: "Snap Verification", Icon: Camera },
    { id: "complaints", label: "Complaints", Icon: ClipboardList },
    ...(isAdmin
      ? [
          { id: "rewards", label: "Rewards & Gifts", Icon: Gift },
          { id: "org", label: "Personnel & Audit", Icon: Building2 },
        ]
      : []),
  ];

  return (
    <PortalLayout
      title="Municipal Admin MFE"
      user={user}
      navItems={navItems}
      activeTab={tab}
      onSelectTab={setTab}
      unreadCount={unreadCount}
      wsConnected={wsConnected}
      onOpenNotifications={() => setTab("overview")}
      onLogout={logout}
    >
      <MfeMount mfeKey="admin" tab={tab} user={user} />
    </PortalLayout>
  );
}

function ShellRouter() {
  const { user, loading } = useAuth();

  if (loading) {
    return <SplashScreen />;
  }

  if (!user) return <AuthPage />;
  return user.user_category === "MUNICIPAL" ? <MunicipalShell /> : <CitizenShell />;
}

export default function App() {
  return (
    <AuthProvider>
      <ShellRouter />
    </AuthProvider>
  );
}
