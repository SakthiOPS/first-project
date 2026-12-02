import { useState } from "react";
import { useAuth } from "../auth/AuthContext";
import DataTable from "../components/DataTable";
import Pager from "../components/Pager";
import { useList } from "../hooks/useList";
import { dateTime } from "../lib/format";

interface Log { id: number; created_at: string; username_snapshot: string; action: string; entity_type: string; entity_id: string; details: Record<string, unknown>; ip_address: string | null }

export default function AuditPage() {
  const { user } = useAuth();
  const [search, setSearch] = useState("");
  const list = useList<Log>("/core/audit-logs/", { search: search || undefined }, 50);
  return (
    <div className="mx-auto max-w-7xl space-y-4">
      <h1 className="text-2xl font-bold">Audit log</h1>
      {user?.role === "inspector" && <p className="text-sm font-semibold text-slate-600">You can see stock, inspection, invoice and return history.</p>}
      {list.error && <div className="rounded bg-red-50 px-3 py-2 text-sm text-nisha-red">{list.error}</div>}
      <input className="input max-w-sm" placeholder="Search user, action or item" value={search} onChange={(e) => setSearch(e.target.value)} />
      <div className="overflow-x-auto">
        <DataTable rowKey={(l) => l.id} rows={list.rows} columns={[
          { header: "When", cell: (l) => <span className="whitespace-nowrap font-semibold">{dateTime(l.created_at)}</span> },
          { header: "User", cell: (l) => <span className="font-semibold">{l.username_snapshot || "-"}</span> },
          { header: "Action", cell: (l) => <b className="whitespace-nowrap font-extrabold">{l.action}</b> },
          { header: "Item", cell: (l) => <span className="whitespace-nowrap font-semibold">{`${l.entity_type} ${l.entity_id}`.trim() || "-"}</span> },
          { header: "Details", cell: (l) => <span className="block min-w-[220px] max-w-md whitespace-normal break-all text-xs font-semibold text-slate-500">{Object.keys(l.details).length ? JSON.stringify(l.details) : ""}</span> },
          { header: "IP", cell: (l) => <span className="whitespace-nowrap font-semibold">{l.ip_address ?? ""}</span> },
        ]} />
      </div>
      <Pager page={list.page} count={list.count} pageSize={list.pageSize} onPage={list.setPage} />
    </div>
  );
}