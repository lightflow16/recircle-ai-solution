"use client";
import Link from "next/link";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useApi } from "@/lib/useApi";
import { CATEGORY_LABEL, date, inr } from "@/lib/format";
import PageHeader, { Container } from "@/components/PageHeader";
import StatusChip, { RefundChip } from "@/components/StatusChip";
import { EmptyState, ErrorState, LoadingBlock } from "@/components/States";

export default function MyReturnsPage() {
  const { user } = useAuth();
  const customerId = user?.customer_id ?? null;
  const { data, error, loading, reload } = useApi(
    () => (customerId ? api.customer(customerId) : Promise.reject(new Error("This account is not linked to a customer record."))),
    [customerId],
  );
  const returns = data?.returns ?? [];

  return (
    <>
      <PageHeader
        eyebrow="Customer"
        title="My returns"
        lede={`Signed in as ${user?.name ?? ""}. Track each return, see the refund status and raise a dispute if something looks wrong.`}
      />
      <Container className="py-8">
        {error ? (
          <ErrorState error={error} onRetry={reload} />
        ) : loading && !data ? (
          <div className="panel panel-body">
            <LoadingBlock rows={5} />
          </div>
        ) : !returns.length ? (
          <EmptyState title="No returns yet">Returns you start in store or online will appear here.</EmptyState>
        ) : (
          <ul className="grid gap-3">
            {returns.map((r) => (
              <li key={r.id} className="panel flex flex-wrap items-center gap-4 p-4">
                <div className="min-w-[220px] flex-1">
                  <p className="font-head text-[16px] text-black">{r.product_name}</p>
                  <p className="text-[13.5px] text-secondary">
                    {r.id} · {CATEGORY_LABEL[r.category]} · {inr(r.price)} · Started {date(r.created_at)}
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <StatusChip status={r.status} />
                  <RefundChip status={r.refund_status} />
                </div>
                <Link href={`/track/${encodeURIComponent(r.id)}`} className="btn btn-secondary btn-sm">
                  Track return
                </Link>
              </li>
            ))}
          </ul>
        )}
      </Container>
    </>
  );
}
