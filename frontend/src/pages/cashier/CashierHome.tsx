import { Link } from "react-router-dom";

const links = [
  { to: "/cashier/invoices", title: "Invoices & reprint", hint: "Find a bill and print it again", tone: "tile-blue border-l-nisha-blue", icon: "🧾" },
  { to: "/cashier/returns", title: "Returns & exchanges", hint: "Refunds and item swaps", tone: "tile-yellow border-l-nisha-yellow", icon: "↩️" },
  { to: "/cashier/customers", title: "Customers", hint: "Look up or add a customer", tone: "tile-green border-l-[#146c37]", icon: "👥" },
];

export default function CashierHome() {
  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <h1 className="text-2xl font-bold">Cashier workspace</h1>
      <Link
        to="/cashier/pos"
        className="card tile tile-dark block border-l-4 border-l-nisha-orange text-xl font-bold transition duration-200 hover:-translate-y-1 hover:shadow-glow"
      >
        <span className="text-nisha-orange">Open billing screen (POS) →</span>
        <span className="mt-1 block text-sm font-normal text-white/70">Scan items, take payment and print the bill</span>
      </Link>
      <div className="grid gap-3 sm:grid-cols-3">
        {links.map((l, i) => (
          <Link
            key={l.to}
            to={l.to}
            style={{ animationDelay: `${120 + i * 80}ms` }}
            className={`card tile block border-l-4 transition duration-200 hover:-translate-y-1 hover:shadow-lift ${l.tone}`}
          >
            <span className="mb-2 block text-2xl" aria-hidden>{l.icon}</span>
            <span className="block font-semibold text-nisha-ink">{l.title}</span>
            <span className="block text-xs text-slate-600">{l.hint}</span>
          </Link>
        ))}
      </div>
    </div>
  );
}