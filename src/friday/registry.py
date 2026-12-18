from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

REQUIRED = ["id", "version", "role", "track", "phase", "catalogue_id", "deliverable", "reqs",
            "tier", "never_do", "inputs", "outputs"]
TIERS = {"read-only", "recommend", "draft", "execute-with-approval"}
TRACKS = {"SEL", "SOL", "SDLC", "QA", "OPS"}
ELIGIBILITY_KEYS = ("llm", "tool_calls", "memory", "tools", "memory_keys", "autonomy", "human_owner")
ALLOWED_TOOLS = {"read_inputs", "save_output", "write_poc"}
PLACEHOLDER = re.compile(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}")
AGENT_FILES = ["A0", "A1a", "A1b", "A1c", "A2a", "A2b", "A2c", "A2", "A3", "A4", "A5",
               "A6a", "A6b", "A6c", "A6d", "A6e", "A6f", "A7", "A8", "A9", "A10"]


class RegistryError(ValueError):
    pass


@dataclass
class Template:
    meta: dict[str, Any]
    body: str
    path: Path
    sha256: str = field(default="")

    @property
    def id(self) -> str:
        return self.meta["id"]

    def render(self, ctx: dict[str, str], preamble: str = "") -> str:
        missing = sorted({m for m in PLACEHOLDER.findall(self.body) if m not in ctx})
        if missing:
            raise RegistryError(f"{self.id}: unresolved placeholders {missing}")
        text = PLACEHOLDER.sub(lambda m: str(ctx[m.group(1)]), self.body)
        return (preamble.strip() + "\n\n" + text.strip() + "\n") if preamble else text


def parse(path: Path) -> Template:
    raw = path.read_text(encoding="utf-8")
    if not raw.startswith("---"):
        raise RegistryError(f"{path.name}: missing front matter")
    _, fm, body = raw.split("---", 2)
    meta = yaml.safe_load(fm) or {}
    missing = [k for k in REQUIRED if k not in meta]
    if missing:
        raise RegistryError(f"{path.name}: front matter missing {missing}")
    if meta["tier"] not in TIERS:
        raise RegistryError(f"{path.name}: tier {meta['tier']} not in {sorted(TIERS)}")
    if meta["tier"] == "execute-with-approval":
        raise RegistryError(f"{path.name}: no pipeline agent may hold execute tier")
    if meta["track"] not in TRACKS:
        raise RegistryError(f"{path.name}: track {meta['track']} unknown")
    if not body.strip():
        raise RegistryError(f"{path.name}: empty instructions")
    return Template(meta, body.lstrip("\n"), path, hashlib.sha256(raw.encode("utf-8")).hexdigest())


class Registry:
    def __init__(self, prompts_dir: Path):
        self.dir = prompts_dir
        self.templates: dict[str, Template] = {}
        self.shared: dict[str, str] = {}
        for p in sorted(prompts_dir.glob("*.md")):
            if p.name.startswith("00_"):
                self.shared[p.stem] = p.read_text(encoding="utf-8")
                continue
            t = parse(p)
            if t.id in self.templates:
                raise RegistryError(f"duplicate prompt id {t.id} in {p.name} and {self.templates[t.id].path.name}")
            self.templates[t.id] = t

    def get(self, template_id: str) -> Template:
        if template_id not in self.templates:
            raise RegistryError(f"unknown prompt id {template_id}")
        return self.templates[template_id]

    def by_agent(self, agent: str) -> Template:
        for t in self.templates.values():
            if t.meta.get("agent") == agent:
                return t
        raise RegistryError(f"no template for agent {agent}")

    def preamble(self) -> str:
        return self.shared.get("00_preamble", "")

    def render(self, template_id: str, ctx: dict[str, str]) -> str:
        t = self.get(template_id)
        pre = self.preamble()
        if t.meta.get("include_format"):
            pre += "\n\n" + self.shared.get("00_format_v3", "")
        return t.render(ctx, pre)

    def index(self) -> list[dict[str, Any]]:
        return [{"id": t.id, "agent": t.meta.get("agent"), "track": t.meta["track"], "phase": t.meta["phase"],
                 "catalogue_id": t.meta["catalogue_id"], "deliverable": t.meta["deliverable"], "reqs": t.meta["reqs"],
                 "tier": t.meta["tier"], "version": t.meta["version"], "path": t.path.name, "sha256": t.sha256,
                 "llm": t.meta.get("llm"), "tool_calls": t.meta.get("tool_calls"), "memory": t.meta.get("memory"),
                 "autonomy": t.meta.get("autonomy"), "human_owner": t.meta.get("human_owner")}
                for t in sorted(self.templates.values(), key=lambda x: x.id)]

    def write_index(self) -> Path:
        out = self.dir / "registry.json"
        out.write_text(json.dumps(self.index(), indent=2), encoding="utf-8", newline="\n")
        return out

    def check_agents(self) -> None:
        agents = {t.meta.get("agent") for t in self.templates.values()}
        missing = [a for a in AGENT_FILES if a not in agents]
        if missing:
            raise RegistryError(f"missing agent prompts: {missing}")

    def check_eligibility(self) -> None:
        """An autonomy level is assigned only after llm, tool_calls, and memory all hold.

        Levels are 2 (recommend), 3 (draft), and 4 (bounded file writes). Level 5 is defined
        in config/autonomy.yaml and is not assignable: no seat may accept its own output.
        """
        from friday.stages import autonomy, check_stage_pack
        spec = autonomy()
        assignable = set(spec["assignable"])
        for t in self.templates.values():
            meta = t.meta
            missing = [k for k in ELIGIBILITY_KEYS if k not in meta]
            if missing:
                raise RegistryError(f"{t.path.name}: eligibility missing {missing}")
            for key in ("llm", "tool_calls", "memory"):
                if not isinstance(meta[key], bool):
                    raise RegistryError(f"{t.path.name}: {key} must be true or false")
            tools = list(meta["tools"] or [])
            keys = list(meta["memory_keys"] or [])
            unknown = sorted(set(tools) - ALLOWED_TOOLS)
            if unknown:
                raise RegistryError(f"{t.path.name}: unknown tools {unknown}")
            if meta["tool_calls"] != bool(tools):
                raise RegistryError(f"{t.path.name}: tool_calls must match a non-empty tools list")
            if meta["memory"] != bool(keys):
                raise RegistryError(f"{t.path.name}: memory must match a non-empty memory_keys list")
            owner = str(meta.get("human_owner") or "").strip()
            if not owner:
                raise RegistryError(f"{t.path.name}: human_owner is required")
            level = meta.get("autonomy")
            base = meta["llm"] and meta["tool_calls"] and meta["memory"]
            if level == 5 or level not in (None, *assignable):
                raise RegistryError(
                    f"{t.path.name}: autonomy {level!r} is not assignable. "
                    f"Level 5 stays unassigned: {spec['levels'][5]['reason']}"
                )
            if base and level is None:
                raise RegistryError(f"{t.path.name}: base requirements met; assign autonomy 2, 3, or 4")
            if not base and level is not None:
                raise RegistryError(f"{t.path.name}: autonomy requires llm, tool_calls, and memory")
            if level == 2 and meta["tier"] != "recommend":
                raise RegistryError(f"{t.path.name}: level 2 is the recommend tier")
            if level == 3 and meta["tier"] != "draft":
                raise RegistryError(f"{t.path.name}: level 3 is the draft tier")
            if level == 4 and "write_poc" not in tools:
                raise RegistryError(f"{t.path.name}: level 4 requires the write_poc tool")
        check_stage_pack(set(self.templates))
