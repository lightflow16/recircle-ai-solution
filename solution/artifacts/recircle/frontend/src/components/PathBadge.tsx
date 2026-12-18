import type { Mode, Path } from "@/lib/types";
import { PATH_LABEL } from "@/lib/format";

const PATH_STYLE: Record<Path, string> = {
  standard: "border-rule bg-white text-ink",
  agentic: "border-tone-blue bg-tone-blue-tint text-tone-blue",
  specialist: "border-charcoal bg-charcoal text-white",
};

export default function PathBadge({ path }: { path: Path | null | undefined }) {
  if (!path) return <span className="cap">Not routed</span>;
  return (
    <span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2.5 py-px text-[12.5px] leading-[19px] ${PATH_STYLE[path] ?? ""}`}>
      <span aria-hidden className="inline-block h-1.5 w-1.5 rounded-full bg-current" />
      {PATH_LABEL[path] ?? path}
    </span>
  );
}

export function ModeBadge({ mode, dark = false }: { mode: Mode | string | null | undefined; dark?: boolean }) {
  if (!mode) return null;
  const label = mode === "live" ? "Live AI" : mode === "fallback" ? "Fallback" : mode === "deterministic" ? "Deterministic" : String(mode);
  const cls =
    mode === "live"
      ? dark
        ? "border-tone-blue-light text-tone-blue-light"
        : "border-tone-blue text-tone-blue bg-tone-blue-tint"
      : mode === "fallback"
        ? dark
          ? "border-border-dark text-grey"
          : "border-repair text-repair bg-repair-tint"
        : dark
          ? "border-border-dark text-grey"
          : "border-rule text-secondary bg-white";
  return <span className={`inline-flex items-center whitespace-nowrap rounded-[4px] border px-1.5 text-[11.5px] leading-[18px] ${cls}`}>{label}</span>;
}
