import { useCallback, useEffect, useRef, useState } from "react";
import { api, errorMessage } from "../api/client";
import type { Paginated } from "../types";

/** Loads a paginated DRF list; `params` changes trigger a debounced reload. */
export function useList<T>(url: string, params: Record<string, unknown> = {}, pageSize = 25) {
  const [rows, setRows] = useState<T[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [error, setError] = useState("");
  const key = JSON.stringify(params);

  useEffect(() => setPage(1), [key]);
  const abortRef = useRef<AbortController | null>(null);
  const load = useCallback(async () => {
    abortRef.current?.abort();            // a newer request replaces an older one (no stale results, no pile-up)
    const ctrl = new AbortController();
    abortRef.current = ctrl;
    try {
      const res = await api.get<Paginated<T>>(url, { params: { ...JSON.parse(key), page, limit: pageSize }, signal: ctrl.signal });
      setRows(res.data.results); setCount(res.data.count); setError("");
    } catch (err) {
      if ((err as { code?: string }).code !== "ERR_CANCELED") setError(errorMessage(err));
    }
  }, [url, key, page, pageSize]);
  useEffect(() => { const t = setTimeout(load, 200); return () => { clearTimeout(t); abortRef.current?.abort(); }; }, [load]);
  return { rows, count, page, setPage, error, reload: load, pageSize };
}
