"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Search } from "lucide-react";
import { api } from "@/lib/api";
import { useApi } from "@/lib/useApi";
import { useAuth } from "@/lib/auth";
import { CATEGORIES, PATHS, STATUSES } from "@/lib/types";
import { CATEGORY_LABEL, PATH_LABEL, STATUS_LABEL, dateTime, inr } from "@/lib/format";
import PageHeader, { Container } from "@/components/PageHeader";
import StatusChip, { RefundChip } from "@/components/StatusChip";
import PathBadge from "@/components/PathBadge";
import RouteMarker from "@/components/RouteMarker";
import GradeFrame from "@/components/GradeFrame";
import { EmptyState, ErrorState, LoadingBlock } from "@/components/States";

export default function ReturnsPage() {
  const canCreate = !!useAuth().user?.can_create_returns;
  const [status, setStatus] = useState("");
  const [path, setPath] = useState("");
  const [category, setCategory] = useState("");
  const [q, setQ] = useState("");
  const [dq, setDq] = useState("");
  useEffect(() => {
    const t = setTimeout(() => setDq(q), 250);
    return () => clearTimeout(t);
  }, [q]);
  const { data, error, loading, reload } = useApi(() => api.returns({ status, path, category, q: dq, limit: 200 }), [status, path, category, dq]);

  return (
    <>
      <PageHeader
        eyebrow="Cases"
        title="Return cases"
        lede="Every return from 80 stores and e-commerce as one case record, newest first."
        actions={
          canCreate ? (
            <Link href="/returns/new" className="btn btn-primary">
              Start a return
            </Link>
          ) : undefined
        }
      />
      <Container className="py-8">
        <div className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-[1.4fr_1fr_1fr_1fr_auto]">
          <label className="relative block">
            <span className="sr-only">Search cases</span>
            <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-secondary" aria-hidden />
            <input className="input !pl-9" placeholder="Case ID, customer, product or SKU" value={q} onChange={(e) => setQ(e.target.value)} />
          </label>
          <select className="select" aria-label="Status" value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">All statuses</option>
            {STATUSES.map((s) => (
              <option key={s} value={s}>
                {STATUS_LABEL[s]}
              </option>
            ))}
          </select>
          <select className="select" aria-label="Path" value={path} onChange={(e) => setPath(e.target.value)}>
            <option value="">All paths</option>
            {PATHS.map((s) => (
              <option key={s} value={s}>
                {PATH_LABEL[s]}
              </option>
            ))}
          </select>
          <select className="select" aria-label="Category" value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="">All categories</option>
            {CATEGORIES.map((s) => (
              <option key={s} value={s}>
                {CATEGORY_LABEL[s]}
              </option>
            ))}
          </select>
          <span className="cap self-center whitespace-nowrap">{data ? `${data.length} cases` : ""}</span>
        </div>
        {error ? (
          <ErrorState error={error} onRetry={reload} />
        ) : loading && !data ? (
          <div className="panel panel-body">
            <LoadingBlock rows={10} />
          </div>
        ) : !data?.length ? (
          <EmptyState title="No cases match these filters">Clear a filter, or start a return from the returns desk.</EmptyState>
        ) : (
          <div className="panel overflow-x-auto">
            <table className="data">
              <thead>
                <tr>
                  <th>Case</th>
                  <th>Item</th>
                  <th>Customer</th>
                  <th>Store</th>
                  <th>Path</th>
                  <th>Grade</th>
                  <th>Route</th>
                  <th>Status</th>
                  <th>Refund</th>
                  <th className="n">Price</th>
                  <th>Updated</th>
                </tr>
              </thead>
              <tbody>
                {data.map((r) => (
                  <tr key={r.id}>
                    <td className="whitespace-nowrap">
                      <Link href={`/returns/${encodeURIComponent(r.id)}`} className="font-semibold text-tone-blue hover:underline">
                        {r.id}
                      </Link>
                      {r.open_tasks ? <span className="cap block">{r.open_tasks} open task{r.open_tasks > 1 ? "s" : ""}</span> : null}
                    </td>
                    <td className="min-w-[200px]">
                      {r.product_name}
                      <span className="cap block">
                        {r.sku} · {CATEGORY_LABEL[r.category]}
                      </span>
                    </td>
                    <td className="whitespace-nowrap">
                      <Link href={`/customers/${r.customer_id}`} className="hover:underline">
                        {r.customer_name}
                      </Link>
                    </td>
                    <td className="whitespace-nowrap">{r.store_name}</td>
                    <td>
                      <PathBadge path={r.path} />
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
                    <td className="n whitespace-nowrap">{inr(r.price)}</td>
                    <td className="whitespace-nowrap text-secondary">{dateTime(r.updated_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Container>
    </>
  );
}
