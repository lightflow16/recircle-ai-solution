"use client";
import { createContext, useCallback, useContext, useMemo, useSyncExternalStore } from "react";
import type { Checkpoint } from "./types";
import { api } from "./api";

export type UserRole =
  | "leadership"
  | "returns_operations"
  | "store_associate"
  | "returns_assessor"
  | "quality"
  | "product_safety"
  | "merchandising"
  | "customer_service"
  | "customer"
  | "supplier"
  | "admin";

export interface User {
  username: string;
  name: string;
  role: UserRole;
  stakeholder: string;
  can_decide: Checkpoint[];
  can_create_returns: boolean;
  home: string;
  customer_id: string | null;
  store_id: string | null;
}

export interface Session {
  token: string;
  user: User;
  expires_at: string;
}

export interface DemoUser {
  username: string;
  password: string;
  name: string;
  role: UserRole;
  stakeholder: string;
  description: string;
  can_decide?: Checkpoint[];
}

export const SESSION_KEY = "recircle.session";
const SESSION_EVENT = "recircle-session";

export const USER_ROLE_LABEL: Record<UserRole, string> = {
  leadership: "Leadership",
  returns_operations: "Returns operations",
  store_associate: "Store associate",
  returns_assessor: "Returns assessor",
  quality: "Quality",
  product_safety: "Product safety",
  merchandising: "Merchandising",
  customer_service: "Customer service",
  customer: "Customer",
  supplier: "Supplier",
  admin: "Administrator",
};

/** Who may decide each checkpoint (mirrors backend/app/auth.py). */
export const CHECKPOINT_APPROVERS: Record<Checkpoint, string> = {
  "HC-CONDITION": "a returns assessor, quality or returns operations approver",
  "HC-SAFETY": "a product safety approver",
  "HC-DISPOSITION": "a merchandising or returns operations approver",
  "HC-DISPUTE": "a customer service approver",
};

export const READ_ONLY_ROLES: UserRole[] = ["leadership", "supplier"];

function parseSession(raw: string | null): Session | null {
  if (!raw) return null;
  try {
    const s = JSON.parse(raw) as Session;
    if (!s?.token || !s.user) return null;
    if (s.expires_at && new Date(s.expires_at).getTime() <= Date.now()) return null;
    return s;
  } catch {
    return null;
  }
}

/** Read the current (non-expired) session straight from storage. Safe outside React. */
export function readSession(): Session | null {
  if (typeof window === "undefined") return null;
  const s = parseSession(window.localStorage.getItem(SESSION_KEY));
  if (!s && window.localStorage.getItem(SESSION_KEY)) window.localStorage.removeItem(SESSION_KEY);
  return s;
}

// Set when the user presses "Sign out", so the guard sends them to a clean /login (no ?next=).
let signedOutByUser = false;
export function consumeSignOut(): boolean {
  const v = signedOutByUser;
  signedOutByUser = false;
  return v;
}

export function writeSession(s: Session | null) {
  if (typeof window === "undefined") return;
  if (s) window.localStorage.setItem(SESSION_KEY, JSON.stringify(s));
  else window.localStorage.removeItem(SESSION_KEY);
  window.dispatchEvent(new Event(SESSION_EVENT));
}

function subscribe(cb: () => void) {
  window.addEventListener("storage", cb);
  window.addEventListener(SESSION_EVENT, cb);
  const t = window.setInterval(cb, 30000); // re-check expiry
  return () => {
    window.removeEventListener("storage", cb);
    window.removeEventListener(SESSION_EVENT, cb);
    window.clearInterval(t);
  };
}

// Snapshot is the raw stored string (stable for equality); null when absent or expired.
function getSnapshot(): string | null {
  const raw = window.localStorage.getItem(SESSION_KEY);
  return parseSession(raw) ? raw : null;
}
// "pending" on the server and during hydration, so protected content never flashes.
const getServerSnapshot = (): string | null | undefined => undefined;

interface AuthValue {
  ready: boolean;
  session: Session | null;
  user: User | null;
  login: (username: string, password: string) => Promise<User>;
  logout: () => void;
}

const AuthContext = createContext<AuthValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const raw = useSyncExternalStore<string | null | undefined>(subscribe, getSnapshot, getServerSnapshot);
  const session = useMemo(() => (raw ? parseSession(raw) : null), [raw]);

  const login = useCallback(async (username: string, password: string) => {
    const s = await api.login(username, password);
    writeSession(s);
    return s.user;
  }, []);

  const logout = useCallback(() => {
    signedOutByUser = true;
    writeSession(null);
  }, []);

  const value = useMemo<AuthValue>(
    () => ({ ready: raw !== undefined, session, user: session?.user ?? null, login, logout }),
    [raw, session, login, logout],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}

export function isPublicPath(pathname: string) {
  return pathname === "/login" || pathname.startsWith("/track/") || pathname === "/track";
}

export function isCustomerPath(pathname: string) {
  return pathname === "/my-returns" || pathname.startsWith("/track/");
}

/** Only allow same-origin relative paths as post-login targets. */
export function safeNext(next: string | null | undefined, user: User): string {
  if (!next || !next.startsWith("/") || next.startsWith("//") || next.startsWith("/login")) return user.home || "/";
  if (user.role === "customer" && !isCustomerPath(next.split("?")[0])) return user.home || "/my-returns";
  return next;
}
