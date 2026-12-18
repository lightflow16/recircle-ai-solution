import { API_BASE } from "@/lib/api";

export function Skeleton({ className = "" }: { className?: string }) {
  return <div className={`skeleton ${className}`} aria-hidden />;
}

export function LoadingBlock({ rows = 4 }: { rows?: number }) {
  return (
    <div className="grid gap-3" role="status" aria-label="Loading">
      {Array.from({ length: rows }).map((_, i) => (
        <Skeleton key={i} className={`h-5 ${i % 3 === 2 ? "w-2/3" : "w-full"}`} />
      ))}
    </div>
  );
}

export function ErrorState({ error, onRetry }: { error: string; onRetry?: () => void }) {
  const unreachable = /not reachable|Failed to fetch/i.test(error);
  return (
    <div role="alert" className="rounded-[8px] border border-blocked bg-blocked-tint p-4 text-[14px]">
      <p className="font-semibold text-blocked">{unreachable ? "Backend not reachable" : "Request failed"}</p>
      <p className="mt-1 text-ink">
        {unreachable ? (
          <>
            Backend not reachable at {API_BASE}. Start it with <code className="font-mono text-[13px]">backend/run.sh</code>, then retry.
          </>
        ) : (
          error
        )}
      </p>
      {onRetry ? (
        <button className="btn btn-secondary btn-sm mt-3" onClick={onRetry}>
          Retry
        </button>
      ) : null}
    </div>
  );
}

export function EmptyState({ title, children }: { title: string; children?: React.ReactNode }) {
  return (
    <div className="rounded-[8px] border border-dashed border-border-dark bg-white p-6 text-center">
      <p className="font-head text-[16px] text-black">{title}</p>
      {children ? <div className="mt-1 text-[14px] text-secondary">{children}</div> : null}
    </div>
  );
}
