import type { Route } from "@/lib/types";
import { ROUTE_LABEL } from "@/lib/format";

const STYLE: Record<Route, { c: string; t: string }> = {
  resale: { c: "var(--color-resale)", t: "var(--color-resale-tint)" },
  repair: { c: "var(--color-repair)", t: "var(--color-repair-tint)" },
  supplier_return: { c: "var(--color-supplier)", t: "var(--color-supplier-tint)" },
  recycle: { c: "var(--color-recycle)", t: "var(--color-recycle-tint)" },
};

export function RouteShape({ route, size = 10, color }: { route: Route; size?: number; color?: string }) {
  const fill = color ?? STYLE[route]?.c ?? "currentColor";
  return (
    <svg width={size} height={size} viewBox="0 0 10 10" aria-hidden="true" style={{ fill, flex: "none" }}>
      {route === "resale" && <circle cx="5" cy="5" r="5" />}
      {route === "repair" && <path d="M5 0 10 5 5 10 0 5z" />}
      {route === "supplier_return" && <path d="M5 0 10 10H0z" />}
      {route === "recycle" && <rect width="10" height="10" />}
    </svg>
  );
}

export function routeColor(route: Route): string {
  return STYLE[route]?.c ?? "var(--color-charcoal)";
}
export function routeTint(route: Route): string {
  return STYLE[route]?.t ?? "var(--color-mist)";
}

export default function RouteMarker({
  route,
  blocked = false,
  size = "md",
  suffix,
}: {
  route: Route | null | undefined;
  blocked?: boolean;
  size?: "sm" | "md";
  suffix?: string;
}) {
  if (!route) return <span className="cap">–</span>;
  const s = STYLE[route];
  const label = ROUTE_LABEL[route] ?? route;
  if (blocked) {
    return (
      <span
        className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border border-blocked px-2.5 py-0.5 text-[13px] font-semibold text-blocked line-through"
        style={{ background: "var(--color-blocked-tint)" }}
        title={`${label}: blocked by safety gate`}
      >
        <RouteShape route={route} color="var(--color-blocked)" />
        {label}
      </span>
    );
  }
  return (
    <span
      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full font-semibold ${size === "sm" ? "px-2 py-px text-[12px]" : "px-2.5 py-0.5 text-[13px]"}`}
      style={{ background: s?.t, color: s?.c }}
    >
      <RouteShape route={route} />
      {label}
      {suffix ? <span className="font-normal">{suffix}</span> : null}
    </span>
  );
}
