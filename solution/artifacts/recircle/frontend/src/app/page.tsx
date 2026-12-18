"use client";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { ArrowRight, Lock, ShieldAlert, UserCheck } from "lucide-react";
import { api } from "@/lib/api";
import { useApi } from "@/lib/useApi";
import { useAuth } from "@/lib/auth";
import { ROUTES } from "@/lib/types";
import { ROUTE_LABEL, inr, num, pct } from "@/lib/format";
import { Container, Stripe } from "@/components/PageHeader";
import Reveal from "@/components/Reveal";
import KpiTile from "@/components/KpiTile";
import { RouteShape, routeColor, routeTint } from "@/components/RouteMarker";
import Stamp from "@/components/Stamp";
import { ErrorState, Skeleton } from "@/components/States";

const STAGES = [
  {
    key: "intake",
    eyebrow: "1 · Intake",
    title: "Every return becomes one case record",
    body: "Store desks and the e-commerce returns centre register the return against the order, SKU and customer. A category checklist, photos and the customer’s words are captured once. Missing mandatory evidence puts the case in awaiting evidence; nothing is guessed.",
  },
  {
    key: "router",
    eyebrow: "2 · Product and return router",
    title: "A deterministic router chooses the path",
    body: "Clear, low-risk returns take the standard path under rules and delegated authority. Ambiguous condition goes to the agentic path. Safety-relevant products, recalls and disputes go to the specialist path.",
  },
  {
    key: "agents",
    eyebrow: "3 · Agents",
    title: "The Returns Orchestrator delegates to five agents",
    body: "Customer & Order checks the purchase and return window. Product Inspection grades condition with a confidence score. Safety & Compliance explains the rule engine’s blocked routes. Recovery Value compares the four routes with deterministic numbers. The orchestrator recommends and states its rationale.",
  },
  {
    key: "people",
    eyebrow: "4 · Human checkpoints",
    title: "Named people decide where it matters",
    body: "A returns assessor validates low-confidence or conflicting condition. A product safety specialist performs mandatory physical, functional or hygiene checks. Returns operations or merchandising approve non-standard and high-value dispositions. Customer service handles disputes.",
  },
  {
    key: "routes",
    eyebrow: "5 · Recovery",
    title: "The item goes to its best safe route",
    body: "Recovery Routing books the transfer in the warehouse, ERP, supplier portal or recycler (simulated here). Customer Experience drafts the customer message citing the evidence used. Every step is written to the audit trail.",
  },
];

const AGENTS = [
  ["Returns Orchestrator", "Plans, delegates, recommends"],
  ["Customer & Order", "Purchase, window, customer flags"],
  ["Product Inspection", "Grade A–D with confidence"],
  ["Safety & Compliance", "Explains rule-engine blocks"],
  ["Recovery Value", "Net value by route"],
  ["Recovery Routing", "Books the physical move"],
  ["Customer Experience", "Evidence-based message"],
];

export default function Overview() {
  const dash = useApi(() => api.dashboard(), []);
  const canCreate = !!useAuth().user?.can_create_returns;
  const [active, setActive] = useState(0);
  const stepRefs = useRef<(HTMLDivElement | null)[]>([]);

  useEffect(() => {
    const io = new IntersectionObserver(
      (entries) => {
        for (const e of entries) {
          if (e.isIntersecting) setActive(Number((e.target as HTMLElement).dataset.idx));
        }
      },
      { rootMargin: "-45% 0px -45% 0px" },
    );
    stepRefs.current.forEach((el) => el && io.observe(el));
    return () => io.disconnect();
  }, []);

  const k = dash.data?.kpis;

  return (
    <>
      {/* Hero */}
      <section className="bg-black text-white">
        <Container className="grid gap-12 pb-20 pt-16 lg:grid-cols-[1.25fr_1fr] lg:pb-28 lg:pt-24">
          <div className="animate-fade-up">
            <Stripe className="mb-8" />
            <p className="mb-3 text-[13px] uppercase tracking-[.08em] text-grey">Retail returns-to-resale · Case B</p>
            <h1 className="text-[44px] leading-[52px] text-white md:text-[56px] md:leading-[64px]">ReCircle AI</h1>
            <p className="mt-5 max-w-[56ch] text-[18px] leading-7 text-[#C9CACD]">
              A product- and return-aware hybrid AI that assesses every returned item, recommends its best safe recovery route and leaves safety, disposition and refund decisions with accountable people.
            </p>
            <div className="mt-9 flex flex-wrap gap-3">
              {canCreate ? (
                <Link href="/returns/new" className="btn btn-primary">
                  Start a return <ArrowRight size={16} aria-hidden />
                </Link>
              ) : null}
              <Link href="/review" className="btn btn-dark">
                Open review queue
              </Link>
            </div>
          </div>
          <dl className="grid content-end gap-0 self-end border-t border-graphite">
            {[
              ["80 stores + e-commerce", "One returns process across every channel"],
              ["~14,000 returns a week", "Each needs a condition, a route and a refund"],
              ["24% incomplete evidence", "About 3,360 items a week arrive with incomplete or inconsistent condition information"],
            ].map(([a, b], i) => (
              <div key={a} className="animate-fade-up border-b border-graphite py-5" style={{ animationDelay: `${150 + i * 120}ms` }}>
                <dt className="font-head text-[28px] leading-9 text-white">{a}</dt>
                <dd className="mt-1 text-[14px] text-grey">{b}</dd>
              </div>
            ))}
          </dl>
        </Container>
      </section>

      {/* Live KPIs */}
      <section className="bg-charcoal py-10 text-white">
        <Container>
          <div className="mb-4 flex flex-wrap items-baseline justify-between gap-2">
            <h2 className="text-[20px] text-white">Live from the case records</h2>
            <Link href="/insights" className="text-[14px] text-tone-blue-light hover:underline">
              Open insights
            </Link>
          </div>
          {dash.error ? (
            <ErrorState error={dash.error} onRetry={dash.reload} />
          ) : !k ? (
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              {[0, 1, 2, 3].map((i) => (
                <Skeleton key={i} className="h-28 opacity-20" />
              ))}
            </div>
          ) : (
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              <KpiTile dark label="Assessor agreement" value={pct(k.assessor_agreement)} target="Target ≥90%" status={k.assessor_agreement >= 0.9 ? "met" : "not_met"} />
              <KpiTile dark label="Evidence complete at intake" value={pct(k.evidence_complete_rate)} target="Baseline 76%, target ≥90%" status={k.evidence_complete_rate >= 0.9 ? "met" : "not_met"} />
              <KpiTile dark label="Recovery value" value={inr(k.recovery_value_inr)} sub={`${k.recovery_uplift_pct >= 0 ? "+" : ""}${num(k.recovery_uplift_pct, 1)}% vs speed-first routing`} />
              <KpiTile dark label="Unsafe items resold" value={num(k.unsafe_resale)} target="Must be 0" status={k.unsafe_resale === 0 ? "met" : "not_met"} />
            </div>
          )}
        </Container>
      </section>

      {/* Scroll-told architecture */}
      <section className="bg-mist">
        <Container className="py-20">
          <Reveal>
            <p className="eyebrow">Selected architecture · Option 3</p>
            <h2 className="mt-2 max-w-[28ch] text-[34px] leading-[42px] text-black">Product- and return-aware hybrid AI</h2>
            <p className="mt-3 max-w-[70ch] text-[16px] leading-6 text-secondary">
              Not every return needs an agent. A router sends each return to the cheapest path that is still safe, and agents work only where judgement is needed.
            </p>
          </Reveal>
          <div className="mt-12 grid gap-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
            <div className="lg:sticky lg:top-24 lg:self-start">
              <FlowDiagram active={active} />
            </div>
            <div className="grid gap-[30vh] pb-[20vh] pt-[5vh]">
              {STAGES.map((s, i) => (
                <div
                  key={s.key}
                  data-idx={i}
                  ref={(el) => {
                    stepRefs.current[i] = el;
                  }}
                  className={`rounded-[8px] border bg-white p-6 transition-all duration-500 ${active === i ? "border-tone-blue opacity-100" : "border-rule opacity-60"}`}
                >
                  <p className="eyebrow">{s.eyebrow}</p>
                  <h3 className="mt-2 text-[22px] leading-[30px] text-black">{s.title}</h3>
                  <p className="mt-2 text-[15px] leading-6">{s.body}</p>
                </div>
              ))}
            </div>
          </div>
        </Container>
      </section>

      {/* Agents */}
      <section className="bg-white">
        <Container className="py-20">
          <Reveal>
            <h2 className="text-[30px] leading-[38px] text-black">Seven agents, three rule engines</h2>
            <p className="mt-2 max-w-[70ch] text-secondary">The router, the safety gate and the refund policy service are deterministic. Agents explain and recommend; they cannot override them.</p>
          </Reveal>
          <ul className="mt-8 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {AGENTS.map(([n, d], i) => (
              <Reveal as="li" key={n} delay={i * 60} className={`rounded-[8px] border p-4 ${i === 0 ? "border-charcoal bg-charcoal text-white" : "border-rule bg-white"}`}>
                <p className={`font-head text-[17px] ${i === 0 ? "text-white" : "text-black"}`}>{n}</p>
                <p className={`mt-1 text-[13.5px] ${i === 0 ? "text-grey" : "text-secondary"}`}>{d}</p>
              </Reveal>
            ))}
            {[
              ["Product/return router", "Standard, agentic or specialist"],
              ["Safety gate", "Blocks unsafe routes by rule"],
              ["Refund policy service", "Refund from order and window only"],
            ].map(([n, d], i) => (
              <Reveal as="li" key={n} delay={(i + 7) * 60} className="rounded-[8px] border border-dashed border-charcoal bg-mist p-4">
                <p className="font-head text-[17px] text-black">{n}</p>
                <p className="mt-1 text-[13.5px] text-secondary">{d} · deterministic</p>
              </Reveal>
            ))}
          </ul>
        </Container>
      </section>

      {/* Safeguards */}
      <section className="bg-black text-white">
        <Container className="py-20">
          <Reveal>
            <h2 className="text-[30px] leading-[38px] text-white">Non-negotiable safeguards</h2>
          </Reveal>
          <div className="mt-8 grid gap-4 md:grid-cols-3">
            {[
              [ShieldAlert, "AI does not certify safety", "Opened electronics, broken personal care seals and hygiene-sensitive apparel need a named product safety specialist. The safety gate’s blocked routes cannot be overridden; the decision service rejects them."],
              [Lock, "AI does not touch refunds", "Refund entitlement comes from the refund policy service using order data and the return window only. The disposition route never changes the refund."],
              [UserCheck, "People own the decision", "Low confidence, evidence conflicts, non-standard paths, values above ₹5,000 and disputes all wait for a human. Every decision is bound to the case version and audited."],
            ].map(([Icon, t, b], i) => {
              const I = Icon as typeof Lock;
              return (
                <Reveal key={t as string} delay={i * 100} className="rounded-[8px] border border-graphite bg-charcoal p-6">
                  <I size={22} className="text-tone-blue-light" aria-hidden />
                  <p className="mt-4 font-head text-[19px] text-white">{t as string}</p>
                  <p className="mt-2 text-[14px] leading-[22px] text-grey">{b as string}</p>
                </Reveal>
              );
            })}
          </div>
          <Reveal className="mt-12 flex flex-wrap items-center gap-6 rounded-[8px] border border-graphite p-6">
            <p className="flex-1 text-[16px] text-[#C9CACD]">Walk a return through the desk, watch the agents work, then approve it as a returns assessor.</p>
            {canCreate ? (
              <Link href="/returns/new" className="btn btn-primary">
                Start a return <ArrowRight size={16} aria-hidden />
              </Link>
            ) : null}
            <Link href="/review" className="btn btn-dark">
              Open review queue
            </Link>
          </Reveal>
        </Container>
      </section>
    </>
  );
}

function FlowDiagram({ active }: { active: number }) {
  const on = (i: number | number[]) => (Array.isArray(i) ? i.includes(active) : active === i);
  const box = (i: number | number[]) =>
    `rounded-[8px] border px-3 py-2.5 text-center transition-all duration-500 ${on(i) ? "border-tone-blue bg-tone-blue-tint text-black" : "border-rule bg-white text-secondary"}`;
  return (
    <div className="panel p-5" aria-label="Hybrid architecture flow" role="img">
      <div className="grid gap-3">
        <div className={box(0)}>
          <p className="font-head text-[15px]">Return registered</p>
          <p className="text-[12px]">Store desk · e-commerce</p>
        </div>
        <Arrow on={active >= 1} />
        <div className={`${box(1)} !border-charcoal ${on(1) ? "" : "!bg-white"} border-dashed`}>
          <p className="font-head text-[15px]">Product/return router</p>
          <p className="text-[12px]">Deterministic rules</p>
        </div>
        <Arrow on={active >= 2} />
        <div className="grid grid-cols-3 gap-2">
          {[
            ["Standard", "Rules, DA-01"],
            ["Agentic", "Orchestrated agents"],
            ["Specialist", "Safety, recall, dispute"],
          ].map(([a, b], i) => (
            <div key={a} className={box(i === 1 ? [2] : [1, 2])}>
              <p className="font-head text-[14px]">{a}</p>
              <p className="text-[11.5px]">{b}</p>
            </div>
          ))}
        </div>
        <Arrow on={active >= 3} />
        <div className={`${box(3)} flex flex-wrap items-center justify-center gap-3 py-4`}>
          {["HC-CONDITION", "HC-SAFETY", "HC-DISPOSITION", "HC-DISPUTE"].map((c) => (
            <span key={c} className={`transition-opacity duration-500 ${on(3) ? "opacity-100" : "opacity-50"}`}>
              <Stamp pending={active < 3} title={c} />
            </span>
          ))}
        </div>
        <Arrow on={active >= 4} />
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          {ROUTES.map((r) => (
            <div
              key={r}
              className="flex items-center justify-center gap-2 rounded-full px-2 py-2 text-[13px] font-semibold transition-all duration-500"
              style={{ background: on(4) ? routeTint(r) : "#fff", color: on(4) ? routeColor(r) : "var(--color-secondary)", border: `1px solid ${on(4) ? routeColor(r) : "var(--color-rule)"}` }}
            >
              <RouteShape route={r} color={on(4) ? undefined : "var(--color-grey)"} /> {ROUTE_LABEL[r]}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

function Arrow({ on }: { on: boolean }) {
  return (
    <div className="flex justify-center" aria-hidden>
      <span className={`h-5 w-px transition-colors duration-500 ${on ? "bg-tone-blue" : "bg-border-dark"}`} />
    </div>
  );
}
