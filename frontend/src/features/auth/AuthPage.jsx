import { useEffect, useState } from "react";
import { Building2, ShieldCheck, UserPlus } from "lucide-react";
import { apiClient, extractErrorMessage } from "../../api/client";
import { useAuth } from "../../context/AuthContext";

export function AuthPage() {
  const { login, registerCitizen } = useAuth();
  const [mode, setMode] = useState("citizen-login");
  const [wards, setWards] = useState([]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  const [loginForm, setLoginForm] = useState({ username: "", password: "" });
  const [regForm, setRegForm] = useState({
    username: "",
    email: "",
    password: "",
    first_name: "",
    last_name: "",
    phone: "",
    display_name: "",
    ward: "",
  });
  const [staffRegForm, setStaffRegForm] = useState({
    invitation_code: "",
    username: "",
    email: "",
    password: "",
    first_name: "",
    last_name: "",
  });
  const [otpForm, setOtpForm] = useState({ email: "", otp: "", new_password: "" });
  const [pendingStaffVerification, setPendingStaffVerification] = useState(false);

  useEffect(() => {
    apiClient
      .get("/municipal/wards/")
      .then((res) => setWards(res.data.data || res.data || []))
      .catch(() => {});
  }, []);

  const handleLogin = async (e, portal) => {
    e.preventDefault();
    setError("");
    setNotice("");
    setBusy(true);
    try {
      await login({ ...loginForm, portal });
    } catch (err) {
      setError(extractErrorMessage(err, "Login failed."));
    } finally {
      setBusy(false);
    }
  };

  const handleRegister = async (e) => {
    e.preventDefault();
    setError("");
    setNotice("");
    setBusy(true);
    try {
      const payload = { ...regForm, ward: regForm.ward ? Number(regForm.ward) : null };
      const res = await registerCitizen(payload);
      setNotice(res.message || "Registered! Check email for your verification OTP.");
      setOtpForm((prev) => ({ ...prev, email: regForm.email }));
      setMode("verify-otp");
    } catch (err) {
      setError(extractErrorMessage(err, "Registration failed."));
    } finally {
      setBusy(false);
    }
  };

  const handleStaffRegister = async (e) => {
    e.preventDefault();
    setError("");
    setNotice("");
    setBusy(true);
    try {
      const res = await apiClient.post("/bff/auth/staff-register/", staffRegForm);
      setNotice(res.data.message || "Registration submitted. Verify your email, then wait for administrator approval.");
      setOtpForm((prev) => ({ ...prev, email: staffRegForm.email }));
      setPendingStaffVerification(true);
      setMode("verify-otp");
    } catch (err) {
      setError(extractErrorMessage(err, "Staff registration failed."));
    } finally {
      setBusy(false);
    }
  };

  const handleVerifyOtp = async (e) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const res = await apiClient.post("/auth/verify-otp/", { email: otpForm.email, otp: otpForm.otp });
      setNotice(
        pendingStaffVerification
          ? "Email verified. Your municipal staff registration is awaiting administrator approval."
          : res.data.message || "Account verified."
      );
      setMode(pendingStaffVerification ? "municipal-login" : "citizen-login");
      setPendingStaffVerification(false);
    } catch (err) {
      setError(extractErrorMessage(err, "OTP verification failed."));
    } finally {
      setBusy(false);
    }
  };

  const handlePasswordReset = async (e) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const res = await apiClient.post("/auth/password-reset/confirm/", otpForm);
      setNotice(res.data.message || "Password reset successful.");
      setMode("citizen-login");
    } catch (err) {
      setError(extractErrorMessage(err, "Reset failed."));
    } finally {
      setBusy(false);
    }
  };

  const handleResendOtp = async (purpose) => {
    setError("");
    setNotice("");
    if (!otpForm.email) {
      setError("Enter your registered email address first.");
      return;
    }

    setBusy(true);
    try {
      const res = await apiClient.post("/auth/resend-otp/", { email: otpForm.email, purpose });
      setNotice(res.data.message || "If the account exists, an OTP has been sent.");
    } catch (err) {
      setError(extractErrorMessage(err, "Could not send an OTP."));
    } finally {
      setBusy(false);
    }
  };

  const tabs = [
    { id: "citizen-login", label: "Citizen Login", Icon: ShieldCheck },
    { id: "citizen-register", label: "Register", Icon: UserPlus },
    { id: "municipal-login", label: "Municipal Staff", Icon: Building2 },
  ];

  return (
    <main className="auth-page">
      <div className="auth-hairlines" aria-hidden="true" />
      <div className="auth-layout">
        <aside className="auth-story">
          <div className="auth-brand">
            <div className="auth-brand-mark"><ShieldCheck aria-hidden="true" /></div>
            <span>CivicPulse</span>
          </div>
          <div className="auth-story-copy">
            <p className="auth-eyebrow">YOUR CITY. YOUR VOICE.</p>
            <h1>Small actions.<br /><span>Stronger communities.</span></h1>
            <p>Report local issues, follow real progress, and help make every neighbourhood a better place to live.</p>
          </div>
          <div className="auth-story-art" aria-hidden="true">
            <svg viewBox="0 0 480 260" fill="none">
              <path className="auth-art-draw" d="M25 218h430M69 218v-85h71v85m-58-68h12m18 0h12m-42 23h12m18 0h12m-42 23h12m18 0h12M173 218V91h76v127m-58-103h14m13 0h14m-41 27h14m13 0h14m-41 27h14m13 0h14M191 91l20-35 20 35m42 127v-97h69v97m-53-73h12m18 0h12m-42 26h12m18 0h12m-42 26h12m18 0h12M365 218v-64h57v64m-43-42h12m12 0h12m-36 24h12m12 0h12M42 218q18-42 36 0m327 0q20-48 40 0" />
              <circle className="auth-art-sun" cx="388" cy="58" r="20" />
              <path className="auth-art-draw auth-art-ground" d="M25 231h430" />
            </svg>
            <span className="auth-art-caption">Better services begin with being heard.</span>
          </div>
          <div className="auth-trust-line"><span /> Built for people and the places they call home</div>
        </aside>

        <section className="auth-panel" aria-label="Account access">
          <div className="auth-panel-inner">
          <div className="auth-mobile-brand">
            <div className="auth-brand-mark"><ShieldCheck aria-hidden="true" /></div>
            <span>CivicPulse</span>
          </div>
          <div className="auth-heading">
            <p className="auth-eyebrow">CIVICPULSE MUNICIPAL PLATFORM</p>
            <h2>Welcome to your city portal</h2>
            <p>Sign in or create an account to get started.</p>
          </div>

          <div className="auth-card">
            <div className="mb-5 grid grid-cols-3 gap-1.5 rounded-md bg-slate-100 p-1" role="tablist" aria-label="Account options">
              {tabs.map(({ id, label, Icon }) => (
                <button
                  key={id}
                  type="button"
                  role="tab"
                  aria-selected={mode === id || (id === "municipal-login" && mode === "municipal-register")}
                  onClick={() => {
                    setMode(id);
                    setError("");
                    setNotice("");
                  }}
                  className={`auth-tab flex items-center justify-center gap-1 rounded px-2 py-1.5 text-[11px] font-medium transition-colors ${
                    mode === id ? "bg-white text-slate-900 shadow-xs" : "text-slate-600 hover:text-slate-900"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                  <span className="truncate">{label}</span>
                </button>
              ))}
            </div>

            {error && (
              <div role="alert" className="mb-4 rounded-md border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">
                {error}
              </div>
            )}
            {notice && (
              <div role="status" className="mb-4 rounded-md border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
                {notice}
              </div>
            )}

            {(mode === "citizen-login" || mode === "municipal-login") && (
              <>
                <form onSubmit={(e) => handleLogin(e, mode === "municipal-login" ? "MUNICIPAL" : "CITIZEN")} className="space-y-3">
              <div>
                <label htmlFor="login-username" className="block text-xs font-medium text-slate-700">
                  Username or Email
                </label>
                <input
                  id="login-username"
                  required
                  value={loginForm.username}
                  onChange={(e) => setLoginForm({ ...loginForm, username: e.target.value })}
                  className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-emerald-600 focus:outline-none"
                  placeholder={mode === "municipal-login" ? "wardofficer1" : "citizen1"}
                />
              </div>
              <div>
                <label htmlFor="login-password" className="block text-xs font-medium text-slate-700">
                  Password
                </label>
                <input
                  id="login-password"
                  type="password"
                  required
                  value={loginForm.password}
                  onChange={(e) => setLoginForm({ ...loginForm, password: e.target.value })}
                  className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-emerald-600 focus:outline-none"
                />
              </div>
              <button
                type="submit"
                disabled={busy}
                className="w-full rounded-md bg-emerald-700 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-800 disabled:opacity-50"
              >
                {busy ? "Signing in..." : mode === "municipal-login" ? "Sign in to Municipal Portal" : "Sign in as Citizen"}
              </button>
                </form>
                {mode === "citizen-login" && (
                  <button
                    type="button"
                    onClick={() => {
                      setOtpForm((form) => ({
                        ...form,
                        email: loginForm.username.includes("@") ? loginForm.username : "",
                      }));
                      setMode("verify-otp");
                      setError("");
                      setNotice("");
                    }}
                    className="mt-2 text-xs font-medium text-emerald-700 hover:underline"
                  >
                    Verify account or reset password
                  </button>
                )}
                {mode === "municipal-login" && (
                  <div className="auth-staff-note">
                    <Building2 aria-hidden="true" />
                    <p>
                      <strong>Municipal personnel access</strong><br />
                      Staff need an invitation from an authorized administrator. Access starts after email verification and approval.
                      <button
                        type="button"
                        className="auth-staff-link"
                        onClick={() => {
                          setMode("municipal-register");
                          setError("");
                          setNotice("");
                        }}
                      >
                        Register with an invitation
                      </button>
                    </p>
                  </div>
                )}
              </>
            )}

          {mode === "municipal-register" && (
            <form onSubmit={handleStaffRegister} className="space-y-3" aria-label="Municipal staff registration">
              <p className="text-xs leading-relaxed text-slate-600">
                Use the invitation sent to your municipal email. Your role is assigned by the inviting administrator.
              </p>
              <div>
                <label htmlFor="staff-invite-code" className="block text-xs font-medium text-slate-700">Invitation Code</label>
                <input
                  id="staff-invite-code"
                  required
                  value={staffRegForm.invitation_code}
                  onChange={(e) => setStaffRegForm({ ...staffRegForm, invitation_code: e.target.value.trim() })}
                  className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
                  autoComplete="one-time-code"
                />
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label htmlFor="staff-first-name" className="block text-xs font-medium text-slate-700">First Name</label>
                  <input id="staff-first-name" required value={staffRegForm.first_name} onChange={(e) => setStaffRegForm({ ...staffRegForm, first_name: e.target.value })} className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm" />
                </div>
                <div>
                  <label htmlFor="staff-last-name" className="block text-xs font-medium text-slate-700">Last Name</label>
                  <input id="staff-last-name" required value={staffRegForm.last_name} onChange={(e) => setStaffRegForm({ ...staffRegForm, last_name: e.target.value })} className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm" />
                </div>
              </div>
              <div>
                <label htmlFor="staff-username" className="block text-xs font-medium text-slate-700">Username</label>
                <input id="staff-username" required value={staffRegForm.username} onChange={(e) => setStaffRegForm({ ...staffRegForm, username: e.target.value })} className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm" autoComplete="username" />
              </div>
              <div>
                <label htmlFor="staff-email" className="block text-xs font-medium text-slate-700">Municipal Email</label>
                <input id="staff-email" type="email" required value={staffRegForm.email} onChange={(e) => setStaffRegForm({ ...staffRegForm, email: e.target.value })} className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm" autoComplete="email" />
              </div>
              <div>
                <label htmlFor="staff-password" className="block text-xs font-medium text-slate-700">Password (min 8 chars)</label>
                <input id="staff-password" type="password" minLength={8} required value={staffRegForm.password} onChange={(e) => setStaffRegForm({ ...staffRegForm, password: e.target.value })} className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm" autoComplete="new-password" />
              </div>
              <button type="submit" disabled={busy} className="w-full rounded-md bg-emerald-700 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-800 disabled:opacity-50">
                {busy ? "Submitting registration..." : "Submit Staff Registration"}
              </button>
            </form>
          )}

          {mode === "citizen-register" && (
            <form onSubmit={handleRegister} className="space-y-3">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label htmlFor="reg-first" className="block text-xs font-medium text-slate-700">First Name</label>
                  <input
                    id="reg-first"
                    required
                    value={regForm.first_name}
                    onChange={(e) => setRegForm({ ...regForm, first_name: e.target.value })}
                    className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
                  />
                </div>
                <div>
                  <label htmlFor="reg-last" className="block text-xs font-medium text-slate-700">Last Name</label>
                  <input
                    id="reg-last"
                    required
                    value={regForm.last_name}
                    onChange={(e) => setRegForm({ ...regForm, last_name: e.target.value })}
                    className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
                  />
                </div>
              </div>
              <div>
                <label htmlFor="reg-username" className="block text-xs font-medium text-slate-700">Username</label>
                <input
                  id="reg-username"
                  required
                  value={regForm.username}
                  onChange={(e) => setRegForm({ ...regForm, username: e.target.value })}
                  className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
                />
              </div>
              <div>
                <label htmlFor="reg-email" className="block text-xs font-medium text-slate-700">Email</label>
                <input
                  id="reg-email"
                  type="email"
                  required
                  value={regForm.email}
                  onChange={(e) => setRegForm({ ...regForm, email: e.target.value })}
                  className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
                />
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label htmlFor="reg-ward" className="block text-xs font-medium text-slate-700">Ward</label>
                  <select
                    id="reg-ward"
                    value={regForm.ward}
                    onChange={(e) => setRegForm({ ...regForm, ward: e.target.value })}
                    className="mt-1 w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                  >
                    <option value="">Select Ward</option>
                    {wards.map((w) => (
                      <option key={w.id} value={w.id}>{w.code} — {w.name}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label htmlFor="reg-display" className="block text-xs font-medium text-slate-700">Leaderboard Name</label>
                  <input
                    id="reg-display"
                    value={regForm.display_name}
                    onChange={(e) => setRegForm({ ...regForm, display_name: e.target.value })}
                    className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
                    placeholder="Optional"
                  />
                </div>
              </div>
              <div>
                <label htmlFor="reg-password" className="block text-xs font-medium text-slate-700">Password (min 8 chars)</label>
                <input
                  id="reg-password"
                  type="password"
                  minLength={8}
                  required
                  value={regForm.password}
                  onChange={(e) => setRegForm({ ...regForm, password: e.target.value })}
                  className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
                />
              </div>
              <button
                type="submit"
                disabled={busy}
                className="w-full rounded-md bg-emerald-700 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-800 disabled:opacity-50"
              >
                {busy ? "Creating account..." : "Create Citizen Account"}
              </button>
            </form>
          )}

          {mode === "verify-otp" && (
            <div className="space-y-4">
              <form onSubmit={handleVerifyOtp} className="space-y-2.5 border-b border-slate-100 pb-4">
                <h2 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  {pendingStaffVerification ? "Verify Staff Email" : "Verify Account OTP"}
                </h2>
                <input
                  type="email"
                  required
                  placeholder="Registered Email"
                  value={otpForm.email}
                  onChange={(e) => setOtpForm({ ...otpForm, email: e.target.value })}
                  className="w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
                />
                <input
                  required
                  placeholder="6-digit OTP"
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  maxLength={6}
                  value={otpForm.otp}
                  onChange={(e) => setOtpForm({ ...otpForm, otp: e.target.value })}
                  className="w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
                />
                <div className="flex flex-wrap gap-2">
                  <button
                    type="submit"
                    disabled={busy}
                    className="flex-1 rounded-md bg-emerald-700 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-800"
                  >
                    Verify OTP
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => handleResendOtp("verify")}
                    className="rounded-md border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                  >
                    Resend Verification OTP
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => handleResendOtp("reset")}
                    className="rounded-md border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    Send Reset OTP
                  </button>
                </div>
              </form>

              <form onSubmit={handlePasswordReset} className="space-y-2.5">
                <h2 className="text-xs font-semibold uppercase tracking-wide text-slate-500">Reset Password</h2>
                <input
                  type="password"
                  minLength={8}
                  required
                  placeholder="New password (min 8 chars)"
                  value={otpForm.new_password}
                  onChange={(e) => setOtpForm({ ...otpForm, new_password: e.target.value })}
                  className="w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
                />
                <button
                  type="submit"
                  disabled={busy}
                  className="w-full rounded-md bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
                >
                  Confirm Password Reset
                </button>
              </form>
            </div>
          )}
          </div>
          <p className="auth-footer">Secure access · Your information stays protected</p>
        </div>
        </section>
      </div>
    </main>
  );
}
