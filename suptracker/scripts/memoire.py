"""The project memory a red team reads: CLAUDE.md plus every rule file of .claude/rules/ (A5.3, owner 2026-12-13).

CLAUDE.md holds what every session needs; the rule files hold each domain's rules and load only when Claude Code reads or edits a
file of that domain (their `paths` frontmatter). A red team checking that a rule is written reads the WHOLE memory through
`texte()`, never one file: a rule moved from one file to another stays found."""
from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
RULES = REPO / ".claude" / "rules"


def fichiers(repo: Path = REPO) -> list[Path]:
    """CLAUDE.md first, then the rule files in name order (recursively, as Claude Code reads them)."""
    out = [repo / "CLAUDE.md"] if (repo / "CLAUDE.md").exists() else []
    return out + sorted((repo / ".claude" / "rules").rglob("*.md"))


def texte(repo: Path = REPO) -> str:
    """The whole memory as one text (each file once, in `fichiers` order)."""
    return "\n".join(p.read_text(encoding="utf-8") for p in fichiers(repo))
