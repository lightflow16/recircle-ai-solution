from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable

from friday.config import Config


class FamilyError(RuntimeError):
    pass


@dataclass
class Seat:
    role: str
    model: str
    family: str
    alternate: str | None
    reason: str


def _seat_cost(cfg: Config, role: str, model: dict[str, Any]) -> float:
    a = cfg.budget["agents"].get(role, {})
    calls = max(1, int(a.get("calls", 1) or 1))
    tin = int(a.get("in_tokens") or 10000)
    tout = int(a.get("out_tokens") or 2500)
    return calls * (tin * model["input"] + tout * model["output"]) / 1_000_000


class Resolver:
    def __init__(self, cfg: Config, available: Iterable[str] | None = None):
        self.cfg = cfg
        self.available = set(available) if available is not None else {m["id"] for m in cfg.models["models"]}
        self.roles: dict[str, dict[str, Any]] = cfg.models["roles"]
        self.constraints: list[dict[str, Any]] = cfg.models.get("constraints", [])
        self.no_coding = {s for c in self.constraints if c.get("no_coding") for s in c["seats"]}

    def eligible(self, role: str) -> list[dict[str, Any]]:
        spec = self.roles[role]
        want_coding = bool(spec.get("coding"))
        out = []
        for m in self.cfg.models["models"]:
            if m["id"] not in self.available:
                continue
            if bool(m.get("coding")) != want_coding:
                continue
            if role in self.no_coding and m.get("coding"):
                continue
            if spec.get("pin") and m["id"] != spec["pin"]:
                continue
            out.append(m)
        return sorted(out, key=lambda m: _seat_cost(self.cfg, role, m))

    def _groups_of(self, role: str) -> list[list[str]]:
        return [c["seats"] for c in self.constraints if role in c["seats"]]

    def _legal(self, assign: dict[str, dict[str, Any]], role: str, model: dict[str, Any]) -> bool:
        for seats in self._groups_of(role):
            for other in seats:
                if other != role and other in assign and assign[other]["family"] == model["family"]:
                    return False
        return True

    def _components(self) -> list[list[str]]:
        parent = {r: r for r in self.roles}

        def find(x: str) -> str:
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        for c in self.constraints:
            seats = [s for s in c["seats"] if s in self.roles]
            for s in seats[1:]:
                parent[find(s)] = find(seats[0])
        comps: dict[str, list[str]] = {}
        for r in self.roles:
            comps.setdefault(find(r), []).append(r)
        return list(comps.values())

    def resolve(self) -> dict[str, Seat]:
        assign: dict[str, dict[str, Any]] = {}
        for comp in self._components():
            options = {r: self.eligible(r) for r in comp}
            empty = [r for r, o in options.items() if not o]
            if empty:
                raise FamilyError(f"no eligible model for {empty}")
            order = sorted(comp, key=lambda r: len(options[r]))
            best: dict[str, Any] = {"cost": float("inf"), "assign": None}
            cur: dict[str, dict[str, Any]] = {}
            mins = {r: _seat_cost(self.cfg, r, options[r][0]) for r in comp}

            def search(i: int, cost: float) -> None:
                if cost + sum(mins[r] for r in order[i:]) >= best["cost"]:
                    return
                if i == len(order):
                    best["cost"], best["assign"] = cost, dict(cur)
                    return
                r = order[i]
                for m in options[r]:
                    if self._legal(cur, r, m):
                        cur[r] = m
                        search(i + 1, cost + _seat_cost(self.cfg, r, m))
                        del cur[r]

            search(0, 0.0)
            if best["assign"] is None:
                groups = [c["name"] for c in self.constraints if set(c["seats"]) & set(comp)]
                raise FamilyError(f"separation constraints cannot be satisfied for {groups}")
            assign.update(best["assign"])

        seats = {}
        for r, m in assign.items():
            alt = None
            for cand in self.eligible(r):
                if cand["id"] != m["id"] and self._legal({k: v for k, v in assign.items() if k != r}, r, cand):
                    alt = cand["id"]
                    break
            seats[r] = Seat(r, m["id"], m["family"], alt, "pinned" if self.roles[r].get("pin") else "cheapest eligible")
        return seats

    def check_assignment(self, assign: dict[str, str]) -> None:
        """Validate a concrete role->model map (used after an alternate replaces a primary)."""
        idx = self.cfg.model_index
        for c in self.constraints:
            fams = [idx[assign[s]]["family"] for s in c["seats"] if s in assign]
            if len(fams) != len(set(fams)):
                raise FamilyError(f"constraint {c['name']} violated: {fams}")
