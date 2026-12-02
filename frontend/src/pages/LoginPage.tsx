import { FormEvent, useState } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { errorMessage } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { roleHome } from "../auth/roles";
import Logo from "../components/Logo";

const perks = [
  { label: "Fast billing", icon: "⚡", chip: "bg-[#ffc93c] text-[#062b16]" },
  { label: "Live stock", icon: "📦", chip: "bg-white text-[#146c37]" },
  { label: "Customer credit", icon: "💳", chip: "bg-[#c9f1d6] text-[#146c37]" },
];

export default function LoginPage() {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  if (user && user.role === "inspector") return <div className="grid h-full place-items-center p-6 text-center font-bold text-nisha-red">The Inspector role is no longer available. Please ask the Admin for a Cashier or Admin account.</div>;
  if (user && !user.must_change_password) return <Navigate to={roleHome[user.role]} replace />;
  if (user && user.must_change_password) return <Navigate to="/change-password" replace />;

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(""); setBusy(true);
    try {
      const signedIn = await login(username.trim(), password);
      const from = (location.state as { from?: string } | null)?.from;
      navigate(signedIn.must_change_password ? "/change-password" : from && from !== "/login" ? from : roleHome[signedIn.role], { replace: true });
    } catch (err) { setError(errorMessage(err, "Sign in failed.")); } finally { setBusy(false); }
  }

  return (
    <div className="relative grid min-h-full overflow-hidden lg:grid-cols-[1.1fr_1fr]">
      <section className="login-hero relative flex flex-col items-center justify-center overflow-hidden px-6 py-8 text-center text-white lg:py-10">
        <div className="color-strip absolute inset-x-0 top-0" />
        <span className="absolute -left-10 top-10 h-40 w-40 animate-float rounded-full bg-[#ffc93c]/30 blur-sm" />
        <span className="absolute -right-8 bottom-16 h-56 w-56 animate-float rounded-full bg-white/15 [animation-delay:-3s]" />
        <span className="absolute bottom-6 left-1/4 h-16 w-16 animate-float rounded-full bg-[#ffc93c]/30 [animation-delay:-5s]" />
        <span className="absolute right-1/4 top-8 h-10 w-10 animate-float rounded-full bg-[#ffc93c]/60 [animation-delay:-1s]" />

        <div className="animate-pop glow-ring relative rounded-[2rem] bg-white p-3 shadow-2xl ring-8 ring-[#ffc93c]/50 sm:p-4">
          <Logo className="h-36 w-36 sm:h-64 sm:w-64 lg:h-80 lg:w-80" />
        </div>
        <h2 className="rise relative mt-6 font-display text-2xl font-extrabold tracking-wide sm:text-3xl" style={{ "--d": "250ms" } as React.CSSProperties}>
          Shop More, Save More
        </h2>
        <p className="rise relative mt-2 hidden max-w-sm font-semibold text-white/85 sm:block" style={{ "--d": "350ms" } as React.CSSProperties}>
          Billing, stock and customer credit for the NISHA SUPERMARKET team.
        </p>
        <div className="relative mt-5 flex flex-wrap justify-center gap-2">
          {perks.map((p, i) => (
            <span key={p.label} className={`rise inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-bold ${p.chip}`} style={{ "--d": `${480 + i * 110}ms` } as React.CSSProperties}>
              <span aria-hidden>{p.icon}</span>{p.label}
            </span>
          ))}
        </div>
      </section>

      <section className="flex items-center justify-center px-4 py-8 sm:px-6 lg:py-10">
        <form onSubmit={onSubmit} className="card relative w-full max-w-md space-y-5 overflow-hidden p-6 sm:p-8">
          <div className="color-strip absolute inset-x-0 top-0 h-1" />
          <div>
            <div className="animate-pop mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-[#ffc93c] text-2xl shadow-lg">🔐</div>
            <h1 className="text-2xl font-extrabold text-[#062b16] sm:text-3xl">Sign in</h1>
            <p className="mt-1 text-sm font-semibold text-slate-600">Enter your username and password to open your workspace</p>
          </div>
          {error && <div role="alert" className="animate-pop rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-sm font-bold text-nisha-red">{error}</div>}
          <div className="rise" style={{ "--d": "150ms" } as React.CSSProperties}>
            <label htmlFor="username" className="label">Username</label>
            <input id="username" className="input" autoFocus autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)} required />
          </div>
          <div className="rise" style={{ "--d": "230ms" } as React.CSSProperties}>
            <label htmlFor="password" className="label">Password</label>
            <div className="flex gap-2">
              <input id="password" className="input" type={showPassword ? "text" : "password"} autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
              <button type="button" className="btn btn-secondary" onClick={() => setShowPassword((v) => !v)}>{showPassword ? "Hide" : "Show"}</button>
            </div>
          </div>
          <button className="btn btn-primary rise w-full py-3 text-base" style={{ "--d": "310ms" } as React.CSSProperties} disabled={busy || !username || !password}>{busy ? "Signing in..." : "Sign in"}</button>
        </form>
      </section>
    </div>
  );
}
