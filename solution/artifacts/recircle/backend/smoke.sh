#!/usr/bin/env bash
# End-to-end smoke test against a running backend (default http://localhost:8010).
set -euo pipefail
B=${API:-http://localhost:8010}/api
ok() { echo "PASS  $1"; }
j() { python3 -c "import json,sys; d=json.load(sys.stdin); $1"; }

curl -sf $B/health | j "assert d['ok'] and d['db']; print('mode', d['mode'])" && ok health
curl -sf $B/meta | j "assert d['counts']['products']==80" && ok meta
curl -sf "$B/customers?q=a&limit=5" | j "assert len(d)==5 and 'return_rate' in d[0]" && ok customers
CUS=$(curl -sf "$B/customers?limit=1" | j "print(d[0]['id'])")
curl -sf $B/customers/$CUS | j "assert 'timeline' in d and d['orders']" && ok customer-360
curl -sf "$B/orders?limit=3" | j "assert d[0]['lines']" && ok orders
curl -sf "$B/products?category=apparel" | j "assert len(d)==20" && ok products
SKU=$(curl -sf "$B/products?limit=1" | j "print(d[0]['sku'])")
curl -sf $B/products/$SKU | j "assert 'return_stats' in d" && ok product-detail
curl -sf $B/media/products/$SKU.svg | grep -q "<svg" && ok product-svg
curl -sf $B/reasons >/dev/null && curl -sf $B/checklists/apparel >/dev/null && curl -sf $B/stores | j "assert len(d)==12" && ok reference
curl -sf $B/scenarios > /tmp/rc_scn.json
python3 -c "import json; d=json.load(open('/tmp/rc_scn.json')); assert len(d)==7 and all(s['line_id'] for s in d)" && ok scenarios
URL=$(python3 -c "import json; print(json.load(open('/tmp/rc_scn.json'))[1]['photos'][1]['url'])")
curl -sf ${B%/api}$URL | grep -q "<svg" && ok evidence-svg

for i in 0 1 2 3 4 5 6; do
  SID=$(python3 -c "import json; print(json.load(open('/tmp/rc_scn.json'))[$i]['id'])")
  BODY=$(python3 -c "
import json; s=json.load(open('/tmp/rc_scn.json'))[$i]
print(json.dumps({k: s[k] for k in ('order_id','line_id','reason_code','reason_text','checklist','notes','photos','declarations')}))")
  CID=$(curl -sf -XPOST $B/returns -H 'content-type: application/json' -d "$BODY" | j "assert d['status']=='registered'; print(d['id'])")
  echo $CID > /tmp/rc_case_$SID
  curl -sfN $B/returns/$CID/run > /tmp/rc_sse_$i.txt
  python3 - "$SID" "$i" <<'PYEOF'
import json, sys
sid, i = sys.argv[1], sys.argv[2]
ev = [json.loads(l[6:]) for l in open(f"/tmp/rc_sse_{i}.txt") if l.startswith("data: ")]
assert ev[0]["type"] == "start" and ev[-1]["type"] == "complete", ev[-1]
c = ev[-1]["case"]
agents = [e["agent"] for e in ev if e["type"] == "agent_done"]
print(f"PASS  sse {sid}: {c['id']} path={c['path']} route={c['final_route'] or c['proposed_route']} status={c['status']} tasks={[t['checkpoint'] for t in c['tasks'] if t['status']=='open']} agents={len(agents)}")
PYEOF
done

curl -sf "$B/tasks?status=open" | j "assert len(d)>0; print('open tasks', len(d))" && ok tasks

# 409: approve resale on the opened serum (resale blocked by SG-PC-01)
PC=$(cat /tmp/rc_case_SCN-PC-OPN)
T=$(curl -sf $B/returns/$PC | j "print([t['id'] for t in d['tasks'] if t['checkpoint']=='HC-DISPOSITION' and t['status']=='open'][0])")
CODE=$(curl -s -o /tmp/rc_409.json -w "%{http_code}" -XPOST $B/tasks/$T/decision -H 'content-type: application/json' \
  -d '{"decision":"amend","route":"resale","reason":"try resale","approver":"Smoke Tester","role":"returns_operations"}')
[ "$CODE" = "409" ] && ok "409 on blocked route ($(cat /tmp/rc_409.json))"

# Close all tasks on the jacket case -> completes with repair
JK=$(cat /tmp/rc_case_SCN-APP-RPR)
for T in $(curl -sf $B/returns/$JK | j "print(' '.join(t['id'] for t in d['tasks'] if t['status']=='open'))"); do
  curl -sf -XPOST $B/tasks/$T/decision -H 'content-type: application/json' \
    -d '{"decision":"approve","route":"repair","reason":"Repair quote accepted","approver":"Ritu Kapoor","role":"merchandising"}' >/dev/null
done
curl -sf $B/returns/$JK | j "assert d['status']=='completed' and d['final_route']=='repair' and d['execution'], d['status']; print('jacket', d['status'], d['final_route'], [a['reference'] for a in d['execution']['actions']], d['refund']['status'])" && ok decision-completes-case

# Serum: safety test + disposition recycle -> completed
for T in $(curl -sf $B/returns/$PC | j "print(' '.join(t['id']+':'+t['checkpoint'] for t in d['tasks'] if t['status']=='open'))"); do
  TID=${T%%:*}; CP=${T##*:}
  if [ "$CP" = "HC-SAFETY" ]; then BODY='{"decision":"approve","reason":"Hygiene check: opened, dispose","approver":"Dr. Meenakshi Iyer","role":"product_safety","test_result":{"passed":false,"notes":"Seal broken"}}'
  else BODY='{"decision":"approve","route":"recycle","reason":"Safe disposal","approver":"Sunil Menon","role":"returns_operations"}'; fi
  curl -sf -XPOST $B/tasks/$TID/decision -H 'content-type: application/json' -d "$BODY" >/dev/null
done
curl -sf $B/returns/$PC | j "assert d['status']=='completed' and d['final_route']=='recycle'" && ok serum-completed-recycle

# Dispute on the earbuds case
EB=$(cat /tmp/rc_case_SCN-ELE-FT)
curl -sf -XPOST $B/returns/$EB/dispute -H 'content-type: application/json' -d '{"reason":"Customer disputes grade"}' \
  | j "assert d['path']=='specialist' and d['refund']['status']=='referred_to_customer_service' and any(t['checkpoint']=='HC-DISPUTE' for t in d['tasks'])" && ok dispute

# New evidence invalidates open tasks and bumps version
LM=$(cat /tmp/rc_case_SCN-HOM-MSP)
curl -sf -XPOST $B/returns/$LM/evidence -H 'content-type: application/json' -d '{"kind":"note","label":"Supplier confirmation","data":{"text":"Supplier confirms bracket was not packed"}}' \
  | j "assert d['case_version']==2 and d['status']=='registered' and d['open_tasks']==0" && ok evidence-versioning
curl -sf -XPOST $B/returns/$LM/assess | j "assert d['status']=='awaiting_approval' and d['case_version']==2" && ok assess-rerun

curl -sf -XPOST $B/policy/ask -H 'content-type: application/json' -d '{"question":"Can we resell swimwear if the hygiene liner was removed?","category":"apparel"}' \
  | j "assert len(d['citations'])==4; print(d['citations'][0]['id'], '|', d['answer'][:140])" && ok policy-ask
curl -sf $B/policies | j "assert len(d)>=30" && ok policies
curl -sf $B/dashboard | j "k=d['kpis']; assert len(d['trend'])>=10 and d['by_store'] and k['unsafe_resale']==0; print({x: k[x] for x in ('assessor_agreement','recovery_value_inr','recovery_uplift_pct','evidence_complete_rate','ai_override_rate')})" && ok dashboard
curl -sf -XPOST $B/validation/run | j "s=d['summary']; assert s['passed']==s['total']==7 and s['unsafe_resale']==0; print(s)" && ok validation
echo "ALL SMOKE TESTS PASSED"
