"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { LogOut, Menu, X } from "lucide-react";
import { useAuth, USER_ROLE_LABEL, type User } from "@/lib/auth";
import { api } from "@/lib/api";
import type { Meta } from "@/lib/types";
import { usd } from "@/lib/format";

const NAV: { href: string; label: string; show?: (u: User) => boolean }[] = [
  { href: "/", label: "Overview" },
  { href: "/returns/new", label: "Returns desk", show: (u) => u.can_create_returns },
  { href: "/returns", label: "Cases" },
  { href: "/review", label: "Review queue" },
  { href: "/customers", label: "Customers" },
  { href: "/products", label: "Products" },
  { href: "/policy", label: "Policy assistant" },
  { href: "/insights", label: "Insights" },
];

export default function TopBar() {
  const pathname = usePathname();
  const { user, logout } = useAuth();
  const nav = !user
    ? []
    : user.role === "customer"
      ? [{ href: "/my-returns", label: "My returns" }]
      : NAV.filter((n) => !n.show || n.show(user));
  const signOut = () => {
    setOpen(false);
    logout(); // AuthGate redirects to /login on protected routes
  };
  const [meta, setMeta] = useState<Meta | null>(null);
  const [down, setDown] = useState(false);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    let alive = true;
    const load = () =>
      api
        .meta()
        .then((m) => {
          if (!alive) return;
          setMeta(m);
          setDown(false);
        })
        .catch(() => alive && setDown(true));
    load();
    const t = setInterval(load, 20000);
    return () => {
      alive = false;
      clearInterval(t);
    };
  }, []);

  const isActive = (href: string) =>
    href === "/" ? pathname === "/" : href === "/returns" ? pathname === "/returns" || (/^\/returns\/(?!new)/.test(pathname)) : pathname.startsWith(href);

  if (pathname === "/login") return null;

  if (pathname.startsWith("/track")) {
    return (
      <header className="border-b border-rule bg-white">
        <div className="mx-auto flex h-14 max-w-[960px] items-center justify-between px-4">
          <span className="font-head text-[18px] text-black">ReCircle AI</span>
          {user ? (
            <span className="flex items-center gap-3 text-[13px]">
              {user.role === "customer" ? (
                <Link href="/my-returns" className="text-tone-blue hover:underline">
                  My returns
                </Link>
              ) : null}
              <span className="hidden text-secondary sm:inline">{user.name}</span>
              <button className="btn btn-secondary btn-sm" onClick={signOut}>
                Sign out
              </button>
            </span>
          ) : (
            <span className="cap">Return status</span>
          )}
        </div>
      </header>
    );
  }

  return (
    <header className="sticky top-0 z-40 bg-black text-white">
      <div className="mx-auto flex h-14 max-w-[1360px] items-center gap-6 px-4 md:px-8">
        <Link href={user?.home ?? "/"} className="font-head text-[19px] leading-none tracking-[.01em] text-white">
          ReCircle AI
        </Link>
        <nav aria-label="Main" className="hidden flex-1 items-center gap-1 lg:flex">
          {nav.map((n) => (
            <Link
              key={n.href}
              href={n.href}
              className={`relative px-2.5 py-4 text-[14px] leading-5 transition-colors ${isActive(n.href) ? "text-white" : "text-grey hover:text-white"}`}
              aria-current={isActive(n.href) ? "page" : undefined}
            >
              {n.label}
              {isActive(n.href) ? <span className="absolute inset-x-2.5 bottom-0 h-[3px] bg-tone-blue" /> : null}
            </Link>
          ))}
        </nav>
        <div className="ml-auto flex items-center gap-3 text-[12.5px] lg:ml-0">
          {user?.role === "customer" ? null : down ? (
            <span className="rounded-[4px] border border-blocked px-2 py-px text-[#F2A39B]" title="Start backend/run.sh">
              Backend offline
            </span>
          ) : meta ? (
            <>
              <span
                className={`rounded-[4px] border px-2 py-px ${meta.mode === "live" ? "border-tone-blue-light text-tone-blue-light" : "border-border-dark text-grey"}`}
                title={meta.models ? `Text ${meta.models.text} · Vision ${meta.models.vision} · Embed ${meta.models.embed}` : undefined}
              >
                {meta.mode === "live" ? "Live AI" : "Fallback mode"}
              </span>
              {meta.budget ? (
                <span className="hidden text-grey sm:inline" title="Model spend against hackathon budget">
                  {usd(meta.budget.spent_usd)} of {usd(meta.budget.limit_usd, 0)}
                </span>
              ) : null}
            </>
          ) : (
            <span className="text-grey">Connecting…</span>
          )}
          {user ? (
            <span className="flex items-center gap-3 border-l border-graphite pl-3">
              <span className="hidden text-right leading-4 md:block">
                <span className="block text-[13px] text-white">{user.name}</span>
                <span className="block text-[11.5px] text-grey">
                  {user.stakeholder} · {USER_ROLE_LABEL[user.role] ?? user.role}
                </span>
              </span>
              <button className="inline-flex items-center gap-1.5 rounded-full border border-graphite px-3 py-1 text-[13px] text-white hover:border-grey" onClick={signOut}>
                <LogOut size={14} aria-hidden />
                Sign out
              </button>
            </span>
          ) : null}
          <button className="p-2 text-white lg:hidden" aria-label={open ? "Close menu" : "Open menu"} aria-expanded={open} onClick={() => setOpen((o) => !o)}>
            {open ? <X size={20} /> : <Menu size={20} />}
          </button>
        </div>
      </div>
      {open ? (
        <nav aria-label="Main mobile" className="border-t border-graphite bg-black px-4 pb-3 lg:hidden">
          {nav.map((n) => (
            <Link key={n.href} href={n.href} onClick={() => setOpen(false)} className={`block py-2.5 text-[15px] ${isActive(n.href) ? "text-white" : "text-grey"}`}>
              {n.label}
            </Link>
          ))}
        </nav>
      ) : null}
    </header>
  );
}
