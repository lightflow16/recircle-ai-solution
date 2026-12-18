# Public demo

One use case, scored against a short quality bar, then carried through the lifecycle.

- `inputs_so_far/use_case.md` is the case.
- `quality_bar.md` is the criteria for W1, W2, W3, and W5. W4 is not scored.

The screen labels are W1 to W5: Problem and success, Options and decision, Future state, Prototype, Adoption.

```powershell
python -m pip install -r requirements.txt
$env:FRIDAY_HOME = (Get-Location).Path
$env:PYTHONPATH = "$env:FRIDAY_HOME\src"
$env:FRIDAY_OPERATOR = "local"
$env:FRIDAY_SOLUTION = "$env:FRIDAY_HOME\solution"
python -m friday console --port 8792
```

Open http://127.0.0.1:8792/

## Built instance

The Solution view loads the ReCircle application from http://127.0.0.1:3010/login. Start the database, the API, and the frontend before opening that view. Docker Desktop has to be running.

From this folder, in three terminals:

```powershell
cd solution\artifacts\recircle
docker compose up -d
```

```powershell
cd solution\artifacts\recircle\backend
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -m app.seed
python -m uvicorn app.main:app --host 127.0.0.1 --port 8010
```

```powershell
cd solution\artifacts\recircle\frontend
npm install
$env:PORT = "3010"
npm run dev
```

Leave `LLM_API_KEY` empty in `backend\.env`. The agents then use their built-in fallback. The sign-in page lists the demo accounts. `ops.lead` / `Ops@2026` opens the review queue.
