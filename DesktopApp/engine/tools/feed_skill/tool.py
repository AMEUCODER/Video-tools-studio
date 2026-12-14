"""Feed Skill Info tool — view or append new production rules/learnings to SKILL.md."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from engine.base_tool import BaseTool, ToolContext
from engine.outputs import ToolOutput
from engine.schemas.requests import ParamSpec

_SECTIONS = [
    "7. Continuous Mastery & Quality Rules (Learned From Production Reviews)",
    "2. Script & Storytelling (Modern Standard Arabic)",
    "3. Visuals, Pacing & Captions",
    "4. Audio Mixing & Sound Design",
    "6. YouTube Packaging",
]


class FeedSkillTool(BaseTool):
    name = "feed_skill"
    label = "Feed Skill Info"
    description = "Inspect SKILL.md or feed new production rules, benchmarks, and learnings into it."
    accepts = "none"
    produces = "markdown"
    params = [
        ParamSpec("section", "Target Section", "choice", _SECTIONS[0], choices=_SECTIONS),
        ParamSpec("rule_title", "Rule Title (optional)", "text", ""),
        ParamSpec("rule_text", "New Skill Info / Rule (leave empty to view SKILL.md)", "textarea", ""),
    ]

    def run(
        self,
        input_path: Path | None,
        params: dict[str, Any],
        ctx: ToolContext,
    ) -> ToolOutput:
        skill_path = ctx.skill_path
        if skill_path.exists():
            current = skill_path.read_text(encoding="utf-8")
        elif (skill_path.parent / "SKILL.example.md").exists():
            current = (skill_path.parent / "SKILL.example.md").read_text(encoding="utf-8")
        else:
            current = "# Production Skill\n"

        rule_body = params["rule_text"].strip()
        if not rule_body:
            return ToolOutput(
                kind="markdown",
                mime="text/markdown; charset=utf-8",
                extension="md",
                data=current.encode("utf-8"),
                metadata={"action": "view", "skill_path": str(skill_path)},
            )

        title = params["rule_title"].strip()
        bullet = f"- **{title}:** {rule_body}" if title else f"- {rule_body}"
        if bullet in current:
            return ToolOutput(
                kind="markdown",
                mime="text/markdown; charset=utf-8",
                extension="md",
                data=current.encode("utf-8"),
                metadata={"action": "already_exists", "skill_path": str(skill_path)},
            )

        section_header = f"## {params['section']}"
        lines = current.splitlines()
        inserted = False
        new_lines: list[str] = []
        i = 0
        while i < len(lines):
            new_lines.append(lines[i])
            if not inserted and lines[i].strip().startswith(section_header[:20]):
                j = i + 1
                while j < len(lines) and not lines[j].startswith("## "):
                    new_lines.append(lines[j])
                    j += 1
                if new_lines and new_lines[-1].strip() != "":
                    new_lines.append(bullet)
                else:
                    new_lines.insert(len(new_lines) - 1, bullet)
                inserted = True
                i = j
                continue
            i += 1

        if not inserted:
            if new_lines and new_lines[-1].strip() != "":
                new_lines.append("")
            new_lines.append(section_header)
            new_lines.append(bullet)

        updated = "\n".join(new_lines).rstrip() + "\n"
        skill_path.write_text(updated, encoding="utf-8")
        return ToolOutput(
            kind="markdown",
            mime="text/markdown; charset=utf-8",
            extension="md",
            data=updated.encode("utf-8"),
            metadata={"action": "appended", "section": params["section"], "skill_path": str(skill_path)},
        )
