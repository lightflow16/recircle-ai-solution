export default function PageHeader({
  eyebrow,
  title,
  lede,
  actions,
  children,
}: {
  eyebrow?: string;
  title: React.ReactNode;
  lede?: React.ReactNode;
  actions?: React.ReactNode;
  children?: React.ReactNode;
}) {
  return (
    <div className="bg-black text-white">
      <div className="mx-auto max-w-[1360px] px-4 pb-8 pt-8 md:px-8">
        <Stripe />
        {eyebrow ? <p className="mb-1 text-[12px] uppercase tracking-[.06em] text-grey">{eyebrow}</p> : null}
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div className="min-w-0">
            <h1 className="text-[30px] leading-[38px] text-white md:text-[36px] md:leading-[44px]">{title}</h1>
            {lede ? <p className="mt-2 max-w-[72ch] text-[15px] leading-6 text-grey">{lede}</p> : null}
          </div>
          {actions ? <div className="flex flex-wrap gap-3">{actions}</div> : null}
        </div>
        {children}
      </div>
    </div>
  );
}

export function Stripe({ className = "mb-5" }: { className?: string }) {
  return (
    <div className={`flex h-1 w-36 ${className}`} aria-hidden>
      <span className="flex-1 bg-resale" />
      <span className="flex-1 bg-repair" />
      <span className="flex-1 bg-supplier" />
      <span className="flex-1 bg-recycle" />
    </div>
  );
}

export function Container({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return <div className={`mx-auto w-full max-w-[1360px] px-4 md:px-8 ${className}`}>{children}</div>;
}
