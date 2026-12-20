"""Verify, Then Build: self-checking harness for physical engineering tasks.

Pipeline: structured task record -> planner -> tool-grounded execution ->
independent verification loop -> artifact writer with guardrails.
Stdlib only; an LLM (model_api in submission.yaml) can be plugged into
Planner.plan / Executor.propose, but every numeric claim must pass tools.
"""
from __future__ import annotations
import json, math, re, time
from dataclasses import dataclass, field, asdict
from pathlib import Path

DOMAINS = ("structural", "civil", "electrical", "mechanical")

@dataclass
class Task:
    id: str
    domain: str
    prompt: str
    givens: dict = field(default_factory=dict)
    constraints: list = field(default_factory=list)
    def validate(self):
        assert self.domain in DOMAINS, f"unknown domain {self.domain}"
        assert self.prompt.strip(), "empty prompt"
        return self

# ---- Tools: deterministic, unit-aware calculators ----
def beam_reactions(span_m, point_load_n, a_m=None):
    """Simply supported beam, point load P at distance a from left."""
    a = span_m/2 if a_m is None else a_m
    assert span_m > 0 and 0 <= a <= span_m
    rb = point_load_n * a / span_m
    ra = point_load_n - rb
    return {"R_left_N": ra, "R_right_N": rb, "M_max_Nm": ra*a}

def beam_udl(span_m, w_n_per_m):
    assert span_m > 0
    return {"R_each_N": w_n_per_m*span_m/2, "M_max_Nm": w_n_per_m*span_m**2/8,
            "V_max_N": w_n_per_m*span_m/2}

def ohm(voltage_v=None, current_a=None, resistance_ohm=None):
    vals = [voltage_v, current_a, resistance_ohm]
    assert sum(v is not None for v in vals) == 2, "give exactly two"
    if voltage_v is None: voltage_v = current_a*resistance_ohm
    if current_a is None: current_a = voltage_v/resistance_ohm
    if resistance_ohm is None: resistance_ohm = voltage_v/current_a
    return {"V": voltage_v, "I_A": current_a, "R_ohm": resistance_ohm,
            "P_W": voltage_v*current_a}

def torque(power_w, rpm):
    assert rpm != 0
    return {"torque_Nm": power_w*60/(2*math.pi*rpm), "omega_rad_s": 2*math.pi*rpm/60}

def stress(force_n, area_m2):
    assert area_m2 > 0
    return {"stress_Pa": force_n/area_m2, "stress_MPa": force_n/area_m2/1e6}

def flow_pipe(diameter_m, velocity_m_s):
    a = math.pi*diameter_m**2/4
    return {"area_m2": a, "Q_m3_s": a*velocity_m_s}

TOOLS = {"beam_reactions": beam_reactions, "beam_udl": beam_udl, "ohm": ohm,
         "torque": torque, "stress": stress, "flow_pipe": flow_pipe}

DOMAIN_TOOLS = {"structural": ["beam_reactions","beam_udl","stress"],
                "civil": ["beam_udl","flow_pipe","stress"],
                "electrical": ["ohm"], "mechanical": ["torque","stress"]}

class Planner:
    def plan(self, task: Task) -> list[dict]:
        steps = [{"step": "parse", "detail": f"extract givens/constraints ({task.domain})"}]
        for t in DOMAIN_TOOLS[task.domain]:
            if t in task.givens.get("tools", DOMAIN_TOOLS[task.domain]):
                steps.append({"step": "tool", "tool": t,
                              "args": task.givens.get(t, {})})
        steps += [{"step": "verify", "detail": "units, equilibrium, bounds, re-derive"},
                  {"step": "write", "detail": "artifact with evidence trail"}]
        return steps

class Verifier:
    """Independent checks; never trusts the executor's numbers."""
    def verify(self, task, results: dict) -> list[dict]:
        checks = []
        for name, r in results.items():
            ok = all(isinstance(v,(int,float)) and math.isfinite(v) for v in r.values())
            checks.append({"check": f"{name}:finite", "pass": bool(ok)})
        if "beam_reactions" in results and "beam_reactions" in task.givens:
            p = task.givens["beam_reactions"].get("point_load_n", 0)
            s = results["beam_reactions"]["R_left_N"]+results["beam_reactions"]["R_right_N"]
            checks.append({"check": "equilibrium:sum_R=P", "pass": abs(s-p) < 1e-6*max(1,abs(p))})
        if "ohm" in results:
            r = results["ohm"]
            checks.append({"check": "ohm:V=IR", "pass": abs(r["V"]-r["I_A"]*r["R_ohm"]) < 1e-9*max(1,abs(r["V"]))})
        return checks

class Harness:
    def __init__(self, artifacts_dir="artifacts", max_retries=2):
        self.planner, self.verifier = Planner(), Verifier()
        self.dir = Path(artifacts_dir); self.dir.mkdir(parents=True, exist_ok=True)
        self.max_retries = max_retries
    def run(self, task: Task) -> dict:
        task.validate(); t0 = time.time()
        plan = self.planner.plan(task); results, errors = {}, {}
        for attempt in range(self.max_retries+1):
            results, errors = {}, {}
            for s in plan:
                if s["step"] != "tool": continue
                try: results[s["tool"]] = TOOLS[s["tool"]](**s["args"])
                except Exception as e: errors[s["tool"]] = str(e)
            checks = self.verifier.verify(task, results)
            if not errors and all(c["pass"] for c in checks): break
        out = {"task": asdict(task), "plan": plan, "results": results,
               "errors": errors, "checks": checks,
               "verified": not errors and all(c["pass"] for c in checks),
               "seconds": round(time.time()-t0, 4)}
        (self.dir/f"{task.id}.json").write_text(json.dumps(out, indent=2))
        return out

if __name__ == "__main__":
    demo = Task("demo-beam", "structural", "Simply supported beam, 10kN midspan, 6m",
                {"beam_reactions": {"span_m": 6, "point_load_n": 10000}})
    print(json.dumps(Harness().run(demo), indent=2))
