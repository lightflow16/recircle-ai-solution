import type { AgentId, CaseStatus, Category, Checkpoint, Path, RefundStatus, Role, Route } from "./types";

const inrFmt = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });

export function inr(n: number | null | undefined): string {
  if (n === null || n === undefined || Number.isNaN(n)) return "–";
  const sign = n < 0 ? "−" : "";
  return `${sign}₹${inrFmt.format(Math.abs(Math.round(n)))}`;
}

export function num(n: number | null | undefined, digits = 0): string {
  if (n === null || n === undefined || Number.isNaN(n)) return "–";
  return new Intl.NumberFormat("en-IN", { maximumFractionDigits: digits, minimumFractionDigits: digits }).format(n);
}

export function pct(n: number | null | undefined, digits = 0): string {
  if (n === null || n === undefined || Number.isNaN(n)) return "–";
  return `${(n * 100).toFixed(digits)}%`;
}

export function usd(n: number | null | undefined, digits = 2): string {
  if (n === null || n === undefined || Number.isNaN(n)) return "–";
  return `$${n.toFixed(digits)}`;
}

export function date(s: string | null | undefined): string {
  if (!s) return "–";
  const d = new Date(s);
  if (Number.isNaN(d.getTime())) return s;
  return d.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}

export function dateTime(s: string | null | undefined): string {
  if (!s) return "–";
  const d = new Date(s);
  if (Number.isNaN(d.getTime())) return s;
  return d.toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", hour12: false });
}

export function time(s: string | null | undefined): string {
  if (!s) return "–";
  const d = new Date(s);
  if (Number.isNaN(d.getTime())) return s;
  return d.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false });
}

export function ageHours(s: string | null | undefined): number {
  if (!s) return 0;
  return Math.max(0, (Date.now() - new Date(s).getTime()) / 36e5);
}

export function ageLabel(s: string | null | undefined): string {
  const h = ageHours(s);
  if (h < 1) return `${Math.max(1, Math.round(h * 60))} min`;
  if (h < 48) return `${h.toFixed(h < 10 ? 1 : 0)} h`;
  return `${Math.round(h / 24)} d`;
}

export const ROUTE_LABEL: Record<Route, string> = {
  resale: "Resale",
  repair: "Repair",
  supplier_return: "Supplier return",
  recycle: "Recycle",
};

export const CATEGORY_LABEL: Record<Category, string> = {
  apparel: "Apparel",
  small_electronics: "Small electronics",
  homeware: "Homeware",
  personal_care: "Personal care",
};

export const PATH_LABEL: Record<Path, string> = {
  standard: "Standard path",
  agentic: "Agentic path",
  specialist: "Specialist path",
};

export const STATUS_LABEL: Record<CaseStatus, string> = {
  registered: "Registered",
  evaluating: "Evaluating",
  awaiting_evidence: "Awaiting evidence",
  awaiting_approval: "Awaiting approval",
  on_hold: "On hold",
  approved: "Approved",
  executing: "Executing",
  completed: "Completed",
};

export const REFUND_LABEL: Record<RefundStatus, string> = {
  pending_policy_check: "Pending policy check",
  eligible: "Eligible",
  issued: "Issued",
  referred_to_customer_service: "Referred to customer service",
};

export const ROLE_LABEL: Record<Role, string> = {
  returns_assessor: "Returns assessor",
  product_safety: "Product safety",
  merchandising: "Merchandising",
  returns_operations: "Returns operations",
  customer_service: "Customer service",
};

export const CHECKPOINT_LABEL: Record<Checkpoint, string> = {
  "HC-CONDITION": "Condition validation",
  "HC-SAFETY": "Safety and functional check",
  "HC-DISPOSITION": "Disposition approval",
  "HC-DISPUTE": "Dispute handling",
};

export const AGENT_LABEL: Record<AgentId, string> = {
  orchestrator: "Returns Orchestrator",
  customer_order: "Customer & Order Agent",
  product_inspection: "Product Inspection Agent",
  safety_compliance: "Safety & Compliance Agent",
  recovery_value: "Recovery Value Agent",
  recovery_routing: "Recovery Routing Agent",
  customer_experience: "Customer Experience Agent",
  router: "Product/return router",
  safety_gate: "Safety gate",
  refund_policy: "Refund policy service",
};

export function label<T extends string>(map: Record<T, string>, v: T | null | undefined): string {
  if (!v) return "–";
  return map[v] ?? humanize(v);
}

export function humanize(s: string | null | undefined): string {
  if (!s) return "–";
  const t = s.replace(/[_-]+/g, " ").trim();
  return t.charAt(0).toUpperCase() + t.slice(1);
}

export function isPast(s: string | null | undefined): boolean {
  if (!s) return false;
  return new Date(s).getTime() < Date.now();
}
