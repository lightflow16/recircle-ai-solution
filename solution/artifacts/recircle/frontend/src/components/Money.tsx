import { inr } from "@/lib/format";
export default function Money({ value, className = "" }: { value: number | null | undefined; className?: string }) {
  return <span className={`tabular-nums ${value !== null && value !== undefined && value < 0 ? "text-blocked" : ""} ${className}`}>{inr(value)}</span>;
}
