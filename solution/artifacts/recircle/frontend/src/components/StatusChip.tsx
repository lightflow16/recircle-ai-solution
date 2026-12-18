import type { CaseStatus, RefundStatus } from "@/lib/types";
import { REFUND_LABEL, STATUS_LABEL, humanize } from "@/lib/format";

type Tone = "auto" | "review" | "approved" | "blocked" | "info";

const TONE: Record<Tone, string> = {
  auto: "border-rule text-secondary bg-white",
  review: "border-charcoal text-charcoal bg-white",
  approved: "border-charcoal bg-charcoal text-white",
  blocked: "border-blocked bg-blocked-tint text-blocked font-semibold",
  info: "border-tone-blue text-tone-blue bg-tone-blue-tint",
};

const STATUS_TONE: Record<CaseStatus, Tone> = {
  registered: "auto",
  evaluating: "info",
  awaiting_evidence: "review",
  awaiting_approval: "review",
  on_hold: "blocked",
  approved: "approved",
  executing: "approved",
  completed: "approved",
};

export function Chip({ tone = "auto", children, title }: { tone?: Tone; children: React.ReactNode; title?: string }) {
  return (
    <span title={title} className={`inline-flex items-center whitespace-nowrap rounded-[4px] border px-2 py-px text-[12.5px] leading-[19px] ${TONE[tone]}`}>
      {children}
    </span>
  );
}

export default function StatusChip({ status }: { status: CaseStatus | null | undefined }) {
  if (!status) return <Chip>–</Chip>;
  return <Chip tone={STATUS_TONE[status] ?? "auto"}>{STATUS_LABEL[status] ?? humanize(status)}</Chip>;
}

export function RefundChip({ status }: { status: RefundStatus | null | undefined }) {
  if (!status) return <Chip>–</Chip>;
  const tone: Tone = status === "issued" ? "approved" : status === "eligible" ? "review" : "auto";
  return <Chip tone={tone}>{REFUND_LABEL[status] ?? humanize(status)}</Chip>;
}
