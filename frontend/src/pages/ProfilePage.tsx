import { ChangeEvent, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api, errorMessage } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { roleLabel } from "../auth/roles";
import Avatar from "../components/Avatar";
import type { User } from "../types";

const MAX_BYTES = 2 * 1024 * 1024;

export default function ProfilePage() {
  const { user, updateUser } = useAuth();
  const fileRef = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  if (!user) return null;

  async function onPick(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setMessage(""); setError("");
    if (!file.type.startsWith("image/")) { setError("Please choose an image file (JPG, PNG, WEBP or GIF)."); return; }
    if (file.size > MAX_BYTES) { setError(`That image is ${(file.size / 1048576).toFixed(1)} MB. The limit is 2 MB.`); return; }
    const form = new FormData();
    form.append("avatar", file);
    setBusy(true);
    try {
      const res = await api.post<User>("/auth/profile/", form);
      updateUser(res.data); setMessage("Profile photo updated.");
    } catch (err) { setError(errorMessage(err)); } finally { setBusy(false); }
  }

  async function remove() {
    setBusy(true); setMessage(""); setError("");
    try { const res = await api.delete<User>("/auth/profile/"); updateUser(res.data); setMessage("Profile photo removed."); }
    catch (err) { setError(errorMessage(err)); } finally { setBusy(false); }
  }

  return (
    <div className="mx-auto max-w-xl space-y-4">
      <h1>My profile</h1>
      <div className="card flex flex-col items-center gap-4 text-center sm:flex-row sm:text-left">
        <div className="rounded-full bg-nisha-green p-1 shadow-lift"><Avatar name={user.full_name} src={user.avatar} size={112} /></div>
        <div className="flex-1">
          <div className="font-display text-xl font-bold">{user.full_name}</div>
          <div className="text-sm text-slate-600">@{user.username} · {roleLabel[user.role]}</div>
          <div className="mt-3 flex flex-wrap justify-center gap-2 sm:justify-start">
            <input ref={fileRef} type="file" accept="image/*" className="hidden" onChange={onPick} />
            <button className="btn btn-primary" disabled={busy} onClick={() => fileRef.current?.click()}>{user.avatar ? "Change photo" : "Add photo"}</button>
            {user.avatar && <button className="btn btn-secondary" disabled={busy} onClick={() => void remove()}>Remove</button>}
          </div>
          <p className="mt-2 text-xs text-slate-500">JPG, PNG, WEBP or GIF, up to 2 MB.</p>
        </div>
      </div>
      {message && <div className="animate-pop rounded-xl bg-nisha-green-soft px-3 py-2 text-sm font-medium">{message}</div>}
      {error && <div role="alert" className="animate-pop rounded-xl bg-red-50 px-3 py-2 text-sm font-medium text-nisha-red">{error}</div>}
      <Link to="/change-password" className="btn btn-secondary">Change password</Link>
    </div>
  );
}
