-- ReCircle AI POC schema (Postgres 16 + pgvector). Recreated by app/seed.py.
CREATE EXTENSION IF NOT EXISTS vector;

DROP TABLE IF EXISTS audit_events, messages, refund_cases, approvals, human_tasks, route_valuations,
  agent_runs, evidence, returns, recalls, policies, order_lines, orders, products, suppliers,
  customers, stores, app_meta CASCADE;
DROP SEQUENCE IF EXISTS id_seq, return_seq;

CREATE SEQUENCE id_seq START 100001;
CREATE SEQUENCE return_seq START 1;

CREATE TABLE app_meta (key text PRIMARY KEY, value jsonb);

CREATE TABLE stores (
  id text PRIMARY KEY, name text NOT NULL, city text NOT NULL, region text NOT NULL,
  type text NOT NULL CHECK (type IN ('store','returns_centre','ecommerce'))
);

CREATE TABLE customers (
  id text PRIMARY KEY, name text NOT NULL, email text NOT NULL, phone text NOT NULL, city text NOT NULL,
  loyalty_tier text NOT NULL, joined_at date NOT NULL
);

CREATE TABLE suppliers (
  id text PRIMARY KEY, name text NOT NULL, country text NOT NULL,
  rtv_days int NOT NULL,            -- return-to-vendor window from sale
  credit_pct double precision NOT NULL,  -- share of unit cost credited on accepted RTV
  accepts_opened boolean NOT NULL,
  accepts_defects boolean NOT NULL,
  logistics_cost int NOT NULL
);

CREATE TABLE products (
  sku text PRIMARY KEY, name text NOT NULL, category text NOT NULL, subcategory text NOT NULL, brand text NOT NULL,
  price int NOT NULL, unit_cost int NOT NULL, supplier_id text REFERENCES suppliers(id),
  is_premium boolean NOT NULL, hygiene_sensitive boolean NOT NULL, requires_functional_test boolean NOT NULL,
  has_battery boolean NOT NULL, warranty_months int NOT NULL, description text NOT NULL,
  embedding vector(384)
);

CREATE TABLE orders (
  id text PRIMARY KEY, customer_id text REFERENCES customers(id), store_id text REFERENCES stores(id),
  channel text NOT NULL, order_date timestamptz NOT NULL, total int NOT NULL, payment_method text NOT NULL
);

CREATE TABLE order_lines (
  id text PRIMARY KEY, order_id text REFERENCES orders(id), sku text REFERENCES products(sku),
  qty int NOT NULL, unit_price int NOT NULL, returnable boolean NOT NULL DEFAULT true
);
CREATE INDEX ON order_lines(order_id);

CREATE TABLE returns (
  id text PRIMARY KEY,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  decided_at timestamptz,
  status text NOT NULL, path text, channel text NOT NULL,
  customer_id text REFERENCES customers(id), order_id text REFERENCES orders(id), line_id text REFERENCES order_lines(id),
  sku text REFERENCES products(sku), store_id text REFERENCES stores(id),
  reason_code text NOT NULL, reason_text text NOT NULL DEFAULT '', notes text NOT NULL DEFAULT '',
  checklist jsonb NOT NULL DEFAULT '{}', declarations jsonb NOT NULL DEFAULT '{}',
  grade text, confidence double precision, proposed_route text, final_route text,
  case_version int NOT NULL DEFAULT 1,
  router jsonb, safety jsonb, recommendation jsonb, execution jsonb,
  evidence_complete boolean NOT NULL DEFAULT false, missing_evidence jsonb NOT NULL DEFAULT '[]',
  disputed boolean NOT NULL DEFAULT false,
  scenario_id text,
  is_seed boolean NOT NULL DEFAULT false, is_validation boolean NOT NULL DEFAULT false
);
CREATE INDEX ON returns(created_at DESC);

CREATE TABLE evidence (
  id text PRIMARY KEY, return_id text REFERENCES returns(id) ON DELETE CASCADE,
  kind text NOT NULL, label text NOT NULL, url text, data jsonb NOT NULL DEFAULT '{}',
  version int NOT NULL, created_by text NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE policies (
  id text PRIMARY KEY, category text NOT NULL, title text NOT NULL, text text NOT NULL,
  version text NOT NULL, effective_date date NOT NULL, embedding vector(384)
);

CREATE TABLE recalls (
  id text PRIMARY KEY, sku text REFERENCES products(sku), batch text NOT NULL, issued_at date NOT NULL,
  reason text NOT NULL, active boolean NOT NULL DEFAULT true
);

CREATE TABLE agent_runs (
  id text PRIMARY KEY, return_id text REFERENCES returns(id) ON DELETE CASCADE, case_version int NOT NULL,
  agent text NOT NULL, step int NOT NULL, title text NOT NULL, summary text NOT NULL, output jsonb NOT NULL,
  mode text NOT NULL, model text, tokens_in int NOT NULL DEFAULT 0, tokens_out int NOT NULL DEFAULT 0,
  latency_ms int NOT NULL DEFAULT 0, cost_usd double precision NOT NULL DEFAULT 0,
  started_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ON agent_runs(return_id);

CREATE TABLE route_valuations (
  return_id text REFERENCES returns(id) ON DELETE CASCADE, case_version int NOT NULL, route text NOT NULL,
  eligible boolean NOT NULL, blocked_reason text, gross_value int NOT NULL, repair_cost int NOT NULL,
  handling_cost int NOT NULL, logistics_cost int NOT NULL, supplier_credit int NOT NULL, net_value int NOT NULL,
  carbon_saved_kg double precision NOT NULL, workings text NOT NULL, rank int,
  PRIMARY KEY (return_id, route)
);

CREATE TABLE human_tasks (
  id text PRIMARY KEY, return_id text REFERENCES returns(id) ON DELETE CASCADE, case_version int NOT NULL,
  checkpoint text NOT NULL, role text NOT NULL, title text NOT NULL, reason text NOT NULL,
  status text NOT NULL DEFAULT 'open', created_at timestamptz NOT NULL DEFAULT now(), due_at timestamptz NOT NULL
);
CREATE INDEX ON human_tasks(status);

CREATE TABLE approvals (
  id text PRIMARY KEY, return_id text REFERENCES returns(id) ON DELETE CASCADE, task_id text,
  checkpoint text NOT NULL, role text NOT NULL, approver text NOT NULL, decision text NOT NULL,
  route text, grade text, reason text NOT NULL, ai_proposed_route text, overrode_ai boolean NOT NULL,
  case_version int NOT NULL, valid boolean NOT NULL DEFAULT true, test_result jsonb,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE refund_cases (
  id text PRIMARY KEY, return_id text UNIQUE REFERENCES returns(id) ON DELETE CASCADE,
  amount int NOT NULL, status text NOT NULL, policy_ref text NOT NULL, decided_by text NOT NULL, note text NOT NULL
);

CREATE TABLE messages (
  id text PRIMARY KEY, return_id text REFERENCES returns(id) ON DELETE CASCADE,
  audience text NOT NULL, channel text NOT NULL, subject text NOT NULL, body text NOT NULL,
  status text NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
);

-- Append-only: no UPDATE/DELETE from application code (except demo reset of non-seed cases).
CREATE TABLE audit_events (
  id bigserial PRIMARY KEY, return_id text, ts timestamptz NOT NULL DEFAULT now(),
  actor text NOT NULL, actor_type text NOT NULL, event text NOT NULL, detail jsonb NOT NULL DEFAULT '{}'
);
CREATE INDEX ON audit_events(return_id);
