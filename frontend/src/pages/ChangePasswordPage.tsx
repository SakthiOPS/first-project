import { FormEvent, useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { errorMessage } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { roleHome, roleLoginPath } from "../auth/roles";
import Logo from "../components/Logo";

export default function ChangePasswordPage() {
  const { user, changePassword, logout } = useAuth();
  const navigate = useNavigate();
  const [oldPassword, setOld] = useState("");
  const [newPassword, setNew] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  if (!user) return <Navigate to="/login" replace />;

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError("");
    if (newPassword !== confirm) {
      setError("The new passwords do not match.");
      return;
    }
    setBusy(true);
    try {
      const updated = await changePassword(oldPassword, newPassword);
      navigate(roleHome[updated.role], { replace: true });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-full items-center justify-center bg-nisha-green-soft px-4">
      <form onSubmit={onSubmit} className="card w-full max-w-md space-y-4">
        <div className="flex items-center gap-3">
          <Logo className="h-14 w-14" />
          <div>
            <h1 className="text-xl font-bold">Change your password</h1>
            <p className="text-sm text-slate-600">
              {user.must_change_password ? "You must set a new password before continuing." : "Choose a new password."}
            </p>
          </div>
        </div>
        {error && <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-nisha-red">{error}</div>}
        <div>
          <label className="label" htmlFor="old">Current password</label>
          <input id="old" className="input" type="password" autoComplete="current-password" value={oldPassword}
            onChange={(e) => setOld(e.target.value)} required autoFocus />
        </div>
        <div>
          <label className="label" htmlFor="new">New password</label>
          <input id="new" className="input" type="password" autoComplete="new-password" value={newPassword}
            onChange={(e) => setNew(e.target.value)} required minLength={8} />
          <p className="mt-1 text-xs text-slate-500">At least 8 characters; not too common, not all digits, not similar to your username.</p>
        </div>
        <div>
          <label className="label" htmlFor="confirm">Repeat new password</label>
          <input id="confirm" className="input" type="password" autoComplete="new-password" value={confirm}
            onChange={(e) => setConfirm(e.target.value)} required />
        </div>
        <div className="flex gap-2">
          <button className="btn btn-primary flex-1" disabled={busy}>{busy ? "Saving..." : "Save password"}</button>
          {!user.must_change_password && (
            <button type="button" className="btn btn-secondary" onClick={() => navigate(roleHome[user.role])}>Cancel</button>
          )}
        </div>
        <button type="button" className="block w-full text-center text-sm text-slate-500 hover:underline"
          onClick={async () => { const path = roleLoginPath[user.role]; await logout(); navigate(path, { replace: true }); }}>
          Sign out instead
        </button>
      </form>
    </div>
  );
}
