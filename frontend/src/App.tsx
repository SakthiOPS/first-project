import type { ReactNode } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { useAuth } from "./auth/AuthContext";
import ProtectedRoute from "./auth/ProtectedRoute";
import { roleHome } from "./auth/roles";
import AppShell, { type NavGroup } from "./components/AppShell";
import AdminDashboard from "./pages/admin/AdminDashboard";
import CatalogPage from "./pages/admin/CatalogPage";
import EmployeesPage from "./pages/admin/EmployeesPage";
import OffersPage from "./pages/admin/OffersPage";
import ProductsPage from "./pages/admin/ProductsPage";
import SettingsPage from "./pages/admin/SettingsPage";
import AuditPage from "./pages/AuditPage";
import CashierHome from "./pages/cashier/CashierHome";
import PosPage from "./pages/cashier/PosPage";
import ChangePasswordPage from "./pages/ChangePasswordPage";
import CustomersPage from "./pages/CustomersPage";
import InvoicesPage from "./pages/InvoicesPage";
import LoginPage from "./pages/LoginPage";
import ProfilePage from "./pages/ProfilePage";
import ReportsPage from "./pages/ReportsPage";
import ReturnsPage from "./pages/ReturnsPage";
import StockChecksPage from "./pages/StockChecksPage";
import type { Role } from "./types";

const adminNav: NavGroup[] = [
  { title: "Cashier", items: [
    { to: "/cashier/pos", label: "Billing (POS)", icon: "🧾" }, { to: "/admin/invoices", label: "Invoices", icon: "📄" },
    { to: "/admin/returns", label: "Returns", icon: "↩️" }, { to: "/admin/customers", label: "Customers", icon: "👥" },
  ] },
  { title: "Admin", items: [
    { to: "/admin", label: "Admin Dashboard", icon: "📊", end: true },
    { to: "/admin/products", label: "Products", icon: "📦" }, { to: "/admin/catalog", label: "Categories & brands", icon: "🏷️" },
    { to: "/admin/offers", label: "Offers", icon: "🎁" }, { to: "/admin/stock-checks", label: "Stock checks", icon: "✅" },
    { to: "/admin/reports", label: "Reports", icon: "📈" }, { to: "/admin/employees", label: "Employees", icon: "🧑‍💼" },
    { to: "/admin/audit", label: "Audit log", icon: "🛡️" }, { to: "/admin/settings", label: "Settings", icon: "⚙️" },
  ] },
];
const cashierNav: NavGroup[] = [
  { title: "Billing", items: [
    { to: "/cashier", label: "Home", icon: "🏠", end: true }, { to: "/cashier/pos", label: "Billing (POS)", icon: "🧾" },
    { to: "/cashier/invoices", label: "Invoices", icon: "📄" }, { to: "/cashier/returns", label: "Returns", icon: "↩️" },
    { to: "/cashier/customers", label: "Customers", icon: "👥" },
  ] },
];
const navFor = (role: Role): NavGroup[] => (role === "admin" ? adminNav : cashierNav);

/* Green spinner shown while the session is being checked */
function Loader() {
  return (
    <div className="grid h-full place-items-center">
      <div className="h-10 w-10 animate-spin rounded-full border-4 border-[#cdeedb] border-t-[#168a45]" role="status" aria-label="Loading" />
    </div>
  );
}

/* Re-plays the entry animation every time the URL changes */
function PageTransition({ children }: { children: ReactNode }) {
  const { pathname } = useLocation();
  return <div key={pathname} className="page-enter">{children}</div>;
}

function RootRedirect() {
  const { user, loading } = useAuth();
  if (loading) return <Loader />;
  return <Navigate to={user ? roleHome[user.role] : "/login"} replace />;
}

function Frame({ mode, children }: { mode?: "page" | "pos"; children: ReactNode }) {
  const { user } = useAuth();
  return <AppShell groups={navFor(user?.role ?? "cashier")} mode={mode}>{mode === "pos" ? children : <PageTransition>{children}</PageTransition>}</AppShell>;
}

function Guarded({ role, children }: { role: Role; children: ReactNode }) {
  return <ProtectedRoute roles={[role]}><Frame>{children}</Frame></ProtectedRoute>;
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<RootRedirect />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/admin-login" element={<Navigate to="/login" replace />} />
      <Route path="/cashier-login" element={<Navigate to="/login" replace />} />
      <Route path="/inspector-login" element={<Navigate to="/login" replace />} />
      <Route path="/change-password" element={<ChangePasswordPage />} />

      <Route path="/admin/profile" element={<Guarded role="admin"><ProfilePage /></Guarded>} />
      <Route path="/admin" element={<Guarded role="admin"><AdminDashboard /></Guarded>} />
      <Route path="/admin/products" element={<Guarded role="admin"><ProductsPage /></Guarded>} />
      <Route path="/admin/catalog" element={<Guarded role="admin"><CatalogPage /></Guarded>} />
      <Route path="/admin/offers" element={<Guarded role="admin"><OffersPage /></Guarded>} />
      <Route path="/admin/customers" element={<Guarded role="admin"><CustomersPage /></Guarded>} />
      <Route path="/admin/invoices" element={<Guarded role="admin"><InvoicesPage /></Guarded>} />
      <Route path="/admin/returns" element={<Guarded role="admin"><ReturnsPage /></Guarded>} />
      <Route path="/admin/stock-checks" element={<Guarded role="admin"><StockChecksPage /></Guarded>} />
      <Route path="/admin/reports" element={<Guarded role="admin"><ReportsPage /></Guarded>} />
      <Route path="/admin/employees" element={<Guarded role="admin"><EmployeesPage /></Guarded>} />
      <Route path="/admin/audit" element={<Guarded role="admin"><AuditPage /></Guarded>} />
      <Route path="/admin/settings" element={<Guarded role="admin"><SettingsPage /></Guarded>} />

      <Route path="/cashier/profile" element={<Guarded role="cashier"><ProfilePage /></Guarded>} />
      <Route path="/cashier" element={<Guarded role="cashier"><CashierHome /></Guarded>} />
      <Route path="/cashier/pos" element={<ProtectedRoute roles={["cashier", "admin"]}><Frame mode="pos"><PosPage /></Frame></ProtectedRoute>} />
      <Route path="/cashier/invoices" element={<Guarded role="cashier"><InvoicesPage /></Guarded>} />
      <Route path="/cashier/returns" element={<Guarded role="cashier"><ReturnsPage /></Guarded>} />
      <Route path="/cashier/customers" element={<Guarded role="cashier"><CustomersPage /></Guarded>} />
      <Route path="*" element={<RootRedirect />} />
    </Routes>
  );
}