"use client";
import { useState } from "react";
import { api } from "@/lib/api";
import { useApi } from "@/lib/useApi";
import type { PolicyAnswer } from "@/lib/types";
import { CATEGORIES } from "@/lib/types";
import { CATEGORY_LABEL, date, humanize } from "@/lib/format";
import PageHeader, { Container } from "@/components/PageHeader";
import { ModeBadge } from "@/components/PathBadge";
import { Chip } from "@/components/StatusChip";
import { ErrorState, LoadingBlock } from "@/components/States";

const SUGGESTED = [
  "Can opened swimwear be resold if the liner is removed?",
  "What checks are needed before reselling an opened Bluetooth speaker?",
  "When does a disposition need human approval?",
  "Can an AI agent change the refund amount?",
  "What happens to a personal care item with a broken seal?",
  "How do we handle glassware with a chip?",
];

export default function PolicyPage() {
  const [question, setQuestion] = useState("");
  const [category, setCategory] = useState("");
  const [answer, setAnswer] = useState<(PolicyAnswer & { q: string }) | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const policies = useApi(() => api.policies(category || undefined), [category]);

  const ask = async (q: string) => {
    if (!q.trim()) return;
    setQuestion(q);
    setBusy(true);
    setErr(null);
    try {
      const a = await api.ask(q.trim(), category || undefined);
      setAnswer({ ...a, q: q.trim() });
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <PageHeader
        eyebrow="Policy assistant"
        title="Ask the returns policy"
        lede="Retrieval over approved policy versions stored in Postgres with pgvector. Answers cite the clauses used; the assistant does not create policy."
      />
      <Container className="grid gap-6 py-8 lg:grid-cols-[minmax(0,1fr)_400px]">
        <div className="grid min-w-0 content-start gap-6">
          <form
            className="panel panel-body grid gap-3"
            onSubmit={(e) => {
              e.preventDefault();
              ask(question);
            }}
          >
            <div className="field">
              <label htmlFor="q">Question</label>
              <textarea id="q" className="textarea" value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="e.g. What evidence is mandatory before a disposition?" />
            </div>
            <div className="flex flex-wrap items-end gap-3">
              <div className="field min-w-[220px]">
                <label htmlFor="cat">Category filter</label>
                <select id="cat" className="select" value={category} onChange={(e) => setCategory(e.target.value)}>
                  <option value="">All categories</option>
                  {CATEGORIES.map((c) => (
                    <option key={c} value={c}>
                      {CATEGORY_LABEL[c]}
                    </option>
                  ))}
                </select>
              </div>
              <button className="btn btn-primary" disabled={busy || !question.trim()}>
                {busy ? "Searching policy…" : "Ask"}
              </button>
            </div>
            <div className="flex flex-wrap gap-2 pt-1">
              {SUGGESTED.map((s) => (
                <button type="button" key={s} onClick={() => ask(s)} className="rounded-full border border-rule bg-mist px-3 py-1 text-left text-[13px] hover:border-tone-blue">
                  {s}
                </button>
              ))}
            </div>
          </form>
          {err ? <ErrorState error={err} /> : null}
          {busy ? (
            <div className="panel panel-body">
              <LoadingBlock rows={5} />
            </div>
          ) : answer ? (
            <section className="panel enter">
              <div className="panel-head">
                <h2>Answer</h2>
                <ModeBadge mode={answer.mode} />
              </div>
              <div className="panel-body grid gap-5">
                <p className="cap">Question: {answer.q}</p>
                <p className="whitespace-pre-line text-[15px] leading-6">{answer.answer}</p>
                <div>
                  <p className="field-label mb-2">Citations</p>
                  <ul className="grid gap-3 md:grid-cols-2">
                    {answer.citations.map((c) => (
                      <li key={c.id} className="rounded-[8px] border border-rule border-l-[3px] border-l-tone-blue p-3">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-semibold">{c.id}</span>
                          <Chip>{c.version}</Chip>
                          <span className="cap ml-auto">Similarity {c.score.toFixed(2)}</span>
                        </div>
                        <p className="mt-1 font-head text-[15px] text-black">{c.title}</p>
                        <p className="mt-1 text-[13px] leading-5 text-secondary">{c.excerpt}</p>
                        <div className="mt-2 h-1 rounded bg-track">
                          <i className="block h-full rounded bg-tone-blue" style={{ width: `${Math.max(0, Math.min(1, c.score)) * 100}%` }} />
                        </div>
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            </section>
          ) : null}
        </div>
        <aside className="panel self-start">
          <div className="panel-head">
            <h2>Approved clauses</h2>
            <span className="cap">{policies.data?.length ?? 0}</span>
          </div>
          <div className="max-h-[70vh] overflow-y-auto" data-lenis-prevent>
            {policies.error ? (
              <div className="p-4">
                <ErrorState error={policies.error} onRetry={policies.reload} />
              </div>
            ) : !policies.data ? (
              <div className="p-4">
                <LoadingBlock rows={8} />
              </div>
            ) : (
              <ul>
                {policies.data.map((p) => (
                  <li key={p.id} className="border-b border-rule px-5 py-3 text-[13px] last:border-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold">{p.id}</span>
                      <span className="cap">
                        {p.version} · {humanize(String(p.category))} · effective {date(p.effective_date)}
                      </span>
                    </div>
                    <p className="font-head text-[14.5px] text-black">{p.title}</p>
                    <p className="mt-0.5 text-secondary">{p.text}</p>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </aside>
      </Container>
    </>
  );
}
