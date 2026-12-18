"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Search } from "lucide-react";
import { api } from "@/lib/api";
import { useApi } from "@/lib/useApi";
import { date, inr, pct } from "@/lib/format";
import PageHeader, { Container } from "@/components/PageHeader";
import { Chip } from "@/components/StatusChip";
import { EmptyState, ErrorState, LoadingBlock } from "@/components/States";

export default function CustomersPage() {
  const [q, setQ] = useState("");
  const [dq, setDq] = useState("");
  useEffect(() => {
    const t = setTimeout(() => setDq(q), 250);
    return () => clearTimeout(t);
  }, [q]);
  const { data, error, loading, reload } = useApi(() => api.customers(dq, 120), [dq]);
  return (
    <>
      <PageHeader eyebrow="Customers" title="Customers" lede="Synthetic customer records with loyalty tier, orders, returns and lifetime value." />
      <Container className="py-8">
        <label className="relative mb-4 block max-w-md">
          <span className="sr-only">Search customers</span>
          <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-secondary" aria-hidden />
          <input className="input !pl-9" placeholder="Name, email, phone or customer ID" value={q} onChange={(e) => setQ(e.target.value)} />
        </label>
        {error ? (
          <ErrorState error={error} onRetry={reload} />
        ) : loading && !data ? (
          <div className="panel panel-body">
            <LoadingBlock rows={10} />
          </div>
        ) : !data?.length ? (
          <EmptyState title="No customers found">Try a different name, email or ID.</EmptyState>
        ) : (
          <div className="panel overflow-x-auto">
            <table className="data">
              <thead>
                <tr>
                  <th>Customer</th>
                  <th>City</th>
                  <th>Tier</th>
                  <th className="n">Orders</th>
                  <th className="n">Returns</th>
                  <th className="n">Return rate</th>
                  <th className="n">Lifetime value</th>
                  <th>Joined</th>
                </tr>
              </thead>
              <tbody>
                {data.map((c) => (
                  <tr key={c.id}>
                    <td>
                      <Link href={`/customers/${c.id}`} className="font-semibold text-tone-blue hover:underline">
                        {c.name}
                      </Link>
                      <span className="cap block">
                        {c.id} · {c.email}
                      </span>
                    </td>
                    <td>{c.city}</td>
                    <td>
                      <Chip tone={c.loyalty_tier === "Platinum" || c.loyalty_tier === "Gold" ? "review" : "auto"}>{c.loyalty_tier}</Chip>
                    </td>
                    <td className="n">{c.orders_count}</td>
                    <td className="n">{c.returns_count}</td>
                    <td className="n">{pct(c.return_rate, 1)}</td>
                    <td className="n">{inr(c.lifetime_value)}</td>
                    <td className="whitespace-nowrap">{date(c.joined_at)}</td>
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
