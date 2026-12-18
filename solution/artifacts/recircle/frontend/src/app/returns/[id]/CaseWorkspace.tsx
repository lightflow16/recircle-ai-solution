"use client";
/* eslint-disable @next/next/no-img-element */
import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AlertTriangle, ExternalLink, Lock, Play, RotateCcw } from "lucide-react";
import { api, mediaUrl } from "@/lib/api";
import { useApi } from "@/lib/useApi";
import type { AgentId, CaseStatus, HumanTask, ReturnCase, RunEvent } from "@/lib/types";
import {
  AGENT_LABEL,
  CATEGORY_LABEL,
  CHECKPOINT_LABEL,
  REFUND_LABEL,
  ROLE_LABEL,
  ROUTE_LABEL,
  date,
  dateTime,
  humanize,
  inr,
  num,
  pct,
  time,
  usd,
} from "@/lib/format";
import { Container, Stripe } from "@/components/PageHeader";
import StatusChip, { Chip, RefundChip } from "@/components/StatusChip";
import PathBadge, { ModeBadge } from "@/components/PathBadge";
import RouteMarker, { RouteShape, routeColor } from "@/components/RouteMarker";
import GradeFrame from "@/components/GradeFrame";
import Stamp from "@/components/Stamp";
import Money from "@/components/Money";
import ProductImage from "@/components/ProductImage";
import Timeline, { BASE_STEPS, type TimelineStep } from "@/components/Timeline";
import DecisionForm from "@/components/DecisionForm";
import { READ_ONLY_ROLES, useAuth } from "@/lib/auth";
import { ErrorState, LoadingBlock, Skeleton } from "@/components/States";

const ORDER: AgentId[] = [...BASE_STEPS, "orchestrator", "recovery_routing", "customer_experience"];

function stepsFromRuns(c: ReturnCase): TimelineStep[] {
  const runs = [...(c.agent_runs ?? [])].sort((a, b) => a.step - b.step || (a.started_at ?? "").localeCompare(b.started_at ?? ""));
  // keep the latest run per agent
  const byAgent = new Map<AgentId, TimelineStep>();
  for (const r of runs) byAgent.set(r.agent, { agent: r.agent, step: r.step, title: r.title, state: "done", run: r });
  return [...byAgent.values()].sort((a, b) => ORDER.indexOf(a.agent) - ORDER.indexOf(b.agent));
}

function Section({ id, title, aside, children }: { id?: string; title: string; aside?: React.ReactNode; children: React.ReactNode }) {
  return (
    <section id={id} className="panel scroll-mt-20">
      <div className="panel-head">
        <h2>{title}</h2>
        {aside}
      </div>
      <div className="panel-body">{children}</div>
    </section>
  );
}

export default function CaseWorkspace() {
  const params = useParams<{ id: string }>();
  const id = decodeURIComponent(params.id);
  const search = useSearchParams();
  const router = useRouter();
  const { data: c, error, loading, reload, setData } = useApi(() => api.returnCase(id), [id]);
  const { user: me } = useAuth();
  const readOnly = !!me && READ_ONLY_ROLES.includes(me.role);

  const [steps, setSteps] = useState<TimelineStep[]>([]);
  const [liveTasks, setLiveTasks] = useState<HumanTask[]>([]);
  const [liveStatus, setLiveStatus] = useState<CaseStatus | null>(null);
  const [running, setRunning] = useState(false);
  const [runError, setRunError] = useState<string | null>(null);
  const esRef = useRef<EventSource | null>(null);
  const doneRef = useRef(false);
  const autoRef = useRef(false);

  const handle = useCallback(
    (ev: RunEvent) => {
      switch (ev.type) {
        case "agent_start":
          setSteps((prev) => {
            const idx = ORDER.indexOf(ev.agent);
            const next = prev.map((s) =>
              s.state === "pending" && ORDER.indexOf(s.agent) < idx && s.agent !== ev.agent ? { ...s, state: "skipped" as const } : s,
            );
            const i = next.findIndex((s) => s.agent === ev.agent);
            const item: TimelineStep = { agent: ev.agent, title: ev.title, step: ev.step, state: "running" };
            if (i >= 0) next[i] = { ...next[i], ...item };
            else next.push(item);
            return next;
          });
          break;
        case "agent_done":
          setSteps((prev) => {
            const i = prev.findIndex((s) => s.agent === ev.agent);
            const item: TimelineStep = { agent: ev.agent, title: ev.run?.title, step: ev.run?.step, state: "done", run: ev.run };
            if (i >= 0) {
              const next = [...prev];
              next[i] = item;
              return next;
            }
            return [...prev, item];
          });
          break;
        case "checkpoint":
          setLiveTasks((prev) => (prev.some((t) => t.id === ev.task.id) ? prev : [...prev, ev.task]));
          break;
        case "status":
          setLiveStatus(ev.status);
          break;
        case "complete":
          doneRef.current = true;
          esRef.current?.close();
          setData(ev.case);
          setRunning(false);
          setSteps([]);
          setLiveTasks([]);
          setLiveStatus(null);
          break;
        case "error":
          setRunError(ev.message || "The run reported an error.");
          break;
      }
    },
    [setData],
  );

  const startRun = useCallback(() => {
    esRef.current?.close();
    doneRef.current = false;
    setRunError(null);
    setLiveTasks([]);
    setLiveStatus("evaluating");
    setRunning(true);
    setSteps([
      ...BASE_STEPS.map((a, i) => ({ agent: a, step: i + 1, state: "pending" as const })),
      { agent: "orchestrator", step: 6, state: "pending" as const },
    ]);
    const es = new EventSource(api.runUrl(id));
    esRef.current = es;
    es.onmessage = (m) => {
      try {
        handle(JSON.parse(m.data) as RunEvent);
      } catch {
        /* ignore malformed */
      }
    };
    es.onerror = () => {
      es.close();
      if (!doneRef.current) {
        setRunning(false);
        setRunError("The assessment stream closed before completion. Reloaded the latest case state.");
        reload();
        setSteps([]);
      }
    };
  }, [handle, id, reload]);

  useEffect(() => {
    if (autoRef.current) return;
    if (search.get("run") === "1") {
      autoRef.current = true;
      Promise.resolve().then(startRun);
      router.replace(`/returns/${encodeURIComponent(id)}`, { scroll: false });
    }
  }, [search, startRun, router, id]);

  const displaySteps = steps.length ? steps : c ? stepsFromRuns(c) : [];
  const displayTasks = running ? liveTasks : (c?.tasks ?? []);
  const status = running ? liveStatus : (c?.status ?? null);

  if (error && !c) {
    return (
      <Container className="py-10">
        <ErrorState error={error} onRetry={reload} />
      </Container>
    );
  }

  return (
    <>
      <Header c={c} loading={loading && !c} status={status} />
      <Container className="grid gap-6 py-8 lg:grid-cols-[minmax(0,1fr)_440px]">
        <aside className="lg:order-2">
          <div className="panel lg:sticky lg:top-[72px]">
            <div className="panel-head">
              <h2>Agent orchestration</h2>
              {readOnly ? <span className="cap">Read-only</span> : <button className="btn btn-secondary btn-sm" onClick={startRun} disabled={running || !c}>
                {running ? "Running…" : c?.agent_runs?.length ? (<><RotateCcw size={14} aria-hidden /> Re-run</>) : (<><Play size={14} aria-hidden /> Run assessment</>)}
              </button>}
            </div>
            <div className="panel-body max-h-none lg:max-h-[calc(100vh-150px)] lg:overflow-y-auto" data-lenis-prevent>
              {displaySteps.length || running ? (
                <Timeline steps={displaySteps} checkpoints={displayTasks} status={status} path={c?.path ?? null} live={running} error={runError} />
              ) : c ? (
                <div className="grid gap-3 text-[14px]">
                  <p className="text-secondary">No assessment has run for this case version yet.</p>
                  {readOnly ? null : (
                    <button className="btn btn-primary" onClick={startRun}>
                      <Play size={16} aria-hidden /> Run assessment
                    </button>
                  )}
                  {runError ? <p className="text-blocked">{runError}</p> : null}
                </div>
              ) : (
                <LoadingBlock rows={6} />
              )}
            </div>
          </div>
        </aside>

        <div className="grid min-w-0 content-start gap-6 lg:order-1">
          {!c ? (
            <div className="panel panel-body">
              <LoadingBlock rows={8} />
            </div>
          ) : (
            <Passport c={c} running={running} onCase={setData} onAddedEvidence={(nc) => { setData(nc); startRun(); }} />
          )}
        </div>
      </Container>
    </>
  );
}

function Header({ c, loading, status }: { c: ReturnCase | undefined; loading: boolean; status: CaseStatus | null }) {
  return (
    <div className="bg-black text-white">
      <Container className="pb-7 pt-7">
        <Stripe className="mb-4" />
        <div className="flex flex-wrap items-start gap-6">
          {c ? <ProductImage src={c.product?.image} alt={c.product_name} className="h-28 w-28 flex-none border-graphite" /> : <Skeleton className="h-28 w-28 opacity-20" />}
          <div className="min-w-0 flex-1">
            <p className="text-[12px] uppercase tracking-[.06em] text-grey">Item passport</p>
            {loading || !c ? (
              <Skeleton className="mt-2 h-9 w-80 opacity-20" />
            ) : (
              <>
                <h1 className="text-[28px] leading-9 text-white md:text-[34px] md:leading-[42px]">
                  {c.id} <span className="text-grey">·</span> {c.product_name}
                </h1>
                <div className="mt-3 flex flex-wrap items-center gap-2">
                  <StatusChip status={status} />
                  <PathBadge path={c.path} />
                  {c.final_route ? <RouteMarker route={c.final_route} suffix=" final" /> : c.proposed_route ? <RouteMarker route={c.proposed_route} suffix=" proposed" /> : null}
                  <span className="text-[12.5px] text-grey">Case version {c.case_version}</span>
                </div>
              </>
            )}
          </div>
          {c ? (
            <div className="flex flex-wrap gap-2">
              <Link href={`/track/${encodeURIComponent(c.id)}`} className="btn btn-dark btn-sm">
                Customer view <ExternalLink size={14} aria-hidden />
              </Link>
            </div>
          ) : null}
        </div>
        {c ? (
          <dl className="mt-6 grid grid-cols-2 gap-x-6 gap-y-3 border-t border-graphite pt-5 text-[13.5px] sm:grid-cols-3 lg:grid-cols-6">
            {[
              ["Customer", <Link key="c" className="text-tone-blue-light hover:underline" href={`/customers/${c.customer_id}`}>{c.customer_name}</Link>],
              ["Order", c.order?.id ?? "–"],
              ["SKU", <Link key="s" className="text-tone-blue-light hover:underline" href={`/products?sku=${encodeURIComponent(c.sku)}`}>{c.sku}</Link>],
              ["Category", CATEGORY_LABEL[c.category] ?? c.category],
              ["Store", `${c.store_name}${c.store?.city ? `, ${c.store.city}` : ""}`],
              ["Channel", c.channel === "ecommerce" ? "E-commerce" : "Store"],
              ["Price paid", inr(c.price)],
              ["Reason", humanize(c.reason_code)],
              ["Registered", dateTime(c.created_at)],
              ["Order date", date(c.order?.order_date)],
              ["Supplier", c.product?.supplier_name ?? "–"],
              ["Refund", REFUND_LABEL[c.refund_status] ?? humanize(c.refund_status)],
            ].map(([k, v], i) => (
              <div key={i} className="min-w-0">
                <dt className="text-[12px] text-grey">{k}</dt>
                <dd className="truncate text-white">{v}</dd>
              </div>
            ))}
          </dl>
        ) : null}
      </Container>
    </div>
  );
}

function Passport({
  c,
  running,
  onCase,
  onAddedEvidence,
}: {
  c: ReturnCase;
  running: boolean;
  onCase: (c: ReturnCase) => void;
  onAddedEvidence: (c: ReturnCase) => void;
}) {
  const { user: me } = useAuth();
  const readOnly = !!me && READ_ONLY_ROLES.includes(me.role);
  const runs = c.agent_runs ?? [];
  const latest = (a: AgentId) => [...runs].reverse().find((r) => r.agent === a);
  const insp = latest("product_inspection")?.output ?? {};
  const co = latest("customer_order")?.output ?? {};
  const rv = latest("recovery_value")?.output ?? {};
  const cx = latest("customer_experience")?.output ?? {};
  const blocked = c.safety?.blocked_routes ?? [];
  const openTasks = (c.tasks ?? []).filter((t) => t.status === "open");
  const doneTasks = (c.tasks ?? []).filter((t) => t.status !== "open");

  return (
    <>
      {/* Recommendation summary */}
      {c.recommendation || c.final_route ? (
        <section className="panel overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-6 p-5">
            <div className="flex items-center gap-5">
              <GradeFrame grade={c.grade} confidence={c.confidence} />
              <div>
                <p className="eyebrow">{c.final_route ? "Final route" : "Orchestrator recommendation"}</p>
                <div className="mt-1 flex flex-wrap items-center gap-2">
                  <RouteMarker route={c.final_route ?? c.recommendation?.route} />
                  {c.recommendation?.location ? <span className="cap">at {c.recommendation.location}</span> : null}
                </div>
                {c.recommendation?.rationale ? <p className="mt-2 max-w-[70ch] text-[14px] leading-[21px]">{c.recommendation.rationale}</p> : null}
                {c.recommendation ? <p className="cap mt-1">Recommendation confidence {pct(c.recommendation.confidence)}</p> : null}
              </div>
            </div>
            <div className="flex flex-wrap gap-3">
              {(c.approvals ?? []).filter((a) => a.valid !== false).length ? (
                (c.approvals ?? []).filter((a) => a.valid !== false).slice(-2).map((a) => <Stamp key={a.id} title={a.decision === "reject" ? "Rejected" : "Approved"} sub={`${a.approver.split(" (")[0]} · ${a.checkpoint}`} />)
              ) : openTasks.length ? (
                <Stamp pending title="Pending approval" sub={`${openTasks.length} checkpoint${openTasks.length > 1 ? "s" : ""} open`} />
              ) : null}
            </div>
          </div>
        </section>
      ) : null}

      {/* Evidence */}
      <Section
        id="evidence"
        title="Evidence"
        aside={c.evidence_complete ? <Chip tone="approved">Evidence complete</Chip> : <Chip tone="review">Evidence incomplete</Chip>}
      >
        {!readOnly && !c.evidence_complete && (c.missing_evidence ?? []).length ? (
          <MissingEvidence c={c} disabled={running} onAdded={onAddedEvidence} />
        ) : null}
        <EvidenceView c={c} />
      </Section>

      {/* Customer and order checks */}
      {Object.keys(co).length ? (
        <Section title="Customer and order checks" aside={<ModeBadge mode={latest("customer_order")?.mode} />}>
          <div className="grid gap-4 md:grid-cols-2">
            <dl className="kv">
              <dt>Order valid</dt>
              <dd>{co.order_valid ? "Yes" : "No"}</dd>
              <dt>SKU matches</dt>
              <dd>{co.sku_match ? "Yes" : "No"}</dd>
              <dt>Return window</dt>
              <dd>
                {co.within_return_window ? "Within window" : "Outside window"}
                {co.days_since_purchase !== undefined ? ` · ${co.days_since_purchase} days since purchase` : ""}
              </dd>
              <dt>Policy</dt>
              <dd>{co.policy_ref ?? "–"}</dd>
              <dt>Reason theme</dt>
              <dd>{co.reason_theme ? humanize(co.reason_theme) : "–"}</dd>
            </dl>
            <div>
              <p className="field-label mb-1">Customer flags</p>
              {(co.customer_flags ?? []).length ? (
                <ul className="flex flex-wrap gap-1.5">
                  {(co.customer_flags as string[]).map((f) => (
                    <li key={f}>
                      <Chip tone="review">{humanize(f)}</Chip>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="cap">No flags</p>
              )}
              <p className="cap mt-3">Reason given: “{c.reason_text || "–"}”</p>
            </div>
          </div>
        </Section>
      ) : null}

      {/* Router */}
      {c.router ? (
        <Section title="Product and return router" aside={<span className="cap">Rule {c.router.rule_id}</span>}>
          <div className="flex flex-wrap items-start gap-4">
            <PathBadge path={c.router.path} />
            <ul className="grid flex-1 gap-1 text-[14px]">
              {(c.router.reasons ?? []).map((r, i) => (
                <li key={i} className="flex gap-2">
                  <span className="text-secondary">{i + 1}.</span>
                  {r}
                </li>
              ))}
            </ul>
          </div>
        </Section>
      ) : null}

      {/* Inspection */}
      {c.grade || Object.keys(insp).length ? (
        <Section title="Product inspection" aside={<ModeBadge mode={latest("product_inspection")?.mode} />}>
          <div className="grid gap-6 md:grid-cols-[auto_1fr]">
            <GradeFrame grade={c.grade ?? insp.grade} confidence={c.confidence ?? insp.confidence} size="lg" showLabel />
            <div className="grid gap-4">
              <div>
                <p className="field-label mb-1">Findings</p>
                <ul className="grid gap-1 text-[14px]">
                  {((insp.findings as string[]) ?? []).map((f, i) => (
                    <li key={i} className="flex gap-2">
                      <span aria-hidden className="mt-2 h-1 w-1 flex-none rounded-full bg-charcoal" />
                      {f}
                    </li>
                  ))}
                  {!(insp.findings ?? []).length ? <li className="cap">No findings recorded</li> : null}
                </ul>
              </div>
              {(insp.conflicts ?? []).length ? (
                <div className="rounded-[4px] border border-repair bg-repair-tint p-3 text-[13.5px]">
                  <p className="font-semibold text-repair">Evidence conflicts</p>
                  <ul className="mt-1 grid gap-1">
                    {(insp.conflicts as string[]).map((f, i) => (
                      <li key={i}>{f}</li>
                    ))}
                  </ul>
                </div>
              ) : null}
              {(c.confidence ?? insp.confidence ?? 1) < 0.8 ? (
                <p className="cap">Confidence below 0.80 threshold: a trained returns assessor validates condition (HC-CONDITION).</p>
              ) : null}
              {insp.evidence_request ? <p className="text-[13.5px]"><span className="font-semibold">Evidence request:</span> {insp.evidence_request}</p> : null}
            </div>
          </div>
        </Section>
      ) : null}

      {/* Safety */}
      {c.safety ? (
        <Section
          title="Safety gate"
          aside={c.safety.quarantine ? <Chip tone="blocked">Quarantine</Chip> : blocked.length ? <Chip tone="blocked">{blocked.length} route{blocked.length > 1 ? "s" : ""} blocked</Chip> : <Chip>No routes blocked</Chip>}
        >
          <div className="grid gap-5">
            <div className="flex flex-wrap gap-2">
              {(["resale", "repair", "supplier_return", "recycle"] as const).map((r) => (
                <RouteMarker key={r} route={r} blocked={blocked.includes(r)} />
              ))}
            </div>
            {(c.safety.required_checks ?? []).length ? (
              <div>
                <p className="field-label mb-1">Required human checks</p>
                <ul className="grid gap-1 text-[14px]">
                  {c.safety.required_checks.map((r) => (
                    <li key={r} className="flex items-center gap-2">
                      <Lock size={14} className="text-charcoal" aria-hidden /> {humanize(r)}
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
            <div className="overflow-x-auto">
              <table className="data">
                <thead>
                  <tr>
                    <th>Rule</th>
                    <th>Version</th>
                    <th>Text</th>
                  </tr>
                </thead>
                <tbody>
                  {(c.safety.rules_applied ?? []).map((r) => (
                    <tr key={r.id + r.version}>
                      <td className="whitespace-nowrap font-semibold">{r.id}</td>
                      <td className="whitespace-nowrap">{r.version}</td>
                      <td>{r.text}</td>
                    </tr>
                  ))}
                  {!(c.safety.rules_applied ?? []).length ? (
                    <tr>
                      <td colSpan={3} className="cap">
                        No rules applied
                      </td>
                    </tr>
                  ) : null}
                </tbody>
              </table>
            </div>
            <p className="cap">Blocked routes come from the deterministic rule engine. Agents explain rules but cannot unblock a route; the decision service rejects blocked routes.</p>
          </div>
        </Section>
      ) : null}

      {/* Recovery value */}
      {(c.valuations ?? []).length ? (
        <Section title="Recovery value by route" aside={<ModeBadge mode={latest("recovery_value")?.mode} />}>
          <Valuations c={c} />
          {rv.explanation ? <p className="mt-4 text-[14px] leading-[21px]">{rv.explanation}</p> : null}
        </Section>
      ) : null}

      {/* Checkpoints */}
      {(c.tasks ?? []).length ? (
        <Section id="checkpoints" title="Human checkpoints" aside={<span className="cap">{openTasks.length} open · {doneTasks.length} closed</span>}>
          <div className="grid gap-4">
            {openTasks.map((t) => (
              <div key={t.id} className="grid gap-3 rounded-[8px] border border-charcoal p-4">
                <div className="flex flex-wrap items-start gap-4">
                  <Stamp pending title={t.checkpoint} sub={CHECKPOINT_LABEL[t.checkpoint]} />
                  <div className="min-w-0 flex-1">
                    <p className="font-head text-[16px] text-black">{t.title}</p>
                    <p className="text-[13.5px] text-secondary">
                      {ROLE_LABEL[t.role]} · due {dateTime(t.due_at)}
                    </p>
                    <p className="mt-1 text-[14px]">{t.reason}</p>
                  </div>
                </div>
                <DecisionForm task={t} blockedRoutes={blocked} proposedRoute={c.recommendation?.route ?? c.proposed_route} proposedGrade={c.grade} onDone={onCase} />
              </div>
            ))}
            {doneTasks.map((t) => {
              const a = (c.approvals ?? []).filter((x) => x.task_id === t.id).sort((x, y) => Number(x.valid !== false) - Number(y.valid !== false)).pop();
              return (
                <div key={t.id} className="flex flex-wrap items-start gap-4 rounded-[8px] border border-rule p-4">
                  <Stamp title={a?.decision === "reject" ? "Rejected" : a?.decision === "amend" ? "Amended" : "Approved"} sub={t.checkpoint} />
                  <div className="min-w-0 flex-1 text-[14px]">
                    <p className="font-head text-[16px] text-black">{t.title}</p>
                    {a ? (
                      <>
                        <p className="text-secondary">
                          {a.approver} · {ROLE_LABEL[a.role] ?? a.role} · {dateTime(a.created_at)} · case version {a.case_version}
                        </p>
                        <div className="mt-2 flex flex-wrap items-center gap-2">
                          {a.route ? <RouteMarker route={a.route} size="sm" /> : null}
                          {a.grade ? <GradeFrame grade={a.grade} size="sm" /> : null}
                          {a.valid === false ? <Chip>Invalidated by new evidence</Chip> : null}
                          {a.overrode_ai ? (
                            <Chip tone="review" title={`AI proposed ${a.ai_proposed_route ? ROUTE_LABEL[a.ai_proposed_route] : "–"}`}>
                              Human overrode AI{a.ai_proposed_route ? ` (AI proposed ${ROUTE_LABEL[a.ai_proposed_route]})` : ""}
                            </Chip>
                          ) : (
                            <Chip>Agreed with AI</Chip>
                          )}
                        </div>
                        {a.reason ? <p className="mt-2">“{a.reason}”</p> : null}
                      </>
                    ) : (
                      <p className="text-secondary">Closed</p>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </Section>
      ) : null}

      {/* Approvals without tasks (delegated authority) */}
      {(c.approvals ?? []).some((a) => !(c.tasks ?? []).some((t) => t.id === a.task_id)) ? (
        <Section title="Approvals">
          <div className="flex flex-wrap gap-6">
            {(c.approvals ?? [])
              .filter((a) => !(c.tasks ?? []).some((t) => t.id === a.task_id))
              .map((a) => (
                <div key={a.id} className="grid gap-2">
                  <Stamp title="Approved" sub={a.approver} />
                  <p className="cap max-w-[40ch]">
                    {a.checkpoint} · {a.reason} · {dateTime(a.created_at)}
                  </p>
                </div>
              ))}
          </div>
        </Section>
      ) : null}

      {/* Refund */}
      <section className="rounded-[8px] border-2 border-charcoal bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-rule px-5 py-3.5">
          <h2 className="text-[18px] leading-[26px] text-black">Refund</h2>
          <RefundChip status={c.refund?.status ?? c.refund_status} />
        </div>
        <div className="grid gap-4 p-5 md:grid-cols-[1fr_1.4fr]">
          <dl className="kv">
            <dt>Amount</dt>
            <dd className="font-head text-[20px] text-black">{inr(c.refund?.amount)}</dd>
            <dt>Policy</dt>
            <dd>{c.refund?.policy_ref ?? "–"}</dd>
            <dt>Decided by</dt>
            <dd>{c.refund?.decided_by ?? "–"}</dd>
            {c.refund?.note ? (
              <>
                <dt>Note</dt>
                <dd>{c.refund.note}</dd>
              </>
            ) : null}
          </dl>
          <p className="flex gap-2 rounded-[4px] bg-mist p-3 text-[13.5px] leading-5">
            <Lock size={16} className="mt-0.5 flex-none text-charcoal" aria-hidden />
            Refund is decided by the refund policy service and customer service; agents cannot change it. The disposition route above does not affect the refund.
          </p>
        </div>
      </section>

      {/* Execution */}
      {c.execution ? (
        <Section title="Execution" aside={<RouteMarker route={c.execution.route} />}>
          <div className="overflow-x-auto">
            <table className="data">
              <thead>
                <tr>
                  <th>System</th>
                  <th>Action</th>
                  <th>Reference</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {(c.execution.actions ?? []).map((a, i) => (
                  <tr key={i}>
                    <td className="whitespace-nowrap font-semibold">{a.system}</td>
                    <td>{a.action}</td>
                    <td className="whitespace-nowrap font-mono text-[12.5px]">{a.reference}</td>
                    <td>
                      <Chip>{humanize(a.status)}</Chip>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="cap mt-2">Execution is simulated for the proof of concept. No real WMS, ERP, supplier portal, recycler or CRM is called.</p>
        </Section>
      ) : null}

      {/* Messages */}
      {(c.messages ?? []).length ? (
        <Section title="Customer and partner messages" aside={<ModeBadge mode={latest("customer_experience")?.mode} />}>
          <div className="grid gap-3">
            {(c.messages ?? []).map((m) => (
              <article key={m.id} className="rounded-[8px] border border-rule p-4">
                <div className="flex flex-wrap items-center gap-2 text-[12.5px] text-secondary">
                  <Chip>{humanize(m.audience)}</Chip>
                  <span>{humanize(m.channel)}</span>
                  <span>·</span>
                  <span>{m.status === "sent" ? "Sent" : "Draft"}</span>
                  <span className="ml-auto">{dateTime(m.created_at)}</span>
                </div>
                <p className="mt-2 font-head text-[16px] text-black">{m.subject}</p>
                <p className="mt-1 whitespace-pre-line text-[14px] leading-[21px]">{m.body}</p>
              </article>
            ))}
            {(cx.evidence_cited ?? []).length ? <p className="cap">Evidence cited: {(cx.evidence_cited as string[]).join(", ")}</p> : null}
          </div>
        </Section>
      ) : null}

      {readOnly ? null : <DisputePanel c={c} onCase={onCase} />}

      {/* Agent run log */}
      {runs.length ? (
        <Section
          title="Agent run log"
          aside={
            <span className="cap">
              {num(runs.reduce((s, r) => s + (r.tokens_in || 0) + (r.tokens_out || 0), 0))} tokens · {usd(runs.reduce((s, r) => s + (r.cost_usd || 0), 0), 4)}
            </span>
          }
        >
          <div className="overflow-x-auto">
            <table className="data">
              <thead>
                <tr>
                  <th>Step</th>
                  <th>Agent</th>
                  <th>Mode</th>
                  <th>Model</th>
                  <th className="n">Tokens in</th>
                  <th className="n">Tokens out</th>
                  <th className="n">Latency</th>
                  <th className="n">Cost</th>
                  <th>Started</th>
                </tr>
              </thead>
              <tbody>
                {runs.map((r) => (
                  <tr key={r.id}>
                    <td>{r.step}</td>
                    <td className="whitespace-nowrap">{r.title || AGENT_LABEL[r.agent]}</td>
                    <td>
                      <ModeBadge mode={r.mode} />
                    </td>
                    <td className="whitespace-nowrap">{r.model ?? "–"}</td>
                    <td className="n">{num(r.tokens_in)}</td>
                    <td className="n">{num(r.tokens_out)}</td>
                    <td className="n">{num(r.latency_ms)} ms</td>
                    <td className="n">{usd(r.cost_usd, 4)}</td>
                    <td className="whitespace-nowrap">{time(r.started_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Section>
      ) : null}

      {/* Audit */}
      <Section title="Audit trail" aside={<span className="cap">{(c.audit ?? []).length} events · append-only</span>}>
        <ol className="grid gap-0">
          {(c.audit ?? []).map((e) => (
            <li key={e.id} className="grid grid-cols-[88px_88px_1fr] gap-3 border-b border-rule py-2 text-[13px] last:border-0 md:grid-cols-[150px_90px_1fr]">
              <span className="text-secondary">{dateTime(e.ts)}</span>
              <span>
                <Chip tone={e.actor_type === "human" ? "approved" : e.actor_type === "agent" ? "info" : "auto"}>{humanize(e.actor_type)}</Chip>
              </span>
              <span className="min-w-0">
                <span className="font-semibold">{e.actor}</span> · {humanize(e.event)}
                {e.detail && Object.keys(e.detail).length ? (
                  <span className="block truncate text-secondary" title={JSON.stringify(e.detail)}>
                    {Object.entries(e.detail)
                      .slice(0, 4)
                      .map(([k, v]) => `${humanize(k)}: ${typeof v === "object" ? JSON.stringify(v) : String(v)}`)
                      .join(" · ")}
                  </span>
                ) : null}
              </span>
            </li>
          ))}
          {!(c.audit ?? []).length ? <li className="cap">No events yet</li> : null}
        </ol>
      </Section>
    </>
  );
}

function EvidenceView({ c }: { c: ReturnCase }) {
  const ev = c.evidence ?? [];
  const photos = ev.filter((e) => e.kind === "photo");
  const checklists = ev.filter((e) => e.kind === "checklist");
  const others = ev.filter((e) => e.kind !== "photo" && e.kind !== "checklist");
  return (
    <div className="grid gap-5">
      {photos.length ? (
        <div>
          <p className="field-label mb-2">Photos</p>
          <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-4">
            {photos.map((p) => (
              <li key={p.id} className="overflow-hidden rounded-[4px] border border-rule bg-white">
                {p.url ? (
                  <a href={mediaUrl(p.url)} target="_blank" rel="noreferrer">
                    <img src={mediaUrl(p.url)} alt={p.label} className="aspect-[4/3] w-full bg-mist object-cover" loading="lazy" />
                  </a>
                ) : (
                  <div className="aspect-[4/3] w-full bg-mist" />
                )}
                <div className="p-2 text-[12.5px]">
                  <p className="font-semibold">{p.label}</p>
                  {(p.data?.findings ?? []).length ? (
                    <ul className="mt-1 text-secondary">
                      {(p.data.findings as string[]).map((f, i) => (
                        <li key={i}>{f}</li>
                      ))}
                    </ul>
                  ) : null}
                  <p className="mt-1 text-[11px] text-secondary">
                    v{p.version} · {p.created_by}
                  </p>
                </div>
              </li>
            ))}
          </ul>
        </div>
      ) : (
        <p className="cap">No photos on file.</p>
      )}
      {checklists.map((cl) => (
        <div key={cl.id}>
          <p className="field-label mb-2">{cl.label || "Checklist"}</p>
          <dl className="grid gap-x-6 gap-y-1 text-[13.5px] sm:grid-cols-2">
            {Object.entries(cl.data ?? {}).map(([k, v]) => (
              <div key={k} className="flex justify-between gap-3 border-b border-rule py-1">
                <dt className="text-secondary">{humanize(k)}</dt>
                <dd className="text-right font-semibold">{typeof v === "boolean" ? (v ? "Yes" : "No") : v === null || v === "" ? "–" : humanize(String(v))}</dd>
              </div>
            ))}
          </dl>
        </div>
      ))}
      {others.length ? (
        <div>
          <p className="field-label mb-2">Notes, declarations and test results</p>
          <ul className="grid gap-2 text-[13.5px]">
            {others.map((o) => (
              <li key={o.id} className="rounded-[4px] border border-rule p-3">
                <div className="flex flex-wrap items-center gap-2">
                  <Chip>{humanize(o.kind)}</Chip>
                  <span className="font-semibold">{o.label}</span>
                  <span className="ml-auto text-[11.5px] text-secondary">
                    v{o.version} · {o.created_by} · {dateTime(o.created_at)}
                  </span>
                </div>
                <p className="mt-1">
                  {typeof o.data?.text === "string"
                    ? o.data.text
                    : typeof o.data?.note === "string"
                      ? o.data.note
                      : Object.entries(o.data ?? {})
                          .map(([k, v]) => `${humanize(k)}: ${typeof v === "boolean" ? (v ? "yes" : "no") : typeof v === "object" ? JSON.stringify(v) : String(v)}`)
                          .join(" · ")}
                </p>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  );
}

function MissingEvidence({ c, disabled, onAdded }: { c: ReturnCase; disabled: boolean; onAdded: (c: ReturnCase) => void }) {
  const [open, setOpen] = useState(false);
  const [labelSel, setLabelSel] = useState(c.missing_evidence?.[0] ?? "");
  const [note, setNote] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErr(null);
    try {
      let url: string | undefined;
      if (file) {
        const up = await api.uploadPhoto(c.id, file, labelSel);
        url = up.url;
      }
      const nc = await api.addEvidence(c.id, {
        kind: file ? "photo" : "note",
        label: labelSel || "Additional evidence",
        url,
        data: { text: note || `Provided: ${labelSel}`, provided_for: labelSel },
      });
      setOpen(false);
      setNote("");
      setFile(null);
      onAdded(nc);
    } catch (e2) {
      setErr(e2 instanceof Error ? e2.message : String(e2));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="mb-5 rounded-[8px] border border-repair bg-repair-tint p-4">
      <div className="flex flex-wrap items-start gap-3">
        <AlertTriangle size={18} className="mt-0.5 text-repair" aria-hidden />
        <div className="min-w-0 flex-1">
          <p className="font-semibold text-repair">Missing evidence: no disposition will be guessed</p>
          <ul className="mt-1 list-disc pl-5 text-[14px]">
            {(c.missing_evidence ?? []).map((m) => (
              <li key={m}>{m}</li>
            ))}
          </ul>
        </div>
        {!open ? (
          <button className="btn btn-primary btn-sm" onClick={() => setOpen(true)} disabled={disabled}>
            Add evidence
          </button>
        ) : null}
      </div>
      {open ? (
        <form onSubmit={submit} className="mt-4 grid gap-3 rounded-[4px] bg-white p-4 sm:grid-cols-2">
          <div className="field">
            <label htmlFor="me-label">Evidence item</label>
            <select id="me-label" className="select" value={labelSel} onChange={(e) => setLabelSel(e.target.value)}>
              {(c.missing_evidence ?? []).map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="me-file">Photo (optional)</label>
            <input id="me-file" type="file" accept="image/*" className="input !py-1.5" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
          </div>
          <div className="field sm:col-span-2">
            <label htmlFor="me-note">Note</label>
            <input id="me-note" className="input" value={note} onChange={(e) => setNote(e.target.value)} placeholder="e.g. Charger found in second bag, photographed at desk" />
          </div>
          {err ? <p className="text-[13.5px] text-blocked sm:col-span-2">{err}</p> : null}
          <div className="flex gap-3 sm:col-span-2">
            <button className="btn btn-primary btn-sm" disabled={busy}>
              {busy ? "Saving…" : "Save evidence and re-run"}
            </button>
            <button type="button" className="btn btn-quiet btn-sm" onClick={() => setOpen(false)}>
              Cancel
            </button>
          </div>
          <p className="cap sm:col-span-2">Adding evidence creates a new case version and invalidates open approvals.</p>
        </form>
      ) : null}
    </div>
  );
}

function Valuations({ c }: { c: ReturnCase }) {
  const vals = useMemo(() => [...(c.valuations ?? [])].sort((a, b) => (a.rank ?? 99) - (b.rank ?? 99)), [c.valuations]);
  const blocked = c.safety?.blocked_routes ?? [];
  const max = Math.max(1, ...vals.map((v) => Math.abs(v.net_value)));
  const rec = c.final_route ?? c.recommendation?.route;
  return (
    <div className="grid gap-3">
      {vals.map((v) => {
        const isBlocked = !v.eligible || blocked.includes(v.route);
        const w = Math.max(0, (v.net_value / max) * 100);
        return (
          <div key={v.route} className={`grid gap-1 rounded-[4px] p-2 ${v.route === rec ? "bg-mist" : ""}`}>
            <div className="grid grid-cols-[150px_1fr_90px] items-center gap-3 text-[13.5px] max-sm:grid-cols-[120px_1fr_76px]">
              <span className={isBlocked ? "opacity-70" : ""}>
                <RouteMarker route={v.route} blocked={isBlocked && blocked.includes(v.route)} size="sm" />
              </span>
              <div className="h-2.5 overflow-hidden rounded bg-track" aria-hidden>
                {!isBlocked && v.net_value > 0 ? (
                  <i className="block h-full transition-[width] duration-700" style={{ width: `${w}%`, background: routeColor(v.route) }} />
                ) : null}
              </div>
              <span className={`text-right font-semibold ${isBlocked ? "text-secondary line-through" : ""}`}>
                <Money value={v.net_value} />
              </span>
            </div>
            <div className="flex flex-wrap gap-x-4 gap-y-0.5 pl-1 text-[12px] text-secondary">
              {v.rank ? <span>Rank {v.rank}</span> : null}
              {v.route === rec ? <span className="font-semibold text-ink">Recommended</span> : null}
              <span className="font-mono">{v.workings}</span>
              {v.carbon_saved_kg ? <span>{num(v.carbon_saved_kg, 1)} kg CO₂e saved</span> : null}
              {isBlocked && v.blocked_reason ? <span className="text-blocked">{v.blocked_reason}</span> : null}
            </div>
          </div>
        );
      })}
      <div className="mt-1 flex flex-wrap gap-4 text-[12px] text-secondary">
        {(["resale", "repair", "supplier_return", "recycle"] as const).map((r) => (
          <span key={r} className="inline-flex items-center gap-1.5">
            <RouteShape route={r} /> {ROUTE_LABEL[r]}
          </span>
        ))}
        <span>Values from the deterministic calculator, INR.</span>
      </div>
    </div>
  );
}

function DisputePanel({ c, onCase }: { c: ReturnCase; onCase: (c: ReturnCase) => void }) {
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const disputed = (c.tasks ?? []).some((t) => t.checkpoint === "HC-DISPUTE");
  return (
    <section className="panel">
      <div className="panel-head">
        <h2>Dispute</h2>
        {disputed ? <Chip tone="review">Dispute raised</Chip> : null}
      </div>
      <div className="panel-body">
        {!open ? (
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-[14px] text-secondary">Raising a dispute moves the case to the specialist path, creates an HC-DISPUTE task for customer service and refers the refund.</p>
            <button className="btn btn-danger btn-sm" onClick={() => setOpen(true)}>
              Raise dispute
            </button>
          </div>
        ) : (
          <form
            className="grid gap-3"
            onSubmit={async (e) => {
              e.preventDefault();
              if (!reason.trim()) return setErr("Enter the customer’s reason for disputing.");
              setBusy(true);
              setErr(null);
              try {
                onCase(await api.dispute(c.id, reason.trim()));
                setOpen(false);
                setReason("");
              } catch (e2) {
                setErr(e2 instanceof Error ? e2.message : String(e2));
              } finally {
                setBusy(false);
              }
            }}
          >
            <div className="field">
              <label htmlFor="dispute-reason">Customer’s reason</label>
              <textarea id="dispute-reason" className="textarea" value={reason} onChange={(e) => setReason(e.target.value)} placeholder="e.g. Customer says the stain was present at delivery" />
            </div>
            {err ? <p className="text-[13.5px] text-blocked">{err}</p> : null}
            <div className="flex gap-3">
              <button className="btn btn-danger btn-sm" disabled={busy}>
                {busy ? "Raising…" : "Raise dispute"}
              </button>
              <button type="button" className="btn btn-quiet btn-sm" onClick={() => setOpen(false)}>
                Cancel
              </button>
            </div>
          </form>
        )}
      </div>
    </section>
  );
}
