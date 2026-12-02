import type { Role } from "../types";

export const roleHome: Record<Role, string> = {
  admin: "/admin",
  inspector: "/login", // Inspector role is retired - no workspace any more
  cashier: "/cashier",
};

/** One shared sign-in page for everybody. */
export const LOGIN_PATH = "/login";
export const roleLoginPath: Record<Role, string> = {
  admin: LOGIN_PATH,
  inspector: LOGIN_PATH,
  cashier: LOGIN_PATH,
};

export const roleLabel: Record<Role, string> = {
  admin: "Admin",
  inspector: "Inspector",
  cashier: "Cashier",
};
