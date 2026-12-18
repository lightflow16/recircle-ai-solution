"use client";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";
import { Search, X } from "lucide-react";
import { api } from "@/lib/api";
import { useApi } from "@/lib/useApi";
import type { Category, Route } from "@/lib/types";
import { CATEGORIES, ROUTES } from "@/lib/types";
import { CATEGORY_LABEL, ROUTE_LABEL, humanize, inr } from "@/lib/format";
import PageHeader, { Container } from "@/components/PageHeader";
import ProductImage from "@/components/ProductImage";
import { Chip } from "@/components/StatusChip";
import { RouteShape, routeColor } from "@/components/RouteMarker";
import { EmptyState, ErrorState, LoadingBlock, Skeleton } from "@/components/States";

export default function ProductsView() {
  const search = useSearchParams();
  const router = useRouter();
  const [cat, setCat] = useState<Category>("apparel");
  const [q, setQ] = useState("");
  const [dq, setDq] = useState("");
  const sku = search.get("sku");
  useEffect(() => {
    const t = setTimeout(() => setDq(q), 250);
    return () => clearTimeout(t);
  }, [q]);
  const { data, error, loading, reload } = useApi(() => api.products({ category: dq ? "" : cat, q: dq, limit: 100 }), [cat, dq]);
  const open = (s: string | null) => router.replace(s ? `/products?sku=${encodeURIComponent(s)}` : "/products", { scroll: false });

  return (
    <>
      <PageHeader eyebrow="Catalogue" title="Products" lede="80 synthetic products across four categories. Attributes drive the router and the safety gate: hygiene sensitivity, functional test, battery, warranty.">
        <div className="mt-6 flex flex-wrap gap-2" role="tablist">
          {CATEGORIES.map((c) => (
            <button key={c} role="tab" aria-selected={cat === c && !dq} onClick={() => { setCat(c); setQ(""); }} className={`rounded-full border px-4 py-1.5 text-[13.5px] ${cat === c && !dq ? "border-white bg-white text-black" : "border-graphite text-grey hover:text-white"}`}>
              {CATEGORY_LABEL[c]}
            </button>
          ))}
        </div>
      </PageHeader>
      <Container className="py-8">
        <label className="relative mb-5 block max-w-md">
          <span className="sr-only">Search products</span>
          <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-secondary" aria-hidden />
          <input className="input !pl-9" placeholder="Search all categories by name, SKU or brand" value={q} onChange={(e) => setQ(e.target.value)} />
        </label>
        {error ? (
          <ErrorState error={error} onRetry={reload} />
        ) : loading && !data ? (
          <div className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-5">
            {Array.from({ length: 10 }).map((_, i) => (
              <Skeleton key={i} className="h-64" />
            ))}
          </div>
        ) : !data?.length ? (
          <EmptyState title="No products found" />
        ) : (
          <ul className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-5">
            {data.map((p) => (
              <li key={p.sku}>
                <button onClick={() => open(p.sku)} className="panel flex h-full w-full flex-col text-left transition-colors hover:border-tone-blue">
                  <ProductImage src={p.image} alt={p.name} className="aspect-square w-full rounded-b-none border-0 border-b" />
                  <div className="grid gap-1 p-3">
                    <span className="cap">
                      {p.brand} · {p.subcategory}
                    </span>
                    <span className="text-[14px] font-semibold leading-5">{p.name}</span>
                    <span className="text-[14px]">{inr(p.price)}</span>
                    <span className="mt-1 flex flex-wrap gap-1">
                      {p.hygiene_sensitive ? <Chip tone="review">Hygiene</Chip> : null}
                      {p.requires_functional_test ? <Chip tone="review">Functional test</Chip> : null}
                      {p.has_battery ? <Chip>Battery</Chip> : null}
                      {p.is_premium ? <Chip>Premium</Chip> : null}
                    </span>
                  </div>
                </button>
              </li>
            ))}
          </ul>
        )}
      </Container>
      {sku ? <ProductDrawer sku={sku} onClose={() => open(null)} /> : null}
    </>
  );
}

function ProductDrawer({ sku, onClose }: { sku: string; onClose: () => void }) {
  const { data: p, error } = useApi(() => api.product(sku), [sku]);
  useEffect(() => {
    const k = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [onClose]);
  const mix = p?.return_stats?.route_mix ?? {};
  const total = ROUTES.reduce((s, r) => s + (mix[r] ?? 0), 0);
  return (
    <div className="fixed inset-0 z-50 flex justify-end" role="dialog" aria-modal="true" aria-label="Product detail">
      <button className="absolute inset-0 bg-black/40" aria-label="Close" onClick={onClose} />
      <div className="enter relative h-full w-full max-w-[520px] overflow-y-auto bg-white shadow-overlay" data-lenis-prevent>
        <div className="flex items-center justify-between bg-charcoal px-5 py-3 text-white">
          <span className="font-head text-[16px]">{sku}</span>
          <button onClick={onClose} className="p-1" aria-label="Close panel">
            <X size={18} />
          </button>
        </div>
        {error ? (
          <div className="p-5">
            <ErrorState error={error} />
          </div>
        ) : !p ? (
          <div className="p-5">
            <LoadingBlock rows={8} />
          </div>
        ) : (
          <div className="grid gap-5 p-5">
            <ProductImage src={p.image} alt={p.name} className="aspect-[4/3] w-full" />
            <div>
              <p className="cap">
                {CATEGORY_LABEL[p.category]} · {p.subcategory} · {p.brand}
              </p>
              <h2 className="text-[22px] leading-8 text-black">{p.name}</h2>
              <p className="mt-1 text-[14px] text-secondary">{p.description}</p>
            </div>
            <dl className="kv">
              <dt>Price</dt>
              <dd>{inr(p.price)}</dd>
              <dt>Unit cost</dt>
              <dd>{inr(p.unit_cost)}</dd>
              <dt>Supplier</dt>
              <dd>
                {p.supplier_name} ({p.supplier_id})
              </dd>
              <dt>Warranty</dt>
              <dd>{p.warranty_months ? `${p.warranty_months} months` : "None"}</dd>
              <dt>Hygiene sensitive</dt>
              <dd>{p.hygiene_sensitive ? "Yes" : "No"}</dd>
              <dt>Functional test</dt>
              <dd>{p.requires_functional_test ? "Required" : "Not required"}</dd>
              <dt>Battery</dt>
              <dd>{p.has_battery ? "Yes" : "No"}</dd>
              <dt>Premium</dt>
              <dd>{p.is_premium ? "Yes" : "No"}</dd>
            </dl>
            <section>
              <h3 className="mb-2 text-[16px] text-black">Return history</h3>
              <p className="text-[14px]">{p.return_stats?.returns ?? 0} returns on record</p>
              {total ? (
                <>
                  <div className="mt-2 flex h-2.5 overflow-hidden rounded" aria-hidden>
                    {ROUTES.map((r) => (mix[r] ? <span key={r} style={{ width: `${((mix[r] ?? 0) / total) * 100}%`, background: routeColor(r) }} /> : null))}
                  </div>
                  <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[12.5px]">
                    {ROUTES.map((r: Route) => (
                      <li key={r} className="inline-flex items-center gap-1.5">
                        <RouteShape route={r} /> {ROUTE_LABEL[r]} {mix[r] ?? 0}
                      </li>
                    ))}
                  </ul>
                </>
              ) : null}
              {(p.return_stats?.top_reasons ?? []).length ? (
                <table className="data mt-3">
                  <thead>
                    <tr>
                      <th>Top reasons</th>
                      <th className="n">Count</th>
                    </tr>
                  </thead>
                  <tbody>
                    {p.return_stats.top_reasons.map((r) => (
                      <tr key={r.reason}>
                        <td>{humanize(r.reason)}</td>
                        <td className="n">{r.count}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : null}
            </section>
          </div>
        )}
      </div>
    </div>
  );
}
