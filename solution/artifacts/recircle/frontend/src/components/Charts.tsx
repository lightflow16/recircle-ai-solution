"use client";
import { useState } from "react";

export function BarLineChart({
  data,
  bar,
  line,
  barLabel,
  lineLabel,
  formatBar,
  formatLine,
  lineTarget,
  height = 220,
}: {
  data: { label: string; bar: number; line?: number }[];
  bar?: string;
  line?: string;
  barLabel: string;
  lineLabel?: string;
  formatBar: (n: number) => string;
  formatLine?: (n: number) => string;
  lineTarget?: number;
  height?: number;
}) {
  const [hover, setHover] = useState<number | null>(null);
  const W = 640;
  const H = height;
  const pad = { l: 8, r: 8, t: 16, b: 28 };
  const iw = W - pad.l - pad.r;
  const ih = H - pad.t - pad.b;
  const maxBar = Math.max(1, ...data.map((d) => d.bar));
  const lineVals = data.map((d) => d.line).filter((v): v is number => typeof v === "number");
  const lmin = Math.min(...lineVals, lineTarget ?? 1) - 0.05;
  const lmax = Math.max(...lineVals, lineTarget ?? 0) + 0.02;
  const bw = iw / Math.max(1, data.length);
  const ly = (v: number) => pad.t + ih - ((v - lmin) / Math.max(0.0001, lmax - lmin)) * ih;
  const pts = data.map((d, i) => (typeof d.line === "number" ? `${pad.l + bw * i + bw / 2},${ly(d.line)}` : null)).filter(Boolean);
  const h = hover !== null ? data[hover] : null;
  return (
    <figure className="relative">
      <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full" role="img" aria-label={`${barLabel}${lineLabel ? ` and ${lineLabel}` : ""} by week`} onMouseLeave={() => setHover(null)}>
        {[0.25, 0.5, 0.75, 1].map((g) => (
          <line key={g} x1={pad.l} x2={W - pad.r} y1={pad.t + ih - ih * g} y2={pad.t + ih - ih * g} stroke="#ECECF1" />
        ))}
        {data.map((d, i) => {
          const bh = (d.bar / maxBar) * ih;
          return (
            <g key={i} onMouseEnter={() => setHover(i)}>
              <rect x={pad.l + bw * i} y={pad.t} width={bw} height={ih} fill="transparent" />
              <rect x={pad.l + bw * i + bw * 0.18} y={pad.t + ih - bh} width={bw * 0.64} height={bh} fill={bar ?? "var(--color-tone-blue)"} opacity={hover === null || hover === i ? 1 : 0.5} rx={2} />
              {i % 2 === 0 || data.length <= 8 ? (
                <text x={pad.l + bw * i + bw / 2} y={H - 8} textAnchor="middle" fontSize="11" fill="#5A5D63">
                  {d.label}
                </text>
              ) : null}
            </g>
          );
        })}
        {lineTarget !== undefined && lineVals.length ? (
          <g>
            <line x1={pad.l} x2={W - pad.r} y1={ly(lineTarget)} y2={ly(lineTarget)} stroke="#1E2222" strokeDasharray="4 4" />
            <text x={W - pad.r} y={ly(lineTarget) - 4} textAnchor="end" fontSize="11" fill="#1E2222">
              Target {formatLine?.(lineTarget)}
            </text>
          </g>
        ) : null}
        {pts.length > 1 ? <polyline points={pts.join(" ")} fill="none" stroke={line ?? "var(--color-charcoal)"} strokeWidth={2} /> : null}
        {data.map((d, i) =>
          typeof d.line === "number" ? <circle key={i} cx={pad.l + bw * i + bw / 2} cy={ly(d.line)} r={hover === i ? 4.5 : 3} fill="#fff" stroke={line ?? "var(--color-charcoal)"} strokeWidth={2} /> : null,
        )}
      </svg>
      <figcaption className="mt-2 flex flex-wrap items-center gap-4 text-[12px] text-secondary">
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block h-2.5 w-2.5 rounded-sm" style={{ background: bar ?? "var(--color-tone-blue)" }} /> {barLabel}
        </span>
        {lineLabel ? (
          <span className="inline-flex items-center gap-1.5">
            <span className="inline-block h-0.5 w-4" style={{ background: line ?? "var(--color-charcoal)" }} /> {lineLabel}
          </span>
        ) : null}
        {h ? (
          <span className="ml-auto text-ink">
            {h.label}: {formatBar(h.bar)}
            {typeof h.line === "number" && formatLine ? ` · ${formatLine(h.line)}` : ""}
          </span>
        ) : null}
      </figcaption>
    </figure>
  );
}

export function HBar({ value, max, color = "var(--color-tone-blue)" }: { value: number; max: number; color?: string }) {
  return (
    <div className="h-2 min-w-[80px] overflow-hidden rounded bg-track" aria-hidden>
      <i className="block h-full rounded transition-[width] duration-700" style={{ width: `${Math.max(0, Math.min(100, (value / Math.max(1, max)) * 100))}%`, background: color }} />
    </div>
  );
}
