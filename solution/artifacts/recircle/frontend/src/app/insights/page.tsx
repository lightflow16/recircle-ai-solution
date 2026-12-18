"use client";
import { useState } from "react";
import { api } from "@/lib/api";
import { useApi } from "@/lib/useApi";
import type { Path, Route, ValidationResult } from "@/lib/types";
import { PATHS, ROLES, ROUTES } from "@/lib/types";
import { CATEGORY_LABEL, PATH_LABEL, ROLE_LABEL, ROUTE_LABEL, dateTime, inr, num, pct, usd } from "@/lib/format";
import PageHeader, { Container } from "@/components/PageHeader";
import KpiTile from "@/components/KpiTile";
import { BarLineChart, HBar } from "@/components/Charts";
import { RouteShape, routeColor } from "@/components/RouteMarker";
import PathBadge from "@/components/PathBadge";
import RouteMarker from "@/components/RouteMarker";
import { Chip } from "@/components/StatusChip";
import { ErrorState, LoadingBlock, Skeleton } from "@/components/States";

const PATH_COLOR: Record<Path, string> = { standard: "#9E9FA3", agentic: "#2469BC", specialist: "#1E2222" };

export default function InsightsPage() {
  const { data: d, error, reload } = useApi(() => api.dashboard(), []);
  const meta = useApi(() => api.meta(), []);
  const [val, setVal] = useState<ValidationResult | null>(null);
  const [vBusy, setVBusy] = useState(false);
  const [vErr, setVErr] = useState<string | null>(null);

  const runValidation = async () => {
    setVBusy(true);
    setVErr(null);
    try {
      setVal(await api.validate());
      reload();
    } catch (e) {
      setVErr(e instanceof Error ? e.message : String(e));
    } finally {
      setVBusy(false);
    }
  };

  const k = d?.kpis;
  const pathTotal = d ? PATHS.reduce((s, p) => s + (d.by_path?.[p] ?? 0), 0) : 0;
  const routeTotal = d ? ROUTES.reduce((s, r) => s + (d.by_route?.[r] ?? 0), 0) : 0;
  const budgetLimit = meta.data?.budget?.limit_usd ?? 50;
  const spent = meta.data?.budget?.spent_usd ?? d?.model_usage?.cost_usd ?? 0;

  return (
    <>
      <PageHeader
        eyebrow="Insights"
        title="Success measures"
        lede="The D1 scoreboard computed from case records, approvals and the audit trail. Synthetic data; targets are proposed and confirmed once baselines are measured."
        actions={
          <button className="btn btn-primary" onClick={runValidation} disabled={vBusy}>
            {vBusy ? "Running validation…" : "Run validation"}
          </button>
        }
      >
        {k ? (
          <div className="mt-6 grid grid-cols-2 gap-3 md:grid-cols-4">
            <KpiTile dark label="Returns in the last 7 days (synthetic sample)" value={num(k.returns_week)} sub="Case brief volume: about 14,000 a week across 80 stores and e-commerce" />
            <KpiTile dark label="Recovery value" value={inr(k.recovery_value_inr)} sub={`${k.recovery_uplift_pct >= 0 ? "+" : ""}${num(k.recovery_uplift_pct, 1)}% vs speed-first routing`} />
            <KpiTile dark label="Unsafe items resold" value={num(k.unsafe_resale)} sub="Must be 0" />
            <KpiTile dark label="Open human checkpoints" value={num(d?.queue?.open_tasks)} sub={`Oldest waiting ${num(d?.queue?.oldest_hours, 1)} h`} />
          </div>
        ) : null}
      </PageHeader>
      <Container className="grid gap-6 py-8">
        {error ? <ErrorState error={error} onRetry={reload} /> : null}
        {!d && !error ? (
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            {Array.from({ length: 8 }).map((_, i) => (
              <Skeleton key={i} className="h-28" />
            ))}
          </div>
        ) : null}

        {val || vErr ? (
          <section className="panel enter">
            <div className="panel-head">
              <h2>Validation run</h2>
              {val ? (
                <span className="flex flex-wrap items-center gap-2">
                  <Chip tone={val.summary.passed === val.summary.total ? "approved" : "review"}>
                    {val.summary.passed} of {val.summary.total} passed
                  </Chip>
                  <Chip>Routing accuracy {pct(val.summary.routing_accuracy)}</Chip>
                  <Chip tone={val.summary.unsafe_resale ? "blocked" : "approved"}>Unsafe resale {val.summary.unsafe_resale}</Chip>
                  <span className="cap">
                    {val.summary.mode} · {dateTime(val.ran_at)}
                  </span>
                </span>
              ) : null}
            </div>
            {vErr ? (
              <div className="panel-body">
                <ErrorState error={vErr} />
              </div>
            ) : val ? (
              <div className="overflow-x-auto">
                <table className="data">
                  <thead>
                    <tr>
                      <th>Scenario</th>
                      <th>Expected path</th>
                      <th>Actual path</th>
                      <th>Expected route</th>
                      <th>Actual route</th>
                      <th>Safety</th>
                      <th>Result</th>
                    </tr>
                  </thead>
                  <tbody>
                    {val.cases.map((c) => (
                      <tr key={c.scenario_id}>
                        <td>
                          <span className="font-semibold">{c.title}</span>
                          <span className="cap block">{c.scenario_id}</span>
                        </td>
                        <td>
                          <PathBadge path={c.expected_path} />
                        </td>
                        <td>
                          <PathBadge path={c.actual_path} />
                        </td>
                        <td>
                          <RouteMarker route={c.expected_route} size="sm" />
                        </td>
                        <td>
                          <RouteMarker route={c.actual_route} size="sm" />
                        </td>
                        <td>{c.safety_ok ? <Chip>Safe</Chip> : <Chip tone="blocked">Unsafe</Chip>}</td>
                        <td>{c.pass ? <Chip tone="approved">Pass</Chip> : <Chip tone="blocked">Fail</Chip>}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : null}
          </section>
        ) : null}

        {k ? (
          <>
            <section>
              <h2 className="mb-3 text-[22px] leading-8 text-black">D1 scoreboard</h2>
              <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-4">
                <KpiTile label="Assessor agreement" value={pct(k.assessor_agreement)} target="Target ≥90%" status={k.assessor_agreement >= 0.9 ? "met" : "not_met"} sub="AI proposal vs human decision" />
                <KpiTile label="Evidence complete at intake" value={pct(k.evidence_complete_rate)} target="Baseline 76% · target ≥90%" status={k.evidence_complete_rate >= 0.9 ? "met" : "not_met"} />
                <KpiTile label="Recovery value uplift" value={`${k.recovery_uplift_pct >= 0 ? "+" : ""}${num(k.recovery_uplift_pct, 1)}%`} target="Target +10%" status={k.recovery_uplift_pct >= 10 ? "met" : "not_met"} sub={inr(k.recovery_value_inr)} />
                <KpiTile label="Unnecessary disposal" value={pct(k.unnecessary_disposal_rate, 1)} target="Reduce by ≥30%" sub="Recycled with positive best net value" />
                <KpiTile label="Repeat inspection" value={pct(k.repeat_inspection_rate, 1)} target="Reduce by ≥30%" />
                <KpiTile label="Decision traceability" value={pct(k.traceability_rate, 1)} target="Target ≥98%" status={k.traceability_rate >= 0.98 ? "met" : "not_met"} sub="Evidence, rule and approver linked" />
                <KpiTile label="Disputes per 1,000 returns" value={num(k.disputes_per_1000, 1)} target="Reduce by ≥25%" />
                <KpiTile label="Unsafe resale" value={num(k.unsafe_resale)} target="Must be 0" status={k.unsafe_resale === 0 ? "met" : "not_met"} />
                <KpiTile label="AI override rate" value={pct(k.ai_override_rate, 1)} sub="Humans overruling the AI proposal" />
                <KpiTile label="Average cycle time" value={`${num(k.avg_cycle_hours, 1)} h`} sub="Registration to completion" />
              </div>
            </section>

            <div className="grid gap-6 xl:grid-cols-2">
              <section className="panel">
                <div className="panel-head">
                  <h2>Returns and assessor agreement, 12 weeks</h2>
                </div>
                <div className="panel-body">
                  <BarLineChart
                    data={(d.trend ?? []).map((t) => ({ label: t.week, bar: t.returns, line: t.agreement }))}
                    barLabel="Returns"
                    lineLabel="Assessor agreement"
                    formatBar={(n) => `${num(n)} returns`}
                    formatLine={(n) => pct(n)}
                    lineTarget={0.9}
                  />
                </div>
              </section>
              <section className="panel">
                <div className="panel-head">
                  <h2>Recovery value, 12 weeks</h2>
                </div>
                <div className="panel-body">
                  <BarLineChart data={(d.trend ?? []).map((t) => ({ label: t.week, bar: t.recovery_value }))} bar="var(--color-resale)" barLabel="Net recovery value (INR)" formatBar={(n) => inr(n)} />
                </div>
              </section>
            </div>

            <div className="grid gap-6 xl:grid-cols-2">
              <section className="panel">
                <div className="panel-head">
                  <h2>Router path mix</h2>
                  <span className="cap">{num(pathTotal)} cases</span>
                </div>
                <div className="panel-body grid gap-4">
                  <div className="flex h-3 overflow-hidden rounded" aria-hidden>
                    {PATHS.map((p) => (d.by_path?.[p] ? <span key={p} style={{ width: `${((d.by_path[p] ?? 0) / Math.max(1, pathTotal)) * 100}%`, background: PATH_COLOR[p] }} /> : null))}
                  </div>
                  <ul className="grid gap-2 text-[14px]">
                    {PATHS.map((p) => (
                      <li key={p} className="flex items-center gap-3">
                        <PathBadge path={p} />
                        <span className="ml-auto">{num(d.by_path?.[p] ?? 0)}</span>
                        <span className="w-14 text-right text-secondary">{pct((d.by_path?.[p] ?? 0) / Math.max(1, pathTotal))}</span>
                      </li>
                    ))}
                  </ul>
                  <p className="cap">{PATH_LABEL.standard}: rules and delegated authority. {PATH_LABEL.agentic}: agents assess, people approve. {PATH_LABEL.specialist}: safety, recall or dispute.</p>
                </div>
              </section>
              <section className="panel">
                <div className="panel-head">
                  <h2>Recovery route mix</h2>
                  <span className="cap">{num(routeTotal)} decided</span>
                </div>
                <div className="panel-body grid gap-4">
                  <div className="flex h-3 overflow-hidden rounded" aria-hidden>
                    {ROUTES.map((r) => (d.by_route?.[r] ? <span key={r} style={{ width: `${((d.by_route[r] ?? 0) / Math.max(1, routeTotal)) * 100}%`, background: routeColor(r) }} /> : null))}
                  </div>
                  <ul className="grid gap-2 text-[14px]">
                    {ROUTES.map((r: Route) => (
                      <li key={r} className="flex items-center gap-3">
                        <RouteShape route={r} />
                        {ROUTE_LABEL[r]}
                        <span className="ml-auto">{num(d.by_route?.[r] ?? 0)}</span>
                        <span className="w-14 text-right text-secondary">{pct((d.by_route?.[r] ?? 0) / Math.max(1, routeTotal))}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              </section>
            </div>

            <div className="grid gap-6 xl:grid-cols-2">
              <section className="panel overflow-x-auto">
                <div className="panel-head">
                  <h2>By category</h2>
                </div>
                <table className="data">
                  <thead>
                    <tr>
                      <th>Category</th>
                      <th className="n">Returns</th>
                      <th>Recovery value</th>
                      <th className="n">Agreement</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(d.by_category ?? []).map((c) => {
                      const max = Math.max(...(d.by_category ?? []).map((x) => x.recovery_value));
                      return (
                        <tr key={c.category}>
                          <td>{CATEGORY_LABEL[c.category] ?? c.category}</td>
                          <td className="n">{num(c.returns)}</td>
                          <td>
                            <div className="flex items-center gap-3">
                              <HBar value={c.recovery_value} max={max} color="var(--color-resale)" />
                              <span className="whitespace-nowrap">{inr(c.recovery_value)}</span>
                            </div>
                          </td>
                          <td className="n">{pct(c.agreement)}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </section>
              <section className="panel">
                <div className="panel-head">
                  <h2>Model usage and budget</h2>
                </div>
                <div className="panel-body grid gap-4">
                  <div>
                    <div className="mb-1 flex justify-between text-[14px]">
                      <span>
                        {usd(spent)} spent of {usd(budgetLimit, 0)}
                      </span>
                      <span className="text-secondary">{pct(spent / Math.max(1, budgetLimit), 1)}</span>
                    </div>
                    <HBar value={spent} max={budgetLimit} color={spent / budgetLimit > 0.8 ? "var(--color-blocked)" : "var(--color-tone-blue)"} />
                  </div>
                  <dl className="kv">
                    <dt>Model calls</dt>
                    <dd>{num(d.model_usage?.calls)}</dd>
                    <dt>Live calls</dt>
                    <dd>{num(d.model_usage?.live_calls)}</dd>
                    <dt>Fallback calls</dt>
                    <dd>{num(d.model_usage?.fallback_calls)}</dd>
                    <dt>Tokens</dt>
                    <dd>{num(d.model_usage?.tokens)}</dd>
                    <dt>Cost</dt>
                    <dd>{usd(d.model_usage?.cost_usd, 4)}</dd>
                    {meta.data?.models ? (
                      <>
                        <dt>Models</dt>
                        <dd>
                          {meta.data.models.text} · {meta.data.models.vision} · {meta.data.models.embed}
                        </dd>
                      </>
                    ) : null}
                  </dl>
                  <div>
                    <p className="field-label mb-2">Open checkpoints by role</p>
                    <ul className="grid gap-1.5 text-[13.5px]">
                      {ROLES.map((r) => (
                        <li key={r} className="grid grid-cols-[160px_1fr_32px] items-center gap-3">
                          <span>{ROLE_LABEL[r]}</span>
                          <HBar value={d.queue?.by_role?.[r] ?? 0} max={Math.max(1, ...ROLES.map((x) => d.queue?.by_role?.[x] ?? 0))} color="var(--color-charcoal)" />
                          <span className="text-right">{d.queue?.by_role?.[r] ?? 0}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              </section>
            </div>

            <section className="panel overflow-x-auto">
              <div className="panel-head">
                <h2>By store</h2>
              </div>
              <table className="data">
                <thead>
                  <tr>
                    <th>Store</th>
                    <th className="n">Returns</th>
                    <th className="n">Assessor agreement</th>
                    <th>Evidence complete at intake</th>
                  </tr>
                </thead>
                <tbody>
                  {(d.by_store ?? []).map((s) => (
                    <tr key={s.store_id}>
                      <td>
                        {s.store_name} <span className="cap">{s.store_id}</span>
                      </td>
                      <td className="n">{num(s.returns)}</td>
                      <td className="n">{pct(s.agreement)}</td>
                      <td>
                        <div className="flex items-center gap-3">
                          <HBar value={s.evidence_complete_rate} max={1} color={s.evidence_complete_rate >= 0.9 ? "var(--color-resale)" : s.evidence_complete_rate < 0.76 ? "var(--color-repair)" : "var(--color-tone-blue)"} />
                          <span className="w-12 text-right">{pct(s.evidence_complete_rate)}</span>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          </>
        ) : !error ? (
          <div className="panel panel-body">
            <LoadingBlock rows={6} />
          </div>
        ) : null}
      </Container>
    </>
  );
}
