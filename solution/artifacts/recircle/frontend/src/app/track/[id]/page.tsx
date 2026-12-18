"use client";
import { useParams } from "next/navigation";
import { useState } from "react";
import { Check } from "lucide-react";
import { api } from "@/lib/api";
import { useApi } from "@/lib/useApi";
import type { CaseStatus } from "@/lib/types";
import { REFUND_LABEL, ROUTE_LABEL, date, dateTime, inr } from "@/lib/format";
import ProductImage from "@/components/ProductImage";
import { ErrorState, LoadingBlock } from "@/components/States";

const STEPS: { key: string; label: string; statuses: CaseStatus[] }[] = [
  { key: "received", label: "Return received", statuses: ["registered", "evaluating", "awaiting_evidence", "awaiting_approval", "on_hold", "approved", "executing", "completed"] },
  { key: "assessed", label: "Item assessed", statuses: ["awaiting_evidence", "awaiting_approval", "on_hold", "approved", "executing", "completed"] },
  { key: "approved", label: "Outcome confirmed", statuses: ["approved", "executing", "completed"] },
  { key: "completed", label: "Completed", statuses: ["completed"] },
];

const OUTCOME_TEXT: Record<string, string> = {
  resale: "Your item will be checked and offered to another customer.",
  repair: "Your item will be repaired and offered again.",
  supplier_return: "Your item is going back to the manufacturer.",
  recycle: "Your item will be recycled through an approved partner.",
};

export default function TrackPage() {
  const { id } = useParams<{ id: string }>();
  const { data: c, error, reload, setData } = useApi(() => api.returnCase(id), [id]);
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  if (error) {
    return (
      <div className="mx-auto max-w-[960px] px-4 py-10">
        <ErrorState error={error} onRetry={reload} />
      </div>
    );
  }
  if (!c) {
    return (
      <div className="mx-auto max-w-[960px] px-4 py-10">
        <LoadingBlock rows={8} />
      </div>
    );
  }
  const customerMsgs = (c.messages ?? []).filter((m) => m.audience === "customer");
  const evidenceUsed = (c.evidence ?? []).map((e) => e.label);
  const needsEvidence = c.status === "awaiting_evidence";
  const disputed = (c.tasks ?? []).some((t) => t.checkpoint === "HC-DISPUTE");

  return (
    <div className="bg-white">
      <div className="mx-auto grid max-w-[960px] gap-8 px-4 py-10">
        <div className="flex flex-wrap items-center gap-5">
          <ProductImage src={c.product?.image} alt={c.product_name} className="h-24 w-24" />
          <div>
            <p className="cap">Return {c.id}</p>
            <h1 className="text-[28px] leading-9 text-black">{c.product_name}</h1>
            <p className="text-[14px] text-secondary">
              Returned {date(c.created_at)} at {c.store_name} · Order {c.order?.id}
            </p>
          </div>
        </div>

        <ol className="grid gap-0 sm:grid-cols-4" aria-label="Return progress">
          {STEPS.map((s, i) => {
            const done = s.statuses.includes(c.status);
            return (
              <li key={s.key} className="flex items-center gap-3 border-t-4 pt-3 sm:block" style={{ borderColor: done ? "var(--color-resale)" : "var(--color-rule)" }}>
                <span className={`grid h-6 w-6 place-items-center rounded-full text-[12px] ${done ? "bg-resale text-white" : "border border-rule text-secondary"}`}>{done ? <Check size={14} aria-hidden /> : i + 1}</span>
                <span className={`text-[14px] sm:mt-2 sm:block ${done ? "font-semibold" : "text-secondary"}`}>{s.label}</span>
              </li>
            );
          })}
        </ol>

        {needsEvidence ? (
          <p className="rounded-[8px] border border-repair bg-repair-tint p-4 text-[14px]">We need a little more information to finish assessing your item: {(c.missing_evidence ?? []).join(", ")}. A colleague will contact you.</p>
        ) : null}

        <div className="grid gap-4 md:grid-cols-2">
          <section className="rounded-[8px] border border-rule p-5">
            <h2 className="text-[18px] text-black">Refund</h2>
            <p className="mt-2 font-head text-[26px] text-black">{inr(c.refund?.amount)}</p>
            <p className="text-[14px]">{REFUND_LABEL[c.refund?.status ?? c.refund_status] ?? c.refund_status}</p>
            <p className="mt-2 text-[13px] text-secondary">Your refund follows our returns policy ({c.refund?.policy_ref}) and is not affected by what happens to the item.</p>
          </section>
          <section className="rounded-[8px] border border-rule p-5">
            <h2 className="text-[18px] text-black">What happens to your item</h2>
            {c.final_route ? (
              <>
                <p className="mt-2 font-semibold">{ROUTE_LABEL[c.final_route]}</p>
                <p className="text-[14px] text-secondary">{OUTCOME_TEXT[c.final_route]}</p>
              </>
            ) : (
              <p className="mt-2 text-[14px] text-secondary">Our team is still reviewing your item. We will let you know once a decision is made.</p>
            )}
            {evidenceUsed.length ? <p className="mt-3 text-[13px] text-secondary">Based on: {evidenceUsed.join(", ")}.</p> : null}
          </section>
        </div>

        <section>
          <h2 className="mb-3 text-[18px] text-black">Messages</h2>
          {customerMsgs.length ? (
            <ul className="grid gap-3">
              {customerMsgs.map((m) => (
                <li key={m.id} className="rounded-[8px] border border-rule p-4">
                  <p className="cap">
                    {dateTime(m.created_at)} · {m.channel}
                  </p>
                  <p className="mt-1 font-semibold">{m.subject}</p>
                  <p className="mt-1 whitespace-pre-line text-[14px]">{m.body}</p>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-[14px] text-secondary">No messages yet.</p>
          )}
        </section>

        <section className="rounded-[8px] bg-mist p-5">
          {msg ? <p className="mb-3 text-[14px] font-semibold">{msg}</p> : null}
          {disputed ? (
            <p className="text-[14px]">Your dispute is with our customer service team. They will contact you directly.</p>
          ) : !open ? (
            <div className="flex flex-wrap items-center justify-between gap-3">
              <p className="text-[14px]">Do you disagree with the assessment of your item?</p>
              <button className="btn btn-secondary" onClick={() => setOpen(true)}>
                Dispute this outcome
              </button>
            </div>
          ) : (
            <form
              className="grid gap-3"
              onSubmit={async (e) => {
                e.preventDefault();
                if (!reason.trim()) return;
                setBusy(true);
                try {
                  const nc = await api.dispute(c.id, reason.trim());
                  setData(nc);
                  setMsg("Thank you. Your dispute has been passed to customer service.");
                  setOpen(false);
                } catch (e2) {
                  setMsg(e2 instanceof Error ? e2.message : String(e2));
                } finally {
                  setBusy(false);
                }
              }}
            >
              <div className="field">
                <label htmlFor="d-reason">Tell us what you disagree with</label>
                <textarea id="d-reason" className="textarea" value={reason} onChange={(e) => setReason(e.target.value)} />
              </div>
              <div className="flex gap-3">
                <button className="btn btn-primary" disabled={busy || !reason.trim()}>
                  {busy ? "Sending…" : "Send dispute"}
                </button>
                <button type="button" className="btn btn-quiet" onClick={() => setOpen(false)}>
                  Cancel
                </button>
              </div>
            </form>
          )}
        </section>
      </div>
    </div>
  );
}
