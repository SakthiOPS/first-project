import { ReactNode, useEffect, useState } from "react";
import { NavLink, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { LOGIN_PATH, roleLabel } from "../auth/roles";
import Avatar from "./Avatar";
import Logo from "./Logo";

export interface NavItem { to: string; label: string; icon: string; end?: boolean }
export interface NavGroup { title: string; items: NavItem[] }

/**
 * App frame with a LEFT SIDEBAR that lists every module.
 *  - mode "page": sidebar is always visible on laptops/desktops, slide-in drawer on tablets/phones.
 *  - mode "pos":  the billing screen needs the full width, so the sidebar is a drawer opened with the menu button.
 */
export default function AppShell({ groups, mode = "page", children }: { groups: NavGroup[]; mode?: "page" | "pos"; children: ReactNode }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [open, setOpen] = useState(false);
  useEffect(() => setOpen(false), [location.pathname]);
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);
  if (!user) return null;
  const pos = mode === "pos";

  async function handleLogout() {
    await logout();
    navigate(LOGIN_PATH, { replace: true });
  }

  const link = ({ isActive }: { isActive: boolean }) =>
    `group flex items-center gap-3 rounded-xl px-3 py-2.5 text-[15px] font-bold transition duration-200 ${
      isActive ? "bg-nisha-yellow text-nisha-ink shadow-glow" : "text-white/90 hover:translate-x-0.5 hover:bg-white/10 hover:text-nisha-yellow"
    }`;

  const sidebar = (
    <div className="flex h-full flex-col bg-nisha-green-dark text-white">
      <div className="color-strip !h-1.5 shrink-0" />
      <div className="flex items-center gap-3 px-4 py-4">
        <div className="animate-pop rounded-xl bg-white p-1 shadow ring-2 ring-nisha-yellow"><Logo className="h-11 w-11" /></div>
        <div className="min-w-0 leading-tight">
          <div className="font-display text-base font-extrabold tracking-wide">NISHA</div>
          <div className="text-xs font-bold tracking-wider text-nisha-yellow">SUPERMARKET</div>
        </div>
      </div>
      <nav className="flex-1 space-y-4 overflow-y-auto px-3 pb-4" aria-label="Main menu">
        {groups.map((g) => (
          <div key={g.title}>
            <div className="px-3 pb-1 text-[11px] font-extrabold uppercase tracking-widest text-nisha-yellow/80">{g.title}</div>
            <div className="space-y-1">
              {g.items.map((n) => (
                <NavLink key={n.to} to={n.to} end={n.end} className={link}>
                  <span className="w-6 text-center text-lg" aria-hidden>{n.icon}</span><span className="truncate">{n.label}</span>
                </NavLink>
              ))}
            </div>
          </div>
        ))}
      </nav>
      <div className="shrink-0 border-t border-white/10 p-3">
        <NavLink to={`/${user.role}/profile`} className="flex items-center gap-3 rounded-xl p-2 transition hover:bg-white/10" title="My profile">
          <span className="rounded-full ring-2 ring-nisha-yellow"><Avatar name={user.full_name} src={user.avatar} size={40} /></span>
          <span className="min-w-0 leading-tight">
            <span className="block truncate text-sm font-bold">{user.full_name}</span>
            <span className="block text-xs font-semibold text-nisha-yellow">{roleLabel[user.role]}</span>
          </span>
        </NavLink>
        <button className="btn mt-2 w-full border border-white/25 bg-transparent text-white shadow-none hover:border-nisha-yellow hover:bg-nisha-yellow hover:text-nisha-ink" onClick={handleLogout}>Sign out</button>
      </div>
    </div>
  );

  const topBar = (
    <header className={`sticky top-0 z-30 flex items-center gap-3 bg-nisha-green-dark px-3 py-2 text-white shadow-lg ${pos ? "" : "lg:hidden"}`}>
      <button className="btn h-10 w-10 shrink-0 bg-nisha-yellow p-0 text-xl text-nisha-ink shadow-none" onClick={() => setOpen(true)} aria-label="Open menu" aria-expanded={open}>☰</button>
      <div className="rounded-lg bg-white p-0.5 ring-2 ring-nisha-yellow"><Logo className="h-9 w-9" /></div>
      <div className="min-w-0 leading-tight">
        <div className="truncate font-display text-sm font-extrabold tracking-wide sm:text-base">NISHA SUPERMARKET{pos ? " - POS" : ""}</div>
        <div className="truncate text-[11px] font-bold text-nisha-yellow sm:text-xs">{roleLabel[user.role]}: {user.full_name}</div>
      </div>
    </header>
  );

  return (
    <div className={pos ? "flex h-[100dvh] flex-col" : "min-h-full"}>
      {!pos && <aside className="fixed inset-y-0 left-0 z-20 hidden w-64 shadow-xl lg:block">{sidebar}</aside>}
      {open && (
        <div className={`fixed inset-0 z-50 ${pos ? "" : "lg:hidden"}`} role="dialog" aria-modal="true" aria-label="Menu">
          <div className="absolute inset-0 bg-nisha-ink/60 backdrop-blur-sm" onClick={() => setOpen(false)} />
          <aside className="animate-slide-in-left relative h-full w-72 max-w-[85vw] shadow-2xl">
            {sidebar}
            <button className="absolute right-2 top-3 h-9 w-9 rounded-full bg-white/15 text-lg text-white hover:bg-nisha-yellow hover:text-nisha-ink" onClick={() => setOpen(false)} aria-label="Close menu">✕</button>
          </aside>
        </div>
      )}
      <div className={pos ? "flex min-h-0 flex-1 flex-col" : "lg:pl-64"}>
        {topBar}
        {pos
          ? <main className="min-h-0 flex-1 overflow-hidden">{children}</main>
          : <main key={location.pathname} className="page min-h-[calc(100dvh-3.5rem)] px-3 py-4 sm:px-5 sm:py-6 lg:min-h-full">{children}</main>}
      </div>
    </div>
  );
}
