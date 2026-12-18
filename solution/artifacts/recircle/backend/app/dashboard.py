"""Dashboard KPIs (D1 success measures) computed from case history, excluding validation runs."""
from .db import q, q1
from .services.valuation import baseline_route


def build() -> dict:
    base = "FROM returns r JOIN products p ON p.sku=r.sku WHERE NOT r.is_validation"
    total = q1(f"SELECT count(*)::int AS n {base}")["n"] or 1
    week = q1(f"SELECT count(*)::int AS n {base} AND r.created_at > now() - interval '7 days'")["n"]
    evid = q1(f"SELECT avg(CASE WHEN r.evidence_complete AND r.case_version=1 THEN 1 ELSE 0 END)::float AS v {base} AND r.path IS NOT NULL")["v"] or 0
    appr = q1("""SELECT count(*)::int AS n, sum(CASE WHEN overrode_ai THEN 1 ELSE 0 END)::int AS o FROM approvals a
                 JOIN returns r ON r.id=a.return_id WHERE NOT r.is_validation AND a.approver NOT LIKE 'Delegated%%' AND a.valid""")
    agreement = 1 - (appr["o"] or 0) / appr["n"] if appr["n"] else 1.0

    completed = q(f"""SELECT r.id, r.final_route, r.grade, r.store_id, p.category, r.created_at, r.decided_at, r.safety,
                       (SELECT net_value FROM route_valuations v WHERE v.return_id=r.id AND v.route=r.final_route) AS net
                       {base} AND r.status='completed'""")
    vals = {}
    for v in q("SELECT v.* FROM route_valuations v JOIN returns r ON r.id=v.return_id WHERE r.status='completed' AND NOT r.is_validation"):
        vals.setdefault(v["return_id"], []).append(v)
    recovery = sum(c["net"] or 0 for c in completed)
    baseline = 0
    unnecessary = 0
    unsafe = 0
    for c in completed:
        vs = vals.get(c["id"], [])
        b = baseline_route(vs, c["grade"] or "D") if vs else None
        baseline += (b or {}).get("net_value", 0)
        if c["final_route"] == "recycle" and any(v["eligible"] and v["route"] != "recycle" and v["net_value"] > 0 for v in vs):
            unnecessary += 1
        if c["final_route"] == "resale" and "resale" in ((c["safety"] or {}).get("blocked_routes") or []):
            unsafe += 1
    ncomp = len(completed) or 1
    cycle = [(c["decided_at"] - c["created_at"]).total_seconds() / 3600 for c in completed if c["decided_at"]]
    trace = q1(f"""SELECT count(*)::int AS n {base} AND r.status='completed' AND r.router IS NOT NULL
                   AND EXISTS (SELECT 1 FROM evidence e WHERE e.return_id=r.id)
                   AND EXISTS (SELECT 1 FROM approvals a WHERE a.return_id=r.id AND a.valid)""")["n"]

    by_path = {k: 0 for k in ("standard", "agentic", "specialist")}
    for row in q(f"SELECT r.path, count(*)::int AS n {base} AND r.path IS NOT NULL GROUP BY 1"):
        by_path[row["path"]] = row["n"]
    by_route = {k: 0 for k in ("resale", "repair", "supplier_return", "recycle")}
    for row in q(f"SELECT coalesce(r.final_route, r.proposed_route) AS route, count(*)::int AS n {base} AND coalesce(r.final_route, r.proposed_route) IS NOT NULL GROUP BY 1"):
        by_route[row["route"]] = row["n"]

    agree_sql = """(SELECT CASE WHEN count(*)=0 THEN NULL ELSE 1 - avg(CASE WHEN a.overrode_ai THEN 1 ELSE 0 END) END
                    FROM approvals a WHERE a.return_id=r.id AND a.valid AND a.approver NOT LIKE 'Delegated%%')"""
    by_category = [{"category": row["category"], "returns": row["n"], "recovery_value": int(row["rv"] or 0), "agreement": round(row["ag"] or 1.0, 3)}
                   for row in q(f"""SELECT p.category, count(*)::int AS n,
                                    sum(CASE WHEN r.status='completed' THEN (SELECT net_value FROM route_valuations v WHERE v.return_id=r.id AND v.route=r.final_route) END) AS rv,
                                    avg({agree_sql}) AS ag {base} GROUP BY 1 ORDER BY 1""")]
    trend = [{"week": row["wk"].date().isoformat(), "returns": row["n"], "recovery_value": int(row["rv"] or 0), "agreement": round(row["ag"] or 1.0, 3)}
             for row in q(f"""SELECT date_trunc('week', r.created_at) AS wk, count(*)::int AS n,
                              sum(CASE WHEN r.status='completed' THEN (SELECT net_value FROM route_valuations v WHERE v.return_id=r.id AND v.route=r.final_route) END) AS rv,
                              avg({agree_sql}) AS ag {base} AND r.created_at > date_trunc('week', now()) - interval '11 weeks' GROUP BY 1 ORDER BY 1""")]
    by_store = [{"store_id": row["store_id"], "store_name": row["name"], "returns": row["n"], "agreement": round(row["ag"] or 1.0, 3),
                 "evidence_complete_rate": round(row["ev"] or 0, 3)}
                for row in q(f"""SELECT r.store_id, s.name, count(*)::int AS n, avg({agree_sql}) AS ag,
                                 avg(CASE WHEN r.evidence_complete THEN 1 ELSE 0 END)::float AS ev
                                 {base.replace('WHERE', 'JOIN stores s ON s.id=r.store_id WHERE')} GROUP BY 1,2 ORDER BY 3 DESC""")]
    mu = q1("""SELECT count(*)::int AS calls, coalesce(sum(tokens_in+tokens_out),0)::int AS tokens, coalesce(sum(cost_usd),0)::float AS cost,
                      sum(CASE WHEN mode='live' THEN 1 ELSE 0 END)::int AS live, sum(CASE WHEN mode='fallback' THEN 1 ELSE 0 END)::int AS fb
               FROM agent_runs WHERE mode <> 'deterministic'""")
    roles = {k: 0 for k in ("returns_assessor", "product_safety", "merchandising", "returns_operations", "customer_service")}
    for row in q("SELECT t.role, count(*)::int AS n FROM human_tasks t JOIN returns r ON r.id=t.return_id WHERE t.status='open' AND NOT r.is_validation GROUP BY 1"):
        roles[row["role"]] = row["n"]
    oldest = q1("SELECT extract(epoch FROM now() - min(t.created_at))/3600 AS h FROM human_tasks t JOIN returns r ON r.id=t.return_id WHERE t.status='open' AND NOT r.is_validation")["h"]
    repeat = q1(f"SELECT avg(CASE WHEN r.case_version > 1 THEN 1 ELSE 0 END)::float AS v {base}")["v"] or 0
    disputes = q1(f"SELECT count(*)::int AS n {base} AND r.disputed")["n"]

    return {
        "kpis": {
            "returns_week": week, "evidence_complete_rate": round(evid, 3), "assessor_agreement": round(agreement, 3),
            "recovery_value_inr": int(recovery), "recovery_uplift_pct": round((recovery - baseline) / baseline * 100, 1) if baseline else 0.0,
            "unnecessary_disposal_rate": round(unnecessary / ncomp, 3), "repeat_inspection_rate": round(repeat, 3),
            "disputes_per_1000": round(disputes / total * 1000, 1), "traceability_rate": round(trace / ncomp, 3),
            "unsafe_resale": unsafe, "avg_cycle_hours": round(sum(cycle) / len(cycle), 1) if cycle else 0.0,
            "ai_override_rate": round(1 - agreement, 3),
        },
        "by_path": by_path, "by_route": by_route, "by_category": by_category, "trend": trend, "by_store": by_store,
        "model_usage": {"calls": mu["calls"], "tokens": mu["tokens"], "cost_usd": round(mu["cost"], 4), "live_calls": mu["live"] or 0, "fallback_calls": mu["fb"] or 0},
        "queue": {"open_tasks": sum(roles.values()), "by_role": roles, "oldest_hours": round(float(oldest), 1) if oldest else 0.0},
    }
