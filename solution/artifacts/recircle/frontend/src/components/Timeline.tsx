import type { AgentId, AgentRun, CaseStatus, HumanTask, Path } from "@/lib/types";
import { CHECKPOINT_LABEL, ROLE_LABEL } from "@/lib/format";
import AgentCard, { type StepState } from "./AgentCard";
import PathBadge from "./PathBadge";
import StatusChip from "./StatusChip";
import Stamp from "./Stamp";

export interface TimelineStep {
  agent: AgentId;
  title?: string;
  step?: number;
  state: StepState;
  run?: AgentRun;
}

export const BASE_STEPS: AgentId[] = ["customer_order", "router", "product_inspection", "safety_compliance", "recovery_value"];

export default function Timeline({
  steps,
  checkpoints,
  status,
  path,
  live,
  error,
}: {
  steps: TimelineStep[];
  checkpoints: HumanTask[];
  status: CaseStatus | null;
  path: Path | null;
  live: boolean;
  error?: string | null;
}) {
  const orch = steps.find((s) => s.agent === "orchestrator");
  const workers = steps.filter((s) => s.agent !== "orchestrator" && s.agent !== "recovery_routing" && s.agent !== "customer_experience");
  const after = steps.filter((s) => s.agent === "recovery_routing" || s.agent === "customer_experience");
  const orchState: StepState = orch?.state ?? (live ? "running" : "pending");
  return (
    <div className="grid gap-4">
      <div className="rounded-[8px] bg-charcoal p-4 text-white">
        <div className="flex flex-wrap items-center gap-3">
          <span className="font-head text-[17px]">Returns Orchestrator</span>
          <span className="text-[12.5px] text-grey">
            {orchState === "done" ? "Recommendation issued" : live ? "Delegating to specialist agents" : "Idle"}
          </span>
          <span className="ml-auto flex flex-wrap items-center gap-2">
            {path ? <PathBadge path={path} /> : null}
            {status ? <StatusChip status={status} /> : null}
          </span>
        </div>
        {orch?.run ? <p className="mt-2 text-[13.5px] leading-5 text-[#D6D7DA]">{orch.run.summary}</p> : null}
        {live && orchState !== "done" ? <div className="shimmer-bar mt-3 h-[3px] w-full rounded opacity-60" aria-hidden /> : null}
      </div>

      <ol className="relative grid gap-3 pl-6" aria-label="Agent steps">
        <span className="absolute bottom-3 left-[9px] top-0 w-px bg-border-dark" aria-hidden />
        {workers.map((s) => (
          <li key={s.agent} className="relative">
            <span
              className={`absolute -left-[21px] top-5 h-3 w-3 rounded-full border-2 ${
                s.state === "done" ? "border-resale bg-resale" : s.state === "running" ? "border-tone-blue bg-white" : "border-border-dark bg-mist"
              }`}
              aria-hidden
            />
            <AgentCard agent={s.agent} title={s.title} step={s.step} state={s.state} run={s.run} />
          </li>
        ))}
        {orch && orch.state !== "pending" ? (
          <li className="relative">
            <span className={`absolute -left-[21px] top-5 h-3 w-3 rounded-full border-2 ${orch.state === "done" ? "border-charcoal bg-charcoal" : "border-tone-blue bg-white"}`} aria-hidden />
            <AgentCard agent="orchestrator" title={orch.title} step={orch.step} state={orch.state} run={orch.run} />
          </li>
        ) : null}
        {checkpoints.length ? (
          <li className="relative">
            <span className="absolute -left-[21px] top-5 h-3 w-3 rounded-full border-2 border-dashed border-charcoal bg-white" aria-hidden />
            <div className="enter rounded-[8px] border border-rule bg-white p-3.5">
              <p className="mb-3 text-[13px] text-secondary">Human checkpoints raised. The case waits for a named person to decide.</p>
              <div className="flex flex-wrap gap-4">
                {checkpoints.map((t) => (
                  <Stamp key={t.id} pending={t.status !== "done"} title={t.checkpoint} sub={`${CHECKPOINT_LABEL[t.checkpoint] ?? ""} · ${ROLE_LABEL[t.role] ?? t.role}`} animate />
                ))}
              </div>
            </div>
          </li>
        ) : null}
        {after.map((s) => (
          <li key={s.agent} className="relative">
            <span className={`absolute -left-[21px] top-5 h-3 w-3 rounded-full border-2 ${s.state === "done" ? "border-resale bg-resale" : "border-tone-blue bg-white"}`} aria-hidden />
            <AgentCard agent={s.agent} title={s.title} step={s.step} state={s.state} run={s.run} />
          </li>
        ))}
      </ol>
      {error ? (
        <p role="alert" className="rounded-[4px] border border-blocked bg-blocked-tint px-3 py-2 text-[13.5px] text-blocked">
          {error}
        </p>
      ) : null}
    </div>
  );
}
