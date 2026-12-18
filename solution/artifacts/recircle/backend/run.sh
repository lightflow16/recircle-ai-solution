#!/usr/bin/env bash
# Start the ReCircle AI backend on :8010 (seed first with: python3 -m app.seed)
cd "$(dirname "$0")"
[ -f .env ] || cp .env.example .env
exec python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8010 --reload "$@"
