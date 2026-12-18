export default function Stamp({
  title,
  sub,
  pending = false,
  tone = "default",
  animate = false,
}: {
  title: string;
  sub?: string;
  pending?: boolean;
  tone?: "default" | "blocked";
  animate?: boolean;
}) {
  const color = tone === "blocked" ? "var(--color-blocked)" : pending ? "var(--color-secondary)" : "var(--color-charcoal)";
  return (
    <span
      className={`inline-block flex-none whitespace-nowrap px-3 py-1.5 text-[12px] leading-4 ${animate ? "animate-stamp" : ""}`}
      style={{
        border: `2px ${pending ? "dashed" : "solid"} ${color}`,
        outline: `1px ${pending ? "dashed" : "solid"} ${color}`,
        outlineOffset: 2,
        color,
        transform: "rotate(-2deg)",
      }}
    >
      <b className="block font-head text-[15px] font-medium">{title}</b>
      {sub}
    </span>
  );
}
