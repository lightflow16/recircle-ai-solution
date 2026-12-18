"use client";
/* eslint-disable @next/next/no-img-element */
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { Check, Search, Upload } from "lucide-react";
import { api, mediaUrl } from "@/lib/api";
import { useApi } from "@/lib/useApi";
import { useAuth, USER_ROLE_LABEL } from "@/lib/auth";
import type { Category, ChecklistItem, Customer, Order, OrderLine, Scenario } from "@/lib/types";
import { CATEGORY_LABEL, date, humanize, inr } from "@/lib/format";
import PageHeader, { Container } from "@/components/PageHeader";
import PathBadge from "@/components/PathBadge";
import RouteMarker from "@/components/RouteMarker";
import { Chip } from "@/components/StatusChip";
import { EmptyState, ErrorState, LoadingBlock } from "@/components/States";

type Step = 0 | 1 | 2 | 3;
const STEPS = ["Item", "Return details", "Evidence", "Review and submit"];

const DECLARATIONS = [
  { id: "customer_confirms_ownership", label: "Customer confirms the item was purchased by them and is the item returned" },
  { id: "personal_data_removed", label: "Customer has removed personal data and accounts (devices)" },
  { id: "information_accurate", label: "Customer confirms the information given is accurate" },
];

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type Dict = Record<string, any>;

export default function NewReturnPage() {
  const { user } = useAuth();
  if (user && !user.can_create_returns) {
    return (
      <>
        <PageHeader eyebrow="Returns desk" title="Start a return" />
        <Container className="py-8">
          <EmptyState title="Read-only for your role">
            {USER_ROLE_LABEL[user.role] ?? user.role} accounts cannot start returns. Sign in as a store associate or returns operations user to use the returns desk.
          </EmptyState>
        </Container>
      </>
    );
  }
  return <NewReturnDesk />;
}

function NewReturnDesk() {
  const router = useRouter();
  const [step, setStep] = useState<Step>(0);
  const [mode, setMode] = useState<"scenario" | "search">("scenario");
  const [scenario, setScenario] = useState<Scenario | null>(null);
  const [order, setOrder] = useState<(Order & { customer?: Customer }) | null>(null);
  const [line, setLine] = useState<OrderLine | null>(null);
  const [channel, setChannel] = useState<"store" | "ecommerce">("store");
  const [storeId, setStoreId] = useState("");
  const [reasonCode, setReasonCode] = useState("");
  const [reasonText, setReasonText] = useState("");
  const [checklist, setChecklist] = useState<Dict>({});
  const [notes, setNotes] = useState("");
  const [files, setFiles] = useState<{ file: File; label: string }[]>([]);
  const [declarations, setDeclarations] = useState<Record<string, boolean>>({
    customer_confirms_ownership: true,
    personal_data_removed: true,
    information_accurate: true,
  });
  const [busy, setBusy] = useState(false);
  const [submitErr, setSubmitErr] = useState<string | null>(null);

  const scenarios = useApi(() => api.scenarios(), []);
  const stores = useApi(() => api.stores(), []);
  const reasons = useApi(() => api.reasons(), []);
  const category: Category | null = line?.category ?? scenario?.category ?? null;
  const checklistDef = useApi<ChecklistItem[]>(() => (category ? api.checklist(category) : Promise.resolve([])), [category]);

  const chooseScenario = async (s: Scenario) => {
    setScenario(s);
    setReasonCode(s.reason_code);
    setReasonText(s.reason_text);
    setChecklist({ ...(s.checklist ?? {}) });
    setNotes(s.notes ?? "");
    if (s.declarations) setDeclarations((d) => ({ ...d, ...s.declarations }));
    try {
      const o = await api.order(s.order_id);
      setOrder(o);
      const l = o.lines.find((x) => x.id === s.line_id) ?? null;
      setLine(l);
      setChannel(o.channel);
      setStoreId(o.store_id);
    } catch {
      setOrder(null);
      setLine(null);
    }
    setStep(1);
  };

  const chooseLine = (o: Order, l: OrderLine) => {
    setScenario(null);
    setOrder(o);
    setLine(l);
    setChannel(o.channel);
    setStoreId(o.store_id);
    setReasonCode("");
    setReasonText("");
    setChecklist({});
    setNotes("");
    setStep(1);
  };

  const reasonOpts = useMemo(() => (reasons.data ?? []).filter((r) => !category || (r.categories ?? []).includes(category)), [reasons.data, category]);
  const missingRequired = (checklistDef.data ?? []).filter((i) => i.required && (checklist[i.id] === undefined || checklist[i.id] === ""));

  const canNext = step === 0 ? !!(order && line) || !!scenario : step === 1 ? !!(reasonCode && storeId) : true;

  const submit = async () => {
    if (!order || !line) {
      setSubmitErr("Select an order line first.");
      return;
    }
    setBusy(true);
    setSubmitErr(null);
    try {
      const c = await api.createReturn({
        order_id: order.id,
        line_id: line.id,
        channel,
        store_id: storeId,
        reason_code: reasonCode,
        reason_text: reasonText,
        checklist,
        notes,
        photos: (scenario?.photos ?? []).map((p) => ({ label: p.label, url: p.url, findings: p.findings })),
        declarations,
      });
      for (const f of files) {
        try {
          await api.uploadPhoto(c.id, f.file, f.label || f.file.name);
        } catch {
          /* non-blocking */
        }
      }
      router.push(`/returns/${encodeURIComponent(c.id)}?run=1`);
    } catch (e) {
      setSubmitErr(e instanceof Error ? e.message : String(e));
      setBusy(false);
    }
  };

  return (
    <>
      <PageHeader
        eyebrow="Returns desk"
        title="Register a return"
        lede="One case record per return. The desk captures order, reason and evidence; agents then assess, and people approve where a checkpoint applies."
      >
        <ol className="mt-6 flex flex-wrap gap-2" aria-label="Steps">
          {STEPS.map((s, i) => (
            <li key={s}>
              <button
                type="button"
                onClick={() => i < step && setStep(i as Step)}
                disabled={i > step}
                aria-current={i === step ? "step" : undefined}
                className={`flex items-center gap-2 rounded-full border px-4 py-1.5 text-[13.5px] ${
                  i === step ? "border-white bg-white text-black" : i < step ? "border-border-dark text-white hover:bg-graphite" : "border-graphite text-grey"
                }`}
              >
                <span className={`grid h-5 w-5 place-items-center rounded-full text-[11px] ${i < step ? "bg-resale text-white" : i === step ? "bg-black text-white" : "border border-graphite"}`}>
                  {i < step ? <Check size={12} aria-hidden /> : i + 1}
                </span>
                {s}
              </button>
            </li>
          ))}
        </ol>
      </PageHeader>

      <Container className="py-8">
        {(order || scenario) && step > 0 ? <Selection order={order} line={line} scenario={scenario} /> : null}

        {step === 0 ? (
          <div className="grid gap-5">
            <div className="flex gap-1 self-start rounded-full border border-rule bg-white p-1" role="tablist">
              {(["scenario", "search"] as const).map((m) => (
                <button
                  key={m}
                  role="tab"
                  aria-selected={mode === m}
                  onClick={() => setMode(m)}
                  className={`rounded-full px-5 py-2 text-[14px] ${mode === m ? "bg-charcoal text-white" : "text-ink hover:bg-mist"}`}
                >
                  {m === "scenario" ? "Prepared demo scenarios" : "Find customer and order"}
                </button>
              ))}
            </div>
            {mode === "scenario" ? (
              scenarios.error ? (
                <ErrorState error={scenarios.error} onRetry={scenarios.reload} />
              ) : scenarios.loading && !scenarios.data ? (
                <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
                  {[0, 1, 2].map((i) => (
                    <div key={i} className="panel panel-body">
                      <LoadingBlock rows={4} />
                    </div>
                  ))}
                </div>
              ) : (
                <ul className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
                  {(scenarios.data ?? []).map((s) => (
                    <li key={s.id}>
                      <button
                        onClick={() => chooseScenario(s)}
                        className="panel group flex h-full w-full flex-col gap-3 p-5 text-left transition-colors hover:border-tone-blue"
                      >
                        <div className="flex flex-wrap items-center gap-2">
                          <Chip>{CATEGORY_LABEL[s.category] ?? s.category}</Chip>
                          <span className="cap ml-auto">{s.id}</span>
                        </div>
                        <span className="font-head text-[17px] leading-6 text-black">{s.title}</span>
                        <span className="text-[13.5px] leading-5 text-secondary">{s.description}</span>
                        <span className="mt-auto flex flex-wrap items-center gap-2 border-t border-rule pt-3">
                          <span className="cap">Expected</span>
                          <PathBadge path={s.expected_path} />
                          <RouteMarker route={s.expected_route} size="sm" />
                          <span className="ml-auto text-[13.5px] text-tone-blue group-hover:underline">Use scenario</span>
                        </span>
                      </button>
                    </li>
                  ))}
                </ul>
              )
            ) : (
              <CustomerSearch onPick={chooseLine} />
            )}
          </div>
        ) : null}

        {step === 1 ? (
          <div className="panel panel-body grid gap-5 md:grid-cols-2">
            <fieldset className="field">
              <legend className="field-label mb-1">Channel</legend>
              <div className="flex gap-2">
                {(["store", "ecommerce"] as const).map((ch) => (
                  <label key={ch} className={`flex flex-1 cursor-pointer items-center justify-center rounded-[4px] border px-3 py-2 text-[14px] ${channel === ch ? "border-tone-blue bg-tone-blue-tint text-tone-blue" : "border-[#a9abb2] bg-white"}`}>
                    <input type="radio" className="sr-only" name="channel" checked={channel === ch} onChange={() => setChannel(ch)} />
                    {ch === "store" ? "Store desk" : "E-commerce return"}
                  </label>
                ))}
              </div>
            </fieldset>
            <div className="field">
              <label htmlFor="store">Store or returns location</label>
              <select id="store" className="select" value={storeId} onChange={(e) => setStoreId(e.target.value)}>
                <option value="">Select a location</option>
                {(stores.data ?? []).map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name} · {s.city} ({s.id})
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <label htmlFor="reason">Return reason</label>
              <select id="reason" className="select" value={reasonCode} onChange={(e) => setReasonCode(e.target.value)}>
                <option value="">Select a reason</option>
                {reasonOpts.map((r) => (
                  <option key={r.code} value={r.code}>
                    {r.label}
                  </option>
                ))}
              </select>
            </div>
            <div className="field md:col-span-2">
              <label htmlFor="reason-text">Customer’s words</label>
              <textarea id="reason-text" className="textarea" value={reasonText} onChange={(e) => setReasonText(e.target.value)} placeholder="Record what the customer says, in their words" />
            </div>
          </div>
        ) : null}

        {step === 2 ? (
          <div className="grid gap-6">
            <section className="panel">
              <div className="panel-head">
                <h2>{category ? `${CATEGORY_LABEL[category]} checklist` : "Checklist"}</h2>
                {missingRequired.length ? <Chip tone="review">{missingRequired.length} required item{missingRequired.length > 1 ? "s" : ""} not answered</Chip> : <Chip tone="approved">Required items answered</Chip>}
              </div>
              <div className="panel-body">
                {checklistDef.error ? <ErrorState error={checklistDef.error} /> : null}
                <div className="grid gap-x-8 gap-y-4 md:grid-cols-2">
                  {(checklistDef.data ?? []).map((item) => (
                    <ChecklistField key={item.id} item={item} value={checklist[item.id]} onChange={(v) => setChecklist((c) => ({ ...c, [item.id]: v }))} />
                  ))}
                </div>
                <p className="cap mt-4">Unanswered required items are recorded as missing evidence; the case goes to awaiting evidence rather than a guessed disposition.</p>
              </div>
            </section>
            <section className="panel">
              <div className="panel-head">
                <h2>Photos</h2>
                <span className="cap">{(scenario?.photos ?? []).length + files.length} attached</span>
              </div>
              <div className="panel-body grid gap-4">
                {(scenario?.photos ?? []).length ? (
                  <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
                    {(scenario?.photos ?? []).map((p) => (
                      <li key={p.label} className="overflow-hidden rounded-[4px] border border-rule">
                        <img src={mediaUrl(p.url)} alt={p.label} className="aspect-[4/3] w-full bg-mist object-cover" />
                        <div className="p-2 text-[12px]">
                          <p className="font-semibold">{p.label}</p>
                          {(p.findings ?? []).map((f) => (
                            <p key={f} className="text-secondary">
                              {f}
                            </p>
                          ))}
                        </div>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="cap">No prepared photos for this item. Add photos taken at the desk.</p>
                )}
                <label className="flex cursor-pointer items-center gap-3 self-start rounded-full border border-dashed border-charcoal px-5 py-2 text-[14px] hover:bg-mist">
                  <Upload size={16} aria-hidden /> Add desk photos
                  <input
                    type="file"
                    accept="image/*"
                    multiple
                    className="sr-only"
                    onChange={(e) => {
                      const list = Array.from(e.target.files ?? []).map((f) => ({ file: f, label: f.name.replace(/\.[^.]+$/, "") }));
                      setFiles((prev) => [...prev, ...list]);
                    }}
                  />
                </label>
                {files.length ? (
                  <ul className="grid gap-2 text-[13.5px]">
                    {files.map((f, i) => (
                      <li key={i} className="flex items-center gap-3">
                        <input className="input max-w-xs" value={f.label} aria-label="Photo label" onChange={(e) => setFiles((p) => p.map((x, j) => (j === i ? { ...x, label: e.target.value } : x)))} />
                        <span className="cap">{f.file.name}</span>
                        <button className="btn btn-quiet btn-sm" onClick={() => setFiles((p) => p.filter((_, j) => j !== i))}>
                          Remove
                        </button>
                      </li>
                    ))}
                  </ul>
                ) : null}
              </div>
            </section>
            <section className="panel panel-body grid gap-5 md:grid-cols-2">
              <div className="field">
                <label htmlFor="notes">Desk notes</label>
                <textarea id="notes" className="textarea !min-h-[120px]" value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="What the colleague observed at the desk" />
              </div>
              <fieldset className="grid content-start gap-2">
                <legend className="field-label mb-1">Customer declarations</legend>
                {DECLARATIONS.map((d) => (
                  <label key={d.id} className="flex items-start gap-2 text-[14px]">
                    <input type="checkbox" className="mt-1 h-4 w-4 accent-tone-blue" checked={!!declarations[d.id]} onChange={(e) => setDeclarations((x) => ({ ...x, [d.id]: e.target.checked }))} />
                    {d.label}
                  </label>
                ))}
              </fieldset>
            </section>
          </div>
        ) : null}

        {step === 3 ? (
          <div className="panel panel-body grid gap-6 md:grid-cols-2">
            <dl className="kv">
              <dt>Order</dt>
              <dd>{order?.id ?? "–"}</dd>
              <dt>Item</dt>
              <dd>
                {line?.product_name} ({line?.sku})
              </dd>
              <dt>Channel</dt>
              <dd>{channel === "store" ? "Store desk" : "E-commerce"}</dd>
              <dt>Location</dt>
              <dd>{(stores.data ?? []).find((s) => s.id === storeId)?.name ?? storeId}</dd>
              <dt>Reason</dt>
              <dd>{(reasons.data ?? []).find((r) => r.code === reasonCode)?.label ?? humanize(reasonCode)}</dd>
              <dt>Customer’s words</dt>
              <dd>{reasonText || "–"}</dd>
              <dt>Photos</dt>
              <dd>{(scenario?.photos ?? []).length + files.length}</dd>
              <dt>Missing required</dt>
              <dd>{missingRequired.length ? missingRequired.map((m) => m.label).join(", ") : "None"}</dd>
            </dl>
            <div className="grid content-start gap-3 rounded-[8px] bg-mist p-4 text-[14px]">
              <p className="font-head text-[16px] text-black">What happens next</p>
              <p>The case is registered and the Returns Orchestrator runs: Customer & Order check, product/return router, Product Inspection, Safety & Compliance, Recovery Value, then a recommendation.</p>
              <p className="text-secondary">Refund entitlement is set by the refund policy service from order data and the return window. Agents cannot change it.</p>
            </div>
            {submitErr ? (
              <div className="md:col-span-2">
                <ErrorState error={submitErr} />
              </div>
            ) : null}
          </div>
        ) : null}

        <div className="mt-6 flex flex-wrap items-center justify-between gap-3">
          <button className="btn btn-secondary" onClick={() => setStep((s) => Math.max(0, s - 1) as Step)} disabled={step === 0 || busy}>
            Back
          </button>
          {step < 3 ? (
            step > 0 ? (
              <button className="btn btn-primary" onClick={() => setStep((s) => (s + 1) as Step)} disabled={!canNext}>
                Continue
              </button>
            ) : null
          ) : (
            <button className="btn btn-primary" onClick={submit} disabled={busy || !order || !line}>
              {busy ? "Registering…" : "Register and run assessment"}
            </button>
          )}
        </div>
      </Container>
    </>
  );
}

function Selection({ order, line, scenario }: { order: (Order & { customer?: Customer }) | null; line: OrderLine | null; scenario: Scenario | null }) {
  return (
    <div className="mb-6 flex flex-wrap items-center gap-x-6 gap-y-2 rounded-[8px] border border-rule bg-white px-5 py-3 text-[13.5px]">
      {scenario ? (
        <span>
          <span className="text-secondary">Scenario </span>
          <b>{scenario.title}</b>
        </span>
      ) : null}
      {order?.customer ? (
        <span>
          <span className="text-secondary">Customer </span>
          {order.customer.name} ({order.customer.loyalty_tier})
        </span>
      ) : null}
      {order ? (
        <span>
          <span className="text-secondary">Order </span>
          {order.id} · {date(order.order_date)} · {order.store_name}
        </span>
      ) : null}
      {line ? (
        <span>
          <span className="text-secondary">Item </span>
          {line.product_name} · {inr(line.unit_price)}
        </span>
      ) : scenario ? (
        <span className="text-blocked">Order line {scenario.line_id} not found on {scenario.order_id}</span>
      ) : null}
    </div>
  );
}

function ChecklistField({ item, value, onChange }: { item: ChecklistItem; value: unknown; onChange: (v: unknown) => void }) {
  const id = `cl-${item.id}`;
  if (item.kind === "bool") {
    return (
      <fieldset className="field">
        <legend className="field-label mb-1">
          {item.label} {item.required ? <span className="text-blocked">*</span> : <span className="font-normal text-secondary">(optional)</span>}
        </legend>
        <div className="flex gap-2">
          {[true, false].map((v) => (
            <label key={String(v)} className={`flex flex-1 cursor-pointer items-center justify-center rounded-[4px] border px-3 py-1.5 text-[14px] ${value === v ? "border-charcoal bg-charcoal text-white" : "border-[#a9abb2] bg-white"}`}>
              <input type="radio" className="sr-only" name={id} checked={value === v} onChange={() => onChange(v)} />
              {v ? "Yes" : "No"}
            </label>
          ))}
        </div>
      </fieldset>
    );
  }
  if (item.kind === "select") {
    return (
      <div className="field">
        <label htmlFor={id}>
          {item.label} {item.required ? <span className="text-blocked">*</span> : <span className="font-normal text-secondary">(optional)</span>}
        </label>
        <select id={id} className="select" value={value === undefined ? "" : String(value)} onChange={(e) => onChange(e.target.value)}>
          <option value="">Not recorded</option>
          {(item.options ?? []).map((o) => (
            <option key={o} value={o}>
              {humanize(o)}
            </option>
          ))}
        </select>
      </div>
    );
  }
  return (
    <div className="field">
      <label htmlFor={id}>
        {item.label} {item.required ? <span className="text-blocked">*</span> : null}
      </label>
      <input id={id} className="input" value={value === undefined ? "" : String(value)} onChange={(e) => onChange(e.target.value)} />
    </div>
  );
}

function CustomerSearch({ onPick }: { onPick: (o: Order, l: OrderLine) => void }) {
  const [q, setQ] = useState("");
  const [debounced, setDebounced] = useState("");
  const [cust, setCust] = useState<Customer | null>(null);
  useEffect(() => {
    const t = setTimeout(() => setDebounced(q), 250);
    return () => clearTimeout(t);
  }, [q]);
  const customers = useApi(() => api.customers(debounced, 20), [debounced]);
  const orders = useApi<Order[]>(() => (cust ? api.orders({ customer_id: cust.id, limit: 50 }) : Promise.resolve([])), [cust?.id]);
  return (
    <div className="grid gap-5 lg:grid-cols-[360px_1fr]">
      <div className="panel">
        <div className="panel-body grid gap-3">
          <label className="relative block">
            <span className="sr-only">Search customers</span>
            <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-secondary" aria-hidden />
            <input className="input !pl-9" placeholder="Name, email, phone or customer ID" value={q} onChange={(e) => setQ(e.target.value)} />
          </label>
          {customers.error ? <ErrorState error={customers.error} onRetry={customers.reload} /> : null}
          <ul className="grid max-h-[480px] gap-1 overflow-y-auto" data-lenis-prevent>
            {(customers.data ?? []).map((c) => (
              <li key={c.id}>
                <button
                  onClick={() => setCust(c)}
                  className={`flex w-full items-center justify-between gap-2 rounded-[4px] px-3 py-2 text-left text-[14px] ${cust?.id === c.id ? "bg-tone-blue-tint" : "hover:bg-mist"}`}
                >
                  <span>
                    <span className="block font-semibold">{c.name}</span>
                    <span className="cap">
                      {c.id} · {c.city}
                    </span>
                  </span>
                  <Chip>{c.loyalty_tier}</Chip>
                </button>
              </li>
            ))}
          </ul>
        </div>
      </div>
      <div className="grid content-start gap-4">
        {!cust ? (
          <EmptyState title="Select a customer">Their orders and returnable lines appear here.</EmptyState>
        ) : orders.loading && !orders.data?.length ? (
          <div className="panel panel-body">
            <LoadingBlock />
          </div>
        ) : (orders.data ?? []).length === 0 ? (
          <EmptyState title="No orders for this customer" />
        ) : (
          (orders.data ?? []).map((o) => (
            <div key={o.id} className="panel">
              <div className="panel-head !py-3">
                <h3 className="!text-[15px]">
                  {o.id} <span className="font-body text-[13px] text-secondary">· {date(o.order_date)} · {o.store_name} · {o.channel === "ecommerce" ? "E-commerce" : "Store"} · {o.payment_method}</span>
                </h3>
                <span className="text-[14px] font-semibold">{inr(o.total)}</span>
              </div>
              <ul>
                {o.lines.map((l) => (
                  <li key={l.id} className="flex flex-wrap items-center gap-3 border-b border-rule px-5 py-2.5 text-[14px] last:border-0">
                    <span className="min-w-0 flex-1">
                      {l.product_name} <span className="cap">· {l.sku} · {CATEGORY_LABEL[l.category]}</span>
                    </span>
                    <span>
                      {l.qty} × {inr(l.unit_price)}
                    </span>
                    {l.return_id ? (
                      <Chip>Returned {l.return_id}</Chip>
                    ) : !l.returnable ? (
                      <Chip>Not returnable</Chip>
                    ) : (
                      <button className="btn btn-primary btn-sm" onClick={() => onPick({ ...o, customer: cust } as Order & { customer: Customer }, l)}>
                        Return this item
                      </button>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
