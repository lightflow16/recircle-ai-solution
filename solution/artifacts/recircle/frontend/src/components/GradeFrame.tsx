import type { Grade } from "@/lib/types";
import { pct } from "@/lib/format";

const GRADE_TEXT: Record<Grade, string> = {
  A: "As new",
  B: "Minor wear",
  C: "Damaged, repairable",
  D: "Unsellable",
};

export default function GradeFrame({
  grade,
  confidence,
  size = "md",
  showLabel = false,
}: {
  grade: Grade | null | undefined;
  confidence?: number | null;
  size?: "sm" | "md" | "lg";
  showLabel?: boolean;
}) {
  const dims = size === "sm" ? "h-8 w-8 text-[17px] border-[1.5px]" : size === "lg" ? "h-16 w-16 text-[34px] border-2" : "h-[52px] w-[52px] text-[28px] border-2";
  return (
    <span className="inline-flex flex-col items-center gap-1">
      <span
        className={`grid place-items-center rounded-[4px] border-charcoal font-head text-black ${dims} ${grade ? "" : "border-dashed text-secondary"}`}
        aria-label={grade ? `Grade ${grade}` : "Grade not assessed"}
      >
        {grade ?? "–"}
      </span>
      {confidence !== undefined && confidence !== null && size !== "sm" ? (
        <span className="whitespace-nowrap text-[11px] leading-[14px] text-secondary">{pct(confidence)} confidence</span>
      ) : null}
      {showLabel && grade ? <span className="text-[11px] leading-[14px] text-secondary">{GRADE_TEXT[grade]}</span> : null}
    </span>
  );
}
