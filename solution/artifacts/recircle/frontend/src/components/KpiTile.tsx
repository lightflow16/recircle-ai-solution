export default function KpiTile({
  label,
  value,
  sub,
  target,
  status,
  dark = false,
}: {
  label: string;
  value: React.ReactNode;
  sub?: React.ReactNode;
  target?: string;
  status?: "met" | "not_met" | null;
  dark?: boolean;
}) {
  return (
    <div className={`flex flex-col gap-1 rounded-[8px] border p-4 ${dark ? "border-graphite bg-charcoal text-white" : "border-rule bg-white"}`}>
      <span className={`text-[12.5px] leading-[18px] ${dark ? "text-grey" : "text-secondary"}`}>{label}</span>
      <span className={`font-head text-[28px] leading-9 ${dark ? "text-white" : "text-black"}`}>{value}</span>
      {sub ? <span className={`text-[12px] leading-4 ${dark ? "text-grey" : "text-secondary"}`}>{sub}</span> : null}
      {target ? (
        <span className="mt-1 flex items-center gap-1.5 text-[12px] leading-4">
          {status ? (
            <span
              aria-hidden
              className={`inline-block h-2 w-2 rounded-full ${status === "met" ? "bg-resale" : "bg-repair"}`}
            />
          ) : null}
          <span className={dark ? "text-grey" : "text-secondary"}>
            {target}
            {status ? (status === "met" ? " · on target" : " · below target") : ""}
          </span>
        </span>
      ) : null}
    </div>
  );
}
