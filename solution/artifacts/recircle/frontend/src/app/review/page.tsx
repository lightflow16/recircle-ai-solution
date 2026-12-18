"use client";
import Link from "next/link";
import { useState } from "react";
import { api } from "@/lib/api";
import { useApi } from "@/lib/useApi";
import type { HumanTask, ReturnCase, Role } from "@/lib/types";
import { ROLES } from "@/lib/types";
import { CATEGORY_LABEL, CHECKPOINT_LABEL, ROLE_LABEL, ageHours, ageLabel, isPast, dateTime, pct } from "@/lib/format";
import PageHeader, { Container } from "@/components/PageHeader";
import PathBadge from "@/components/PathBadge";
import RouteMarker from "@/components/RouteMarker";
import GradeFrame from "@/components/GradeFrame";
import Stamp from "@/components/Stamp";
import DecisionForm from "@/components/DecisionForm";
import { Chip } from "@/components/StatusChip";
import { EmptyState, ErrorState, LoadingBlock } from "@/components/States";
import { useAuth } from "@/lib/auth";

export default function ReviewPage() {
  const { user } = useAuth();
  const mineAvailable = !!user && user.can_decide.length > 0;
  const [mineOnly, setMineOnly] = useState(mineAvailable);
  const [role, setRole] = useState<Role | "">("");
  const { data, error, loading, reload } = useApi(() => api.tasks({ status: "open" }), []);
  const [flash, setFlash] = useState<string | null>(null);
  const isMine = (t: HumanTask) => !!user && user.can_decide.includes(t.checkpoint);
  const scoped = (data ?? []).filter((t) => !(mineOnly && mineAvailable) || isMine(t));
  const tasks = scoped.filter((t) => !role || t.role === role);
  const counts = ROLES.reduce<Record<string, number>>((acc, r) => ({ ...acc, [r]: scoped.filter((t) => t.role === r).length }), {});
  const mineCount = (data ?? []).filter(isMine).length;

  return (
    <>
      <PageHeader
        eyebrow="Human checkpoints"
        title="Review queue"
        lede="Agents prepare the evidence and a recommendation. A named person in the accountable role decides. Every decision binds to the case version and the audit trail."
      >
        <div className="mt-6 flex flex-wrap items-center gap-3 text-[13.5px]">
          {mineAvailable ? (
            <div className="flex gap-1 rounded-full border border-graphite p-0.5" role="group" aria-label="Scope">
              <button aria-pressed={mineOnly} onClick={() => setMineOnly(true)} className={`rounded-full px-4 py-1 ${mineOnly ? "bg-tone-blue text-white" : "text-grey hover:text-white"}`}>
                Mine to decide · {mineCount}
              </button>
              <button aria-pressed={!mineOnly} onClick={() => setMineOnly(false)} className={`rounded-full px-4 py-1 ${!mineOnly ? "bg-tone-blue text-white" : "text-grey hover:text-white"}`}>
                Show all · {(data ?? []).length}
              </button>
            </div>
          ) : (
            <span className="text-grey">Read-only view. Your role does not decide checkpoints.</span>
          )}
        </div>
        <div className="mt-3 flex flex-wrap gap-2" role="tablist" aria-label="Filter by role">
          <button role="tab" aria-selected={!role} onClick={() => setRole("")} className={`rounded-full border px-4 py-1.5 text-[13.5px] ${!role ? "border-white bg-white text-black" : "border-graphite text-grey hover:text-white"}`}>
            All roles · {scoped.length}
          </button>
          {ROLES.map((r) => (
            <button key={r} role="tab" aria-selected={role === r} onClick={() => setRole(r)} className={`rounded-full border px-4 py-1.5 text-[13.5px] ${role === r ? "border-white bg-white text-black" : "border-graphite text-grey hover:text-white"}`}>
              {ROLE_LABEL[r]} · {counts[r] ?? 0}
            </button>
          ))}
        </div>
      </PageHeader>
      <Container className="py-8">
        {flash ? (
          <p role="status" className="mb-4 rounded-[4px] border border-resale bg-resale-tint px-4 py-2.5 text-[14px] text-resale">
            {flash}
          </p>
        ) : null}
        {error ? (
          <ErrorState error={error} onRetry={reload} />
        ) : loading && !data ? (
          <div className="panel panel-body">
            <LoadingBlock rows={8} />
          </div>
        ) : !tasks.length ? (
          <EmptyState title="No open checkpoints">
            {mineOnly && mineAvailable ? "Nothing waiting for you to decide. Use Show all to see other roles' checkpoints. " : role ? "Nothing waiting for this role. " : "Nothing waiting. "}Run a case from the <Link href="/returns/new" className="text-tone-blue underline">returns desk</Link> to create one.
          </EmptyState>
        ) : (
          <ul className="grid gap-4">
            {tasks.map((t) => (
              <TaskRow
                key={t.id}
                t={t}
                isMine={isMine(t)}
                onDone={(c) => {
                  setFlash(`Decision recorded on ${c.id}. Case status: ${c.status.replace(/_/g, " ")}.`);
                  reload();
                }}
              />
            ))}
          </ul>
        )}
      </Container>
    </>
  );
}

function TaskRow({ t, onDone, isMine }: { t: HumanTask; onDone: (c: ReturnCase) => void; isMine: boolean }) {
  const [open, setOpen] = useState(false);
  const [c, setC] = useState<ReturnCase | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const age = ageHours(t.created_at);
  const overdue = isPast(t.due_at);
  const expand = async () => {
    setOpen((o) => !o);
    if (!c) {
      try {
        setC(await api.returnCase(t.return_id));
      } catch (e) {
        setErr(e instanceof Error ? e.message : String(e));
      }
    }
  };
  return (
    <li className="panel">
      <div className="flex flex-wrap items-center gap-4 p-4">
        <Stamp pending title={t.checkpoint} sub={CHECKPOINT_LABEL[t.checkpoint]} />
        <div className="min-w-[220px] flex-1">
          <p className="font-head text-[16px] text-black">{t.title}</p>
          <p className="text-[13.5px] text-secondary">
            <Link href={`/returns/${encodeURIComponent(t.return_id)}#checkpoints`} className="font-semibold text-tone-blue hover:underline">
              {t.return_id}
            </Link>{" "}
            · {t.product_name} · {CATEGORY_LABEL[t.category]}
          </p>
          <p className="mt-1 text-[14px]">{t.reason}</p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <PathBadge path={t.path} />
          <GradeFrame grade={t.grade} size="sm" />
          {t.confidence !== null && t.confidence !== undefined ? <span className="cap">{pct(t.confidence)}</span> : null}
          <RouteMarker route={t.proposed_route} size="sm" />
        </div>
        <div className="grid min-w-[140px] justify-items-end gap-1 text-right text-[12.5px]">
          <Chip>{ROLE_LABEL[t.role]}</Chip>
          <span className={overdue ? "font-semibold text-blocked" : "text-secondary"}>
            Waiting {ageLabel(t.created_at)}
            {overdue ? " · past SLA" : age > 0 ? ` · due ${dateTime(t.due_at)}` : ""}
          </span>
        </div>
        <button className={`btn btn-sm ${isMine ? "btn-primary" : "btn-secondary"}`} onClick={expand} aria-expanded={open}>
          {open ? "Close" : isMine ? "Decide" : "View"}
        </button>
      </div>
      {open ? (
        <div className="border-t border-rule p-4">
          {err ? <ErrorState error={err} /> : null}
          {c ? (
            <>
              {c.recommendation ? (
                <p className="mb-3 text-[13.5px]">
                  <span className="font-semibold">AI rationale: </span>
                  {c.recommendation.rationale}
                </p>
              ) : null}
              {c.safety?.blocked_routes?.length ? (
                <p className="mb-3 flex flex-wrap items-center gap-2 text-[13px]">
                  <span className="text-secondary">Blocked by safety gate:</span>
                  {c.safety.blocked_routes.map((r) => (
                    <RouteMarker key={r} route={r} blocked size="sm" />
                  ))}
                </p>
              ) : null}
              <DecisionForm task={t} blockedRoutes={c.safety?.blocked_routes ?? []} proposedRoute={c.recommendation?.route ?? t.proposed_route} proposedGrade={c.grade} onDone={onDone} />
            </>
          ) : !err ? (
            <LoadingBlock rows={3} />
          ) : null}
        </div>
      ) : null}
    </li>
  );
}
