import axios, { AxiosError, InternalAxiosRequestConfig } from "axios";

const baseURL: string = import.meta.env.VITE_API_BASE_URL || "/api";

// Tokens live in localStorage so a cashier's session survives a page reload during a shift.
// Trade-off: any XSS bug could read them. Keep dependencies minimal and never render raw HTML.
const ACCESS_KEY = "nisha.access";
const REFRESH_KEY = "nisha.refresh";

export const tokenStore = {
  access: () => localStorage.getItem(ACCESS_KEY),
  refresh: () => localStorage.getItem(REFRESH_KEY),
  set(access: string, refresh?: string) {
    localStorage.setItem(ACCESS_KEY, access);
    if (refresh) localStorage.setItem(REFRESH_KEY, refresh);
  },
  clear() {
    localStorage.removeItem(ACCESS_KEY);
    localStorage.removeItem(REFRESH_KEY);
  },
};

export const api = axios.create({ baseURL, timeout: 15000 });

api.interceptors.request.use((config) => {
  const token = tokenStore.access();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

let refreshing: Promise<string> | null = null;

async function refreshAccessToken(): Promise<string> {
  const refresh = tokenStore.refresh();
  if (!refresh) throw new Error("no refresh token");
  const res = await axios.post(`${baseURL}/auth/refresh/`, { refresh });
  tokenStore.set(res.data.access, res.data.refresh);
  return res.data.access as string;
}

api.interceptors.response.use(
  (res) => res,
  async (error: AxiosError) => {
    const original = error.config as (InternalAxiosRequestConfig & { _retried?: boolean }) | undefined;
    const isAuthCall = original?.url?.includes("/auth/login/") || original?.url?.includes("/auth/refresh/");
    if (error.response?.status === 401 && original && !original._retried && !isAuthCall && tokenStore.refresh()) {
      original._retried = true;
      try {
        refreshing = refreshing ?? refreshAccessToken().finally(() => (refreshing = null));
        const token = await refreshing;
        original.headers.Authorization = `Bearer ${token}`;
        return api(original);
      } catch {
        tokenStore.clear();
        window.dispatchEvent(new Event("auth:logout"));
      }
    }
    return Promise.reject(error);
  },
);

/** Turns an Axios/DRF error into a short human-readable message. */
export function errorMessage(err: unknown, fallback = "Something went wrong. Please try again."): string {
  const ax = err as AxiosError<Record<string, unknown>>;
  if (!ax.response) return "Cannot reach the server. Check that the backend is running.";
  const data = ax.response.data;
  if (ax.response.status === 429) return "Too many attempts. Please wait a minute and try again.";
  if (data && typeof data === "object") {
    if (typeof data.detail === "string") return data.detail;
    const first = Object.entries(data)[0];
    if (first) {
      const [field, value] = first;
      const text = Array.isArray(value) ? String(value[0]) : String(value);
      return field === "non_field_errors" ? text : `${field}: ${text}`;
    }
  }
  return fallback;
}
