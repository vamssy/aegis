"""Prompt loading: file body -> sha256[:12] version id (FR-AGENT-3)."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class PromptVersion:
    agent_id: str
    body: str
    version_id: str
    filename: str


def version_id_for(body: str) -> str:
    return hashlib.sha256(body.encode()).hexdigest()[:12]


def load_prompt(prompts_dir: Path, agent_id: str, version: str = "latest") -> PromptVersion:
    """Load prompts/<agent>/<version>.md; "latest" picks the highest vN."""
    agent_dir = prompts_dir / agent_id
    if version == "latest":
        candidates = sorted(
            agent_dir.glob("v*.md"),
            key=lambda p: int(re.sub(r"\D", "", p.stem) or 0),
        )
        if not candidates:
            raise FileNotFoundError(f"no prompt files in {agent_dir}")
        path = candidates[-1]
    else:
        path = agent_dir / f"{version}.md"
    body = path.read_text()
    return PromptVersion(
        agent_id=agent_id,
        body=body,
        version_id=version_id_for(body),
        filename=path.name,
    )
