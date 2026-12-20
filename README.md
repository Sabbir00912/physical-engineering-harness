# Verify, Then Build — Physical Engineering Agent Harness

Autonomous harness for structural, civil, electrical and mechanical tasks.
Pipeline: structured task record → planner → tool-grounded execution →
independent verification loop (units, equilibrium, bounds, re-derivation) →
artifact writer with evidence trail. Numeric claims must pass deterministic
tools; the LLM (see `model_api` in submission.yaml) plans/proposes, tools verify.

## Run
```bash
python3 harness.py          # demo beam task
python3 serve.py            # POST /run, GET /health on :8000
python3 -m pytest tests/ -q # tests (or run functions directly)
```
Tools: beam reactions/UDL, stress, pipe flow, Ohm's law, torque/power.
Results are written to `artifacts/<task-id>.json` with plan, results, checks.
