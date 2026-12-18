import {
  Bot,
  CheckCircle2,
  CircleDashed,
  GitFork,
  IndianRupee,
  Loader2,
  MessageSquare,
  Network,
  Receipt,
  ScanSearch,
  ShieldCheck,
  Truck,
} from "lucide-react";
import type { AgentId, AgentRun } from "@/lib/types";
import { AGENT_LABEL, num, usd } from "@/lib/format";
import { ModeBadge } from "./PathBadge";

export type StepState = "pending" | "running" | "done" | "skipped";

const ICON: Partial<Record<AgentId, typeof Bot>> = {
  orchestrator: Network,
  customer_order: Receipt,
  router: GitFork,
  product_inspection: ScanSearch,
  safety_compliance: ShieldCheck,
  safety_gate: ShieldCheck,
  recovery_value: IndianRupee,
  recovery_routing: Truck,
  customer_experience: MessageSquare,
};

export const DETERMINISTIC: AgentId[] = ["router", "safety_gate", "refund_policy"];

export default function AgentCard({
  agent,
  title,
  step,
  state,
  run,
}: {
  agent: AgentId;
  title?: string;
  step?: number;
  state: StepState;
  run?: AgentRun;
}) {
  const Icon = ICON[agent] ?? Bot;
  const deterministic = DETERMINISTIC.includes(agent);
  const name = run?.title || title || AGENT_LABEL[agent] || agent;
  return (
    <div
      className={`enter relative overflow-hidden rounded-[8px] border bg-white transition-colors ${
        state === "running" ? "border-tone-blue" : state === "done" ? "border-rule" : "border-dashed border-border-dark"
      } ${state === "pending" || state === "skipped" ? "opacity-70" : ""}`}
    >
      <div className="flex items-start gap-3 p-3.5">
        <span
          className={`grid h-9 w-9 flex-none place-items-center rounded-[4px] ${
            deterministic ? "border border-charcoal bg-white text-charcoal" : state === "done" || state === "running" ? "bg-tone-blue-tint text-tone-blue" : "bg-mist text-secondary"
          }`}
          aria-hidden
        >
          <Icon size={18} strokeWidth={1.75} />
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
            {step ? <span className="text-[12px] text-secondary">Step {step}</span> : null}
            <span className="font-head text-[15.5px] leading-[22px] text-black">{name}</span>
            {deterministic ? <span className="text-[11.5px] text-secondary">rule engine</span> : null}
            <span className="ml-auto flex items-center gap-1.5 text-[12px] text-secondary">
              {state === "running" ? (
                <>
                  <Loader2 size={14} className="animate-spin text-tone-blue" aria-hidden /> Running
                </>
              ) : state === "done" ? (
                <>
                  <CheckCircle2 size={14} className="text-resale" aria-hidden /> Done
                </>
              ) : state === "skipped" ? (
                "Skipped"
              ) : (
                <>
                  <CircleDashed size={14} aria-hidden /> Pending
                </>
              )}
            </span>
          </div>
          {run ? (
            <>
              <p className="mt-1 text-[13.5px] leading-5 text-ink">{run.summary}</p>
              <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11.5px] text-secondary">
                <ModeBadge mode={run.mode} />
                {run.model ? <span>{run.model}</span> : null}
                <span>{run.latency_ms < 1 ? "<1 ms" : `${num(run.latency_ms)} ms`}</span>
                {run.tokens_in || run.tokens_out ? (
                  <span>
                    {num(run.tokens_in)} in / {num(run.tokens_out)} out tokens
                  </span>
                ) : null}
                {run.cost_usd ? <span>{usd(run.cost_usd, 4)}</span> : null}
              </div>
            </>
          ) : state === "running" ? (
            <p className="mt-1 text-[13.5px] text-secondary">Working on the case evidence…</p>
          ) : state === "skipped" ? (
            <p className="mt-1 text-[13px] text-secondary">Not required on this path.</p>
          ) : null}
        </div>
      </div>
      {state === "running" ? <div className="shimmer-bar h-[3px] w-full" aria-hidden /> : null}
    </div>
  );
}
