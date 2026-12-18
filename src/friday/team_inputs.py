"""Team 15 stakeholder inputs, from the Hotspot through every stage.

The people running this engagement are a stakeholder in their own right —
Team 15. On the Hotspot, and again on the Agent console panel for each
deliverable stage, they (and the business stakeholders, speaking through
the same panel) can add, at any time:

- their business know-how (free text, kept as the current statement),
- deep-research results pasted from other tools (ChatGPT, Perplexity),
- their own thoughts.

Every submission lands in one conversation log (`state/team_inputs.json`),
authored by Team 15 and tagged with the stage it was entered at
(`hotspot`, `D1`–`D5`). The collection format is the Hotspot's at every
stage; only the tag changes. When selection is re-initiated (Start with
rescore), that log is appended to the A1a selection brief, labelled as
stakeholder input — never as case evidence, so research claims cannot
become lock facts. The same log, under the same labelling, also goes to
every seat of every stage when that stage is drafted, reviewed or
remediated (D1: A1b, A2a, A2b, A2c, A2; D2: A3, A4; D3: A5; D4: A6a, A6c,
A6f and the synthetic-data context; D5: A7; review and remediation: A8,
A9), so a note given at a stage status update reaches the stage it was
given at and carries forward to every later stage. Per stage, the inputs
tagged at that stage are also simulated as a multi-party status-update
meeting (Team 15 and the business stakeholders with SDLC and the AI
personas) in the interview transcripts — see `friday.interviews`.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from friday.paths import Paths
from friday.util import now_iso, read_json, write_json

STAKEHOLDER = {
    "id": "team-15",
    "name": "Team 15",
    "role": "Business stakeholder",
    "side": "business",
    "source": "Hotspot inputs",
}
SOURCES = (
    ("business_know_how", "Business know-how"),
    ("chatgpt", "ChatGPT deep research"),
    ("perplexity", "Perplexity deep research"),
    ("our_thoughts", "Our thoughts"),
)
SOURCE_LABEL = dict(SOURCES)
# The stage an entry was entered at. `hotspot` is the selection stage (the
# original panel, and the default for entries saved before stage tags).
STAGES = (
    ("hotspot", "Use case selection"),
    ("D1", "D1"),
    ("D2", "D2"),
    ("D3", "D3"),
    ("D4", "D4"),
    ("D5", "D5"),
)
STAGE_LABEL = dict(STAGES)
DELIVERABLE_STAGES = tuple(key for key, _label in STAGES if key != "hotspot")
DEFAULT_STAGE = "hotspot"
MAX_TEXT = 20_000
MAX_TITLE = 180


class TeamInputError(ValueError):
    pass


def _path(paths: Paths) -> Path:
    return paths.state / "team_inputs.json"


def load(paths: Paths) -> dict[str, Any]:
    data = read_json(_path(paths), None) or {}
    entries = data.get("entries") if isinstance(data, dict) else None
    return {
        "stakeholder": dict(STAKEHOLDER),
        "know_how": str(data.get("know_how") or "") if isinstance(data, dict) else "",
        "entries": entries if isinstance(entries, list) else [],
    }


def entry_stage(entry: dict[str, Any]) -> str:
    """The stage tag of an entry. Entries saved before stage tags are Hotspot entries."""
    stage = str((entry or {}).get("stage") or DEFAULT_STAGE)
    return stage if stage in STAGE_LABEL else DEFAULT_STAGE


def add(paths: Paths, source: Any, text: Any, title: Any = "", operator: str | None = None,
        stage: Any = None) -> dict[str, Any]:
    if source not in SOURCE_LABEL:
        raise TeamInputError(f"source must be one of {sorted(SOURCE_LABEL)}")
    stage_key = DEFAULT_STAGE if stage is None or str(stage).strip() == "" else str(stage).strip()
    if stage_key not in STAGE_LABEL:
        raise TeamInputError(f"stage must be one of {sorted(STAGE_LABEL)}")
    body = str(text or "").strip()
    if not body:
        raise TeamInputError("write or paste an input first")
    if len(body) > MAX_TEXT:
        raise TeamInputError(f"input is longer than {MAX_TEXT} characters")
    data = load(paths)
    entry = {
        "id": f"T15-{len(data['entries']) + 1:03d}",
        "at": now_iso(),
        "stakeholder_id": STAKEHOLDER["id"],
        "stakeholder": STAKEHOLDER["name"],
        "operator": operator or "",
        "source": source,
        "source_label": SOURCE_LABEL[source],
        "stage": stage_key,
        "stage_label": STAGE_LABEL[stage_key],
        "title": str(title or "").strip()[:MAX_TITLE],
        "text": body,
    }
    data["entries"].append(entry)
    if source == "business_know_how":
        data["know_how"] = body
    write_json(_path(paths), data)
    return data


def public(data: dict[str, Any]) -> dict[str, Any]:
    """Payload shape: log newest first, counts per source and per stage, the stakeholder."""
    entries = []
    for entry in reversed(data.get("entries") or []):
        stage = entry_stage(entry)
        entries.append({**entry, "stage": stage, "stage_label": STAGE_LABEL[stage]})
    counts = {key: 0 for key, _label in SOURCES}
    counts_by_stage = {key: 0 for key, _label in STAGES}
    for entry in data.get("entries") or []:
        if entry.get("source") in counts:
            counts[entry["source"]] += 1
        counts_by_stage[entry_stage(entry)] += 1
    return {
        "stakeholder": data.get("stakeholder") or dict(STAKEHOLDER),
        "know_how": data.get("know_how") or "",
        "sources": [{"id": key, "label": label} for key, label in SOURCES],
        "stages": [{"id": key, "label": label} for key, label in STAGES],
        "counts": counts,
        "counts_by_stage": counts_by_stage,
        "entries": entries,
    }


def _log_block(data: dict[str, Any], guidance: str) -> str:
    """The whole conversation log under one guidance paragraph. Empty if none."""
    entries = data.get("entries") or []
    if not entries:
        return ""
    lines = [
        "--- Stakeholder Team 15 inputs (from the use case selection log) ---",
        guidance,
    ]
    # No per-entry cap: the full text of every entry goes into the brief.
    if data.get("know_how"):
        lines.append(f"\nBusiness know-how (current statement):\n{data['know_how']}")
    for entry in entries:
        if entry.get("source") == "business_know_how":
            continue
        head = (f"\n- [{entry.get('source_label') or entry.get('source')} · entered at "
                f"{STAGE_LABEL[entry_stage(entry)]}] {entry.get('title') or '(no title)'} ({entry.get('at') or ''})")
        lines.append(head + "\n" + str(entry.get("text") or ""))
    earlier = [e for e in entries if e.get("source") == "business_know_how"][:-1]
    for entry in earlier:
        lines.append(f"\n- [Business know-how, earlier statement · entered at "
                     f"{STAGE_LABEL[entry_stage(entry)]}] ({entry.get('at') or ''})\n"
                     + str(entry.get("text") or ""))
    return "\n".join(lines)


def selection_block(data: dict[str, Any]) -> str:
    """The Team 15 block appended to the A1a brief on a re-run. Empty if none."""
    return _log_block(
        data,
        "Team 15 is a business stakeholder in this selection. Use these inputs to inform "
        "feasibility and business-value judgement where they add business context. They are "
        "stakeholder input, not case evidence: do not extract lock facts from them, and do "
        "not treat an external research claim as a case-stated figure.",
    )


_STAGE_GUIDANCE = {
    "D1": (
        "stakeholder interests, business needs, root-cause hypotheses, scope, KPI target "
        "bases and open questions"
    ),
    "D2": (
        "the architecture options, their trade-offs and controls, the current state, and "
        "open questions for the decision"
    ),
    "D3": (
        "the future-state workflow, stakeholder mapping, exceptions and safeguards, and "
        "how value is realised; they do not reopen the case slice or the case lock, which "
        "D3 never receives"
    ),
    "D4": (
        "the proof-of-concept design, build, synthetic data and evidence note; they never "
        "change a pass criterion after the run or exceed the frozen D2 decision"
    ),
    "D5": (
        "the delivery roadmap, dependencies, risks and mitigations, and estimated value "
        "(labelled estimated, never measured)"
    ),
}


def stage_block(data: dict[str, Any], stage: str) -> str:
    """The Team 15 block given to every seat of one stage. Empty if none.

    The whole log goes to every stage: an entry tagged at an earlier stage
    carries forward, and an entry tagged at this stage is the input from
    this stage's status update with Team 15 and the business stakeholders.
    """
    if stage not in DELIVERABLE_STAGES:
        raise TeamInputError(f"stage must be one of {sorted(DELIVERABLE_STAGES)}")
    return _log_block(
        data,
        f"Team 15 is a business stakeholder in this deliverable ({stage}). Entries are "
        f"tagged with the stage they were entered at: entries tagged {stage} are the "
        f"input from the {stage} status update with Team 15 and the business "
        "stakeholders, and entries tagged at earlier stages carry forward. Use these "
        f"inputs to inform {_STAGE_GUIDANCE[stage]} where they add business context. "
        "They are stakeholder input, not case evidence: do not extract case facts or "
        "lock facts from them, do not treat an external research claim as a case-stated "
        "figure or a measured baseline, do not let them overrule a frozen upstream "
        "deliverable, and tag anything derived from them ASSUMPTION or HYPOTHESIS with "
        "Team 15 as the source.",
    )


def d1_block(data: dict[str, Any]) -> str:
    """The Team 15 block given to every D1 seat. Empty if none."""
    return stage_block(data, "D1")
