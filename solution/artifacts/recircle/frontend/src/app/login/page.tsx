"use client";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { useApi } from "@/lib/useApi";
import { safeNext, useAuth, USER_ROLE_LABEL, type DemoUser } from "@/lib/auth";
import { CHECKPOINT_LABEL } from "@/lib/format";
import { Stripe } from "@/components/PageHeader";
import { LoadingBlock } from "@/components/States";

function nextParam(): string | null {
  if (typeof window === "undefined") return null;
  return new URLSearchParams(window.location.search).get("next");
}

export default function LoginPage() {
  const router = useRouter();
  const { ready, user, login } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const demo = useApi(() => api.demoUsers(), []);

  // Already signed in: go straight to the landing route.
  useEffect(() => {
    if (ready && user && !busy) router.replace(safeNext(nextParam(), user));
  }, [ready, user, busy, router]);

  const signIn = async (u: string, p: string) => {
    setErr(null);
    if (!u.trim() || !p) return setErr("Enter your username and password.");
    setBusy(true);
    try {
      const signed = await login(u.trim(), p);
      router.replace(safeNext(nextParam(), signed));
    } catch (e) {
      setBusy(false);
      if (e instanceof ApiError && e.status === 401) setErr("Incorrect username or password");
      else setErr(e instanceof Error ? e.message : String(e));
    }
  };

  const groups = useMemo(() => {
    const m = new Map<string, DemoUser[]>();
    for (const d of demo.data ?? []) m.set(d.stakeholder, [...(m.get(d.stakeholder) ?? []), d]);
    return [...m.entries()];
  }, [demo.data]);

  const fill = (d: DemoUser) => {
    setUsername(d.username);
    setPassword(d.password);
    setErr(null);
  };

  return (
    <div className="bg-mist">
      <div className="mx-auto grid max-w-[1360px] gap-0 px-4 py-8 md:px-8 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
        <section className="flex flex-col justify-between rounded-t-[8px] bg-black p-8 text-white lg:rounded-l-[8px] lg:rounded-tr-none lg:p-12">
          <div>
            <Stripe className="mb-8" />
            <p className="font-head text-[40px] leading-[48px] text-white md:text-[48px] md:leading-[56px]">ReCircle AI</p>
            <p className="mt-4 max-w-[44ch] text-[16px] leading-6 text-grey">
              Product- and return-aware AI that grades each return, checks safety and policy, and routes it to the highest-value next life, with people approving every safety and disposition decision.
            </p>
          </div>
          <p className="mt-10 text-[12.5px] text-grey">Proof of concept · Synthetic data only · Case B Retail</p>
        </section>

        <section className="rounded-b-[8px] border border-rule bg-white p-8 lg:rounded-r-[8px] lg:rounded-bl-none lg:border-l-0 lg:p-12">
          <h1 className="text-[28px] leading-9 text-black">Sign in</h1>
          <p className="mt-1 text-[14px] text-secondary">Use one of the demo accounts below. Each one sees the screens and decisions of its stakeholder group.</p>
          <form
            className="mt-6 grid max-w-[420px] gap-4"
            onSubmit={(e) => {
              e.preventDefault();
              signIn(username, password);
            }}
            noValidate
          >
            <div className="field">
              <label htmlFor="login-user">Username</label>
              <input id="login-user" className="input" autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)} aria-invalid={!!err} />
            </div>
            <div className="field">
              <label htmlFor="login-pass">Password</label>
              <input id="login-pass" type="password" className="input" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} aria-invalid={!!err} />
            </div>
            {err ? (
              <p role="alert" className="rounded-[4px] border border-blocked bg-blocked-tint px-3 py-2 text-[13.5px] text-blocked">
                {err}
              </p>
            ) : null}
            <div>
              <button type="submit" className="btn btn-primary" disabled={busy}>
                {busy ? "Signing in…" : "Sign in"}
              </button>
            </div>
          </form>
        </section>
      </div>

      <div className="mx-auto max-w-[1360px] px-4 pb-12 md:px-8">
        <section className="panel" aria-labelledby="demo-accounts">
          <div className="panel-head">
            <h2 id="demo-accounts">Demo accounts</h2>
            <span className="cap">Demo accounts with hardcoded passwords — synthetic, for the POC only</span>
          </div>
          {demo.error ? (
            <p className="panel-body text-[14px] text-blocked">Demo accounts unavailable: {demo.error}</p>
          ) : !demo.data ? (
            <div className="panel-body">
              <LoadingBlock rows={6} />
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left text-[13.5px]">
                <thead className="bg-thead text-[12px] uppercase tracking-[.04em] text-secondary">
                  <tr>
                    <th scope="col" className="px-4 py-2.5 font-semibold">Name</th>
                    <th scope="col" className="px-4 py-2.5 font-semibold">Role</th>
                    <th scope="col" className="px-4 py-2.5 font-semibold">Username</th>
                    <th scope="col" className="px-4 py-2.5 font-semibold">Password</th>
                    <th scope="col" className="px-4 py-2.5 font-semibold">What they can do</th>
                    <th scope="col" className="px-4 py-2.5 font-semibold"><span className="sr-only">Actions</span></th>
                  </tr>
                </thead>
                {groups.map(([stakeholder, users]) => (
                  <tbody key={stakeholder}>
                    <tr>
                      <th colSpan={6} scope="colgroup" className="border-t border-rule bg-mist px-4 py-2 text-[12px] font-semibold uppercase tracking-[.04em] text-ink">
                        {stakeholder}
                      </th>
                    </tr>
                    {users.map((d) => {
                      const selected = username === d.username;
                      return (
                        <tr
                          key={d.username}
                          onClick={() => fill(d)}
                          className={`cursor-pointer border-t border-rule transition-colors ${selected ? "bg-tone-blue-tint" : "hover:bg-mist"}`}
                        >
                          <td className="px-4 py-3 font-semibold text-black">
                            <button type="button" className="text-left hover:underline" onClick={() => fill(d)} aria-label={`Fill the form with ${d.name}`}>
                              {d.name}
                            </button>
                          </td>
                          <td className="px-4 py-3">{USER_ROLE_LABEL[d.role] ?? d.role}</td>
                          <td className="px-4 py-3 font-mono text-[13px]">{d.username}</td>
                          <td className="px-4 py-3 font-mono text-[13px]">{d.password}</td>
                          <td className="max-w-[46ch] px-4 py-3 text-secondary">
                            {d.description}
                            {d.can_decide?.length ? <span className="mt-0.5 block cap">Decides: {d.can_decide.map((c) => CHECKPOINT_LABEL[c] ?? c).join(", ")}</span> : null}
                          </td>
                          <td className="px-4 py-3 text-right">
                            <button
                              type="button"
                              className="btn btn-secondary btn-sm"
                              disabled={busy}
                              onClick={(e) => {
                                e.stopPropagation();
                                fill(d);
                                signIn(d.username, d.password);
                              }}
                            >
                              Sign in as {d.name.split(" ")[0]}
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                ))}
              </table>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
