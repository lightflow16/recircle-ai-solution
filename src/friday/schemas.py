"""Pydantic contracts for every structured model output and for the human-written state files."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from friday.registry import TIERS

TAG = Literal["FACT", "ASSUMPTION", "HYPOTHESIS", "UNKNOWN"]


def _as_str_list(v: Any) -> Any:
    """A single id or the literal null is the same link as a one-item list."""
    if v is None or (isinstance(v, str) and v.strip().lower() in ("", "null", "none")):
        return []
    if isinstance(v, str):
        return [p.strip() for p in v.split(",") if p.strip()]
    return v


_TAG_ALIASES = {
    "FACT": "FACT", "FACTS": "FACT", "FACTUAL": "FACT", "GIVEN": "FACT", "STATED": "FACT",
    "CONFIRMED": "FACT", "SOURCE": "FACT", "KNOWN": "FACT",
    "ASSUMPTION": "ASSUMPTION", "ASSUMPTIONS": "ASSUMPTION", "DERIVED": "ASSUMPTION",
    "INFERRED": "ASSUMPTION", "IMPLIED": "ASSUMPTION", "INFERENCE": "ASSUMPTION",
    "HYPOTHESIS": "HYPOTHESIS", "HYPOTHESES": "HYPOTHESIS", "PROPOSED": "HYPOTHESIS", "GUESS": "HYPOTHESIS",
    "UNKNOWN": "UNKNOWN", "UNCLEAR": "UNKNOWN", "UNSURE": "UNKNOWN", "TBD": "UNKNOWN",
    "N/A": "UNKNOWN", "NA": "UNKNOWN", "NONE": "UNKNOWN", "OPEN": "UNKNOWN",
}


def _canon_tag(v: Any) -> Any:
    """Map a nearby label onto FACT, ASSUMPTION, HYPOTHESIS, or UNKNOWN.

    DERIVED and INFERRED are working assumptions, not stated facts.
    """
    if not isinstance(v, str):
        return v
    key = " ".join(v.strip().upper().replace("-", " ").replace("_", " ").split())
    if not key:
        return v
    if key in _TAG_ALIASES:
        return _TAG_ALIASES[key]
    compact = key.replace(" ", "")
    if compact in _TAG_ALIASES:
        return _TAG_ALIASES[compact]
    return "ASSUMPTION"


class _M(BaseModel):
    model_config = ConfigDict(extra="allow")


# ---- gate zero and case lock --------------------------------------------------
class GoNoGo(_M):
    confirmed_by: str = Field(min_length=2)
    confirmed_at: str = Field(min_length=8)
    question: str = Field(min_length=10)
    answer: Literal["go", "yes", "GO", "YES"] = "go"


class OpenQuestion(_M):
    id: str = Field(pattern=r"^OQ-[A-Z0-9-]+$")
    topic: str
    gap: str
    owner_role: str = Field(min_length=2)
    working_assumption: str = Field(min_length=2)
    impact_if_wrong: str = ""
    validation_point: str = ""
    status: Literal["open", "resolved"] = "open"
    resolution: str | None = None


class CaseLock(_M):
    case_id: str
    case_title: str
    confirmed_by: str
    confirmed_at: str
    override: bool = False
    override_reason: str | None = None
    n_of_m: str
    capacity_limit: str
    hard_constraints: list[str]
    ai_boundary: str
    figures: list[str] = []
    open_questions: list[OpenQuestion] = []

    @model_validator(mode="after")
    def _override_reason(self) -> "CaseLock":
        if self.override and not (self.override_reason or "").strip():
            raise ValueError("override of the top-ranked case needs a reason")
        return self


# ---- A1a ------------------------------------------------------------------------
class LockFacts(_M):
    n_of_m: str
    capacity_limit: str
    hard_constraints: list[str]
    ai_boundary: str
    figures: list[str] = []
    open_questions: list[OpenQuestion] = []


class CaseScore(_M):
    case_id: str
    scores: dict[str, int]
    feasibility: str = ""
    prototype_vs_mock: str = ""
    rationale: str = ""
    risks: list[str] = []
    lock_facts: LockFacts

    @field_validator("scores")
    @classmethod
    def _range(cls, v: dict[str, int]) -> dict[str, int]:
        bad = {k: s for k, s in v.items() if not isinstance(s, int) or not 1 <= s <= 5}
        if bad:
            raise ValueError(f"scores must be integers 1-5: {bad}")
        return v


class A1aOut(_M):
    cases: list[CaseScore] = Field(min_length=1)
    recommended_case_id: str


# ---- A1b ------------------------------------------------------------------------
class BusinessNeed(_M):
    id: str = Field(pattern=r"^BN-\d+$")
    text: str
    tag: TAG


class Capability(_M):
    id: str = Field(pattern=r"^CAP-\d+$")
    text: str
    bn: list[str] = []

    @model_validator(mode="before")
    @classmethod
    def _bn_alias(cls, data: Any) -> Any:
        if isinstance(data, dict) and not data.get("bn") and data.get("linked_to_bn"):
            data = dict(data)
            data["bn"] = data["linked_to_bn"]
        return data

    @field_validator("bn", mode="before")
    @classmethod
    def _bn_list(cls, v: Any) -> Any:
        return _as_str_list(v)


class Requirement(_M):
    id: str = Field(pattern=r"^R-\d+$")
    text: str
    tag: TAG
    evidence: str = ""
    bn: list[str] = []
    cap: list[str] = []
    due_now: list[str] | bool = []

    @field_validator("bn", "cap", mode="before")
    @classmethod
    def _links(cls, v: Any) -> Any:
        return _as_str_list(v)

    @field_validator("due_now", mode="before")
    @classmethod
    def _due(cls, v: Any) -> Any:
        if isinstance(v, bool):
            return v
        return _as_str_list(v)


class Stakeholder(_M):
    id: str
    type: Literal["human", "agent"]
    role: str
    tag: TAG = "FACT"
    owner_role: str | None = None
    purpose: str | None = None
    tier: str | None = None
    reads: list[str] = []
    writes: list[str] = []
    never_do: list[str] = []
    escalation: str | None = None
    audit_evidence: str | None = None

    @field_validator("reads", "writes", "never_do", mode="before")
    @classmethod
    def _agent_lists(cls, v: Any) -> Any:
        return _as_str_list(v)

    @model_validator(mode="after")
    def _agent_fields(self) -> "Stakeholder":
        if self.type == "agent":
            missing = [f for f in ("owner_role", "purpose", "tier", "escalation", "audit_evidence") if not getattr(self, f)]
            if missing or not self.never_do:
                raise ValueError(f"agent {self.id} missing {missing + ([] if self.never_do else ['never_do'])}")
            if self.tier not in TIERS:
                raise ValueError(f"agent {self.id} tier {self.tier} not in {sorted(TIERS)}")
        return self


class A1bOut(_M):
    business_needs: list[BusinessNeed] = Field(min_length=1)
    capabilities: list[Capability] = Field(min_length=1)
    requirements: list[Requirement] = Field(min_length=1)
    stakeholders: list[Stakeholder] = Field(min_length=1)
    decision_taxonomy: list[Any] = []
    open_questions: list[OpenQuestion] = []

    @model_validator(mode="before")
    @classmethod
    def _canon_tags(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        data = dict(data)
        for key in ("business_needs", "requirements", "stakeholders"):
            rows = data.get(key)
            if not isinstance(rows, list):
                continue
            fixed = []
            for row in rows:
                if isinstance(row, dict) and "tag" in row:
                    row = dict(row)
                    row["tag"] = _canon_tag(row["tag"])
                fixed.append(row)
            data[key] = fixed
        return data

    @model_validator(mode="before")
    @classmethod
    def _keep_complete_questions(cls, data: Any) -> Any:
        """An open question with no gap and no working assumption is not usable, so it is dropped."""
        if not isinstance(data, dict) or not isinstance(data.get("open_questions"), list):
            return data
        data = dict(data)
        kept = []
        for q in data["open_questions"]:
            if not isinstance(q, dict):
                continue
            q = dict(q)
            if not q.get("gap"):
                for key in ("question", "description", "unknown", "issue", "missing"):
                    if q.get(key):
                        q["gap"] = q[key]
                        break
            if not q.get("working_assumption"):
                for key in ("assumption", "hypothesis", "default", "provisional"):
                    if q.get(key):
                        q["working_assumption"] = q[key]
                        break
            if all(q.get(k) for k in ("id", "topic", "gap", "owner_role", "working_assumption")):
                kept.append(q)
        data["open_questions"] = kept
        return data


# ---- A2a / A2b / A2c -------------------------------------------------------------
class Persona(_M):
    persona_id: str
    stakeholder_role: str
    goals: list[str]
    constraints: list[str]
    current_tools: list[str] = []
    success_looks_like: str


class A2aOut(_M):
    label: str
    personas: list[Persona] = Field(min_length=1)


class PainPoint(_M):
    id: str = Field(pattern=r"^PP-\d+$")
    text: str
    frequency_per_month: float | int | None = None
    time_cost_min: float | int | None = None
    root_cause_candidate: str = ""
    tag: Literal["ASSUMPTION"] = "ASSUMPTION"


class Interview(_M):
    persona_id: str
    journey_steps: list[str]
    pain_points: list[PainPoint] = Field(min_length=1)
    quotes: list[str]
    reject_if: str
    validation_questions: list[str] = Field(min_length=3, max_length=3)


class A2bOut(_M):
    label: str
    interviews: list[Interview] = Field(min_length=1)

    @field_validator("label")
    @classmethod
    def _label(cls, v: str) -> str:
        if "SYNTHETIC" not in v.upper():
            raise ValueError("interviews must be labelled SYNTHETIC – HYPOTHESES ONLY")
        return v


class FteInputs(_M):
    volume_per_month: float
    handle_minutes: float
    productive_hours_per_month: float = Field(gt=0)
    basis: str = ""
    tag: TAG = "ASSUMPTION"


class OpexInputs(_M):
    fte_cost_per_month: float = 0
    infra_per_month: float = 0
    tokens_per_month_usd: float = 0
    retry_fees_per_month: float = 0
    penalties_per_month: float = 0
    notifications_per_month: float = 0
    basis: str = ""
    tag: TAG = "ASSUMPTION"


class Kpi(_M):
    name: str
    baseline: str
    baseline_source: str = ""
    target: str
    target_basis: str = ""
    target_date: str = ""
    measure_owner: str = ""
    review_point: str = ""
    method: str = Field(min_length=3)
    source_status: Literal["measured", "assumed", "unknown"]


class A2cOut(_M):
    journeys: list[dict[str, Any]] = Field(min_length=1)
    pain_point_map: list[dict[str, str]] = Field(min_length=1)
    root_causes: list[dict[str, Any]] = []
    scope: dict[str, Any] = {}
    fte_inputs: FteInputs
    opex_inputs: OpexInputs
    kpis: list[Kpi] = []


# ---- A3 --------------------------------------------------------------------------
class WhyAI(_M):
    non_ai_alternative: str = Field(min_length=3)
    differentiator: str = Field(min_length=3)
    feasibility: str = Field(min_length=3)


class OptionAgent(_M):
    id: str
    tier: str

    @field_validator("tier")
    @classmethod
    def _tier(cls, v: str) -> str:
        if v not in TIERS:
            raise ValueError(f"tier {v} unknown")
        return v


class Option(_M):
    id: str
    name: str
    decision_path: str = Field(min_length=5)
    trace: list[str] = []
    ai_role: str
    why_ai: WhyAI
    agents: list[OptionAgent] = []
    data_needs: list[str]
    cost_drivers: list[str]
    reversal_trigger: str = Field(min_length=3)
    respects_ai_boundary: bool


class A3Out(_M):
    options: list[Option]
    rejected_ai_steps: list[dict[str, Any]] = []

    @model_validator(mode="after")
    def _shape(self) -> "A3Out":
        if len(self.options) < 2:
            raise ValueError("at least two options are required")
        paths = [" ".join(o.decision_path.lower().split()) for o in self.options]
        if len(set(paths)) != len(paths):
            raise ValueError("options must differ in decision path")
        bad = [o.id for o in self.options if not o.respects_ai_boundary]
        if bad:
            raise ValueError(f"options break the AI boundary: {bad}")
        return self


# ---- A6a -------------------------------------------------------------------------
class Hypothesis(_M):
    id: str = Field(pattern=r"^H-\d+$")
    statement: str
    validation_method: str
    pass_criteria: str = Field(min_length=3)


class PocRequirement(_M):
    id: str = Field(pattern=r"^R-\d+$")
    type: Literal["functional", "nonfunctional"]
    story: str
    acceptance: list[str] = Field(min_length=1)


class Field_(_M):
    name: str
    type: str
    values: list[Any] | None = None


class Entity(_M):
    name: str
    rows: int = Field(ge=1, le=5000)
    fields: list[Field_] = Field(min_length=1)


class A6aOut(_M):
    hypotheses: list[Hypothesis] = Field(min_length=1)
    requirements: list[PocRequirement] = Field(min_length=1)
    design: dict[str, Any]
    data_model: dict[str, Any]
    api_contracts: list[dict[str, Any]] = []
    sequence_flows: list[str] = []
    ui: dict[str, Any] = {}
    build: dict[str, list[list[str]]]

    @field_validator("data_model")
    @classmethod
    def _entities(cls, v: dict[str, Any]) -> dict[str, Any]:
        [Entity.model_validate(e) for e in v.get("entities", [])]
        if not v.get("entities"):
            raise ValueError("data_model.entities is required")
        return v


# ---- A6b / A6c / A6e / A9 / merge -------------------------------------------------
class A6bOut(_M):
    checks: dict[str, Literal["pass", "fail"]]
    verdict: Literal["pass", "fail"]
    issue_kind: Literal["none", "parameters", "sampling"] = "none"
    notes: str = ""


class FileChange(_M):
    path: str
    content: str
    reqs: list[str] = []


class A6cOut(_M):
    files: list[FileChange] = Field(min_length=1)
    notes: str = ""


class Finding(_M):
    id: str
    severity: Literal["critical", "high", "medium", "low"]
    area: str = ""
    finding: str
    disposition: Literal["fixed", "disclosed", "accepted"]


class A6eOut(_M):
    findings: list[Finding] = []
    injection_test: dict[str, Any]


class SectionEdit(_M):
    heading: str
    new_text: str
    gap_ids: list[str] = Field(min_length=1)
    change_summary: str = ""


class A9Out(_M):
    section_edits: list[SectionEdit] = Field(min_length=1)

    @model_validator(mode="before")
    @classmethod
    def _merge_edit_list(cls, data: Any) -> Any:
        """A list of edit objects is one remediation, not several documents."""
        if isinstance(data, list):
            edits: list[Any] = []
            for item in data:
                if isinstance(item, dict) and isinstance(item.get("section_edits"), list):
                    edits.extend(item["section_edits"])
                elif isinstance(item, dict) and item.get("heading"):
                    edits.append(item)
            return {"section_edits": edits}
        return data


class MergeOut(_M):
    files: list[FileChange] = Field(min_length=1)
    explanation: str = ""


SCHEMAS: dict[str, type[BaseModel]] = {
    "A1a": A1aOut, "A1a_second": A1aOut, "A1b": A1bOut, "A2a": A2aOut, "A2b": A2bOut, "A2c": A2cOut,
    "A3": A3Out, "A6a": A6aOut, "A6b": A6bOut, "A6c": A6cOut, "A6e": A6eOut, "A9": A9Out, "merge_resolver": MergeOut,
}


def errors_for(model: type[BaseModel], data: Any) -> list[str]:
    try:
        model.model_validate(data)
        return []
    except ValidationError as e:
        return [f"{'.'.join(str(p) for p in err['loc'])}: {err['msg']}" for err in e.errors()]


def checker(agent: str):
    model = SCHEMAS[agent]
    return lambda data: errors_for(model, data)
