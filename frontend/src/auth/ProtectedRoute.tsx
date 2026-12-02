import { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import type { Role } from "../types";
import { useAuth } from "./AuthContext";
import { roleHome, roleLoginPath } from "./roles";

/** UX guard only. The real enforcement happens in the Django API on every request. */
export default function ProtectedRoute({ roles, children }: { roles: Role[]; children: ReactNode }) {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) return <div className="flex h-full items-center justify-center text-slate-500">Loading...</div>;
  if (!user) return <Navigate to={roleLoginPath[roles[0]]} replace state={{ from: location.pathname }} />;
  if (user.must_change_password) return <Navigate to="/change-password" replace />;
  if (!roles.includes(user.role)) return <Navigate to={roleHome[user.role]} replace />;
  return <>{children}</>;
}
