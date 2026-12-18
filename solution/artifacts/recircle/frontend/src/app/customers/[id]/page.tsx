"use client";
import Link from "next/link";
import { useParams } from "next/navigation";
import { api } from "@/lib/api";
import { useApi } from "@/lib/useApi";
import { CATEGORY_LABEL, date, dateTime, humanize, inr, pct } from "@/lib/format";
import PageHeader, { Container } from "@/components/PageHeader";
import KpiTile from "@/components/KpiTile";
import StatusChip, { Chip, RefundChip } from "@/components/StatusChip";
import RouteMarker from "@/components/RouteMarker";
import GradeFrame from "@/components/GradeFrame";
import { EmptyState, ErrorState, LoadingBlock } from "@/components/States";

const TL_TONE = { order: "auto", return: "review", refund: "approved", message: "info" } as const;

export default function CustomerPage() {
  const { id } = useParams<{ id: string }>();
  const { data, error, loading, reload } = useApi(() => api.customer(id), [id]);
  const c = data?.customer;
  return (
    <>
      <PageHeader eyebrow={`Customer ${id}`} title={c?.name ?? (loading ? "Loading…" : id)} lede={c ? `${c.email} · ${c.phone} · ${c.city} · customer since ${date(c.joined_at)}` : undefined}>
        {c ? (
          <div className="mt-6 grid grid-cols-2 gap-3 md:grid-cols-5">
            <KpiTile dark label="Loyalty tier" value={c.loyalty_tier} />
            <KpiTile dark label="Orders" value={c.orders_count} />
            <KpiTile dark label="Returns" value={c.returns_count} />
            <KpiTile dark label="Return rate" value={pct(c.return_rate, 1)} />
            <KpiTile dark label="Lifetime value" value={inr(c.lifetime_value)} />
          </div>
        ) : null}
      </PageHeader>
      <Container className="grid gap-6 py-8 lg:grid-cols-[minmax(0,1fr)_380px]">
        {error ? (
          <div className="lg:col-span-2">
            <ErrorState error={error} onRetry={reload} />
          </div>
        ) : !data ? (
          <div className="panel panel-body lg:col-span-2">
            <LoadingBlock rows={10} />
          </div>
        ) : (
          <>
            <div className="grid min-w-0 content-start gap-6">
              <section className="panel">
                <div className="panel-head">
                  <h2>Returns</h2>
                  <span className="cap">{data.returns.length}</span>
                </div>
                {data.returns.length ? (
                  <div className="overflow-x-auto">
                    <table className="data">
                      <thead>
                        <tr>
                          <th>Case</th>
                          <th>Item</th>
                          <th>Grade</th>
                          <th>Route</th>
                          <th>Status</th>
                          <th>Refund</th>
                          <th>Registered</th>
                        </tr>
                      </thead>
                      <tbody>
                        {data.returns.map((r) => (
                          <tr key={r.id}>
                            <td className="whitespace-nowrap">
                              <Link className="font-semibold text-tone-blue hover:underline" href={`/returns/${encodeURIComponent(r.id)}`}>
                                {r.id}
                              </Link>
                            </td>
                            <td>
                              {r.product_name}
                              <span className="cap block">{humanize(r.reason_code)}</span>
                            </td>
                            <td>
                              <GradeFrame grade={r.grade} size="sm" />
                            </td>
                            <td>
                              <RouteMarker route={r.final_route ?? r.proposed_route} size="sm" />
                            </td>
                            <td>
                              <StatusChip status={r.status} />
                            </td>
                            <td>
                              <RefundChip status={r.refund_status} />
                            </td>
                            <td className="whitespace-nowrap">{date(r.created_at)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <div className="panel-body cap">No returns.</div>
                )}
              </section>
              <section className="panel">
                <div className="panel-head">
                  <h2>Transactions</h2>
                  <span className="cap">{data.orders.length} orders</span>
                </div>
                <div className="grid gap-0">
                  {data.orders.length ? (
                    data.orders.map((o) => (
                      <div key={o.id} className="border-b border-rule px-5 py-3 last:border-0">
                        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[14px]">
                          <span className="font-semibold">{o.id}</span>
                          <span className="text-secondary">{date(o.order_date)}</span>
                          <span className="text-secondary">
                            {o.store_name} · {o.channel === "ecommerce" ? "E-commerce" : "Store"} · {o.payment_method}
                          </span>
                          <Chip>{humanize(o.status)}</Chip>
                          <span className="ml-auto font-semibold">{inr(o.total)}</span>
                        </div>
                        <ul className="mt-1.5 grid gap-0.5 text-[13px] text-secondary">
                          {o.lines.map((l) => (
                            <li key={l.id} className="flex flex-wrap gap-2">
                              <span className="text-ink">{l.product_name}</span>
                              <span>
                                {l.sku} · {CATEGORY_LABEL[l.category]} · {l.qty} × {inr(l.unit_price)}
                              </span>
                              {l.return_id ? (
                                <Link href={`/returns/${encodeURIComponent(l.return_id)}`} className="text-tone-blue hover:underline">
                                  Returned {l.return_id}
                                </Link>
                              ) : null}
                            </li>
                          ))}
                        </ul>
                      </div>
                    ))
                  ) : (
                    <div className="panel-body cap">No orders.</div>
                  )}
                </div>
              </section>
            </div>
            <aside className="panel self-start">
              <div className="panel-head">
                <h2>Timeline</h2>
              </div>
              {data.timeline.length ? (
                <ol className="relative grid gap-3 px-5 py-4 pl-9">
                  <span className="absolute bottom-4 left-[19px] top-4 w-px bg-rule" aria-hidden />
                  {data.timeline.map((e, i) => (
                    <li key={i} className="relative text-[13.5px]">
                      <span className="absolute -left-[21px] top-1.5 h-2.5 w-2.5 rounded-full border-2 border-charcoal bg-white" aria-hidden />
                      <div className="flex flex-wrap items-center gap-2">
                        <Chip tone={TL_TONE[e.type] ?? "auto"}>{humanize(e.type)}</Chip>
                        <span className="cap">{dateTime(e.ts)}</span>
                      </div>
                      <p className="mt-0.5">{e.label}</p>
                      {e.ref ? <p className="cap">{e.ref}</p> : null}
                    </li>
                  ))}
                </ol>
              ) : (
                <div className="panel-body">
                  <EmptyState title="No events yet" />
                </div>
              )}
            </aside>
          </>
        )}
      </Container>
    </>
  );
}
