import { FormEvent, useState } from "react";
import { api, errorMessage } from "../../api/client";
import DataTable from "../../components/DataTable";
import Modal from "../../components/Modal";
import { NameInput, PhoneInput } from "../../components/FormInputs";
import { useList } from "../../hooks/useList";
import { dateTime } from "../../lib/format";

interface Emp { id: number; username: string; first_name: string; last_name: string; full_name: string; role: string; phone: string; is_active: boolean; can_apply_discount: boolean; max_discount_percent: string; can_process_returns: boolean; can_record_credit_payments: boolean; last_login: string | null }

export default function EmployeesPage() {
  const list = useList<Emp>("/accounts/employees/");
  const [edit, setEdit] = useState<Emp | "new" | null>(null);
  const [message, setMessage] = useState("");
  async function act(e: Emp, what: "activate" | "deactivate" | "reset") {
    try {
      if (what === "reset") {
        const pw = window.prompt(`New temporary password for ${e.username} (they must change it at next sign-in):`);
        if (!pw) return;
        await api.post(`/accounts/employees/${e.id}/reset-password/`, { new_password: pw });
        setMessage("Password reset.");
      } else { await api.post(`/accounts/employees/${e.id}/${what}/`); list.reload(); }
    } catch (err) { setMessage(errorMessage(err)); }
  }
  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <div className="flex items-center justify-between"><h1 className="text-2xl font-bold">Employees</h1><button className="btn btn-primary" onClick={() => setEdit("new")}>Add employee</button></div>
      {(message || list.error) && <div className="rounded bg-nisha-green-soft px-3 py-2 text-sm">{message || list.error}</div>}
      <DataTable rowKey={(e) => e.id} rows={list.rows} columns={[
        { header: "Username", cell: (e) => <b className={e.is_active ? "" : "text-slate-400"}>{e.username}</b> }, { header: "Name", cell: (e) => e.full_name }, { header: "Role", cell: (e) => e.role },
        { header: "Permissions", cell: (e) => [e.can_apply_discount && `discount ≤${Number(e.max_discount_percent)}%`, e.can_process_returns && "returns", e.can_record_credit_payments && "credit payments"].filter(Boolean).join(", ") || "-" },
        { header: "Last sign-in", cell: (e) => (e.last_login ? dateTime(e.last_login) : "never") },
        { header: "", cell: (e) => <><button className="mr-3 text-nisha-blue hover:underline" onClick={() => setEdit(e)}>Edit</button><button className="mr-3 text-nisha-blue hover:underline" onClick={() => void act(e, "reset")}>Reset password</button>
          <button className="text-nisha-red hover:underline" onClick={() => void act(e, e.is_active ? "deactivate" : "activate")}>{e.is_active ? "Deactivate" : "Activate"}</button></> },
      ]} />
      {edit && <EmployeeForm emp={edit === "new" ? null : edit} onClose={() => setEdit(null)} onSaved={() => { setEdit(null); list.reload(); }} />}
    </div>
  );
}

function EmployeeForm({ emp, onClose, onSaved }: { emp: Emp | null; onClose: () => void; onSaved: () => void }) {
  const [error, setError] = useState("");
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const body: Record<string, unknown> = { first_name: f.get("first_name"), last_name: f.get("last_name"), phone: f.get("phone"), role: f.get("role"),
      can_apply_discount: !!f.get("can_apply_discount"), max_discount_percent: f.get("max_discount_percent") || "0", can_process_returns: !!f.get("can_process_returns"),
      can_record_credit_payments: !!f.get("can_record_credit_payments") };
    if (!emp) { body.username = f.get("username"); body.password = f.get("password"); }
    try { if (emp) await api.patch(`/accounts/employees/${emp.id}/`, body); else await api.post("/accounts/employees/", body); onSaved(); } catch (err) { setError(errorMessage(err)); }
  }
  return (
    <Modal title={emp ? `Edit ${emp.username}` : "Add employee"} onClose={onClose}>
      <form onSubmit={submit} className="space-y-3">
        {error && <div role="alert" className="rounded bg-red-50 px-3 py-2 text-sm text-nisha-red">{error}</div>}
        {!emp && <><input name="username" className="input" placeholder="Username *" required autoFocus /><input name="password" className="input" type="password" placeholder="Temporary password * (must be changed at first sign-in)" required /></>}
        <div className="grid grid-cols-2 gap-2"><NameInput name="first_name" className="input" placeholder="First name" defaultValue={emp?.first_name} /><NameInput name="last_name" className="input" placeholder="Last name" defaultValue={emp?.last_name} /></div>
        <PhoneInput name="phone" className="input" defaultValue={emp?.phone} />
        <select name="role" className="input" defaultValue={emp?.role ?? "cashier"}><option value="cashier">Cashier</option><option value="admin">Admin</option></select>
        <div className="space-y-2 rounded border p-3 text-sm"><div className="font-semibold">Cashier permissions</div>
          <label className="flex items-center gap-2"><input type="checkbox" name="can_apply_discount" defaultChecked={emp?.can_apply_discount} /> May give discounts, up to <input name="max_discount_percent" className="w-16 rounded border px-1" type="number" min="0" max="100" step="0.01" defaultValue={emp?.max_discount_percent ?? "0"} /> %</label>
          <label className="flex items-center gap-2"><input type="checkbox" name="can_process_returns" defaultChecked={emp?.can_process_returns} /> May process returns &amp; exchanges</label>
          <label className="flex items-center gap-2"><input type="checkbox" name="can_record_credit_payments" defaultChecked={emp?.can_record_credit_payments} /> May record customer credit payments</label></div>
        <div className="flex justify-end gap-2"><button type="button" className="btn btn-secondary" onClick={onClose}>Cancel</button><button className="btn btn-primary">Save</button></div>
      </form>
    </Modal>
  );
}
