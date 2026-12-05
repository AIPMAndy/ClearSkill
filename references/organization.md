# File organization and desktop planning

ClearSkill separates two goals: cleanup reduces storage; organization reduces retrieval and switching costs. Neither is evidence for the other.

## Evidence and numbering

Inspect the scanner's organization inventory (Desktop, Downloads, Documents, optional user-selected roots). It includes small files, existing numeric prefixes and entry types, not file contents. Treat truncated results as samples, missing/unreadable roots as unknown. Do not assume a missing standard folder is an empty desktop; it may be redirected. Links/reparse points, app bundles, repositories, sync roots, and unknown files require review, not automatic moves.

Use existing confirmed categories first. If no memory exists, propose a hierarchy rather than imposing one. A generic example (not preconfigured):
- 00 Inbox / 待整理
- 01 Management / 管理
- 02 Operations / 运营
- 03 Projects / 项目
- 90 Knowledge / 知识资产
- 99 Archive / 归档

Use four digits for subcategories where the user prefers them (e.g. 0201). Preserve established category codes; never renumber existing projects arbitrarily. Recommend a naming rule such as `0201_Project_Document_YYYY-MM-DD.ext` only if it fits the user's observed and approved conventions.

Desktop: propose a small set of frequently used entry points and an inbox; use Finder aliases or Windows shortcuts to preserve underlying paths. Ten visible items is a suggested starting target, not a requirement. Downloads is an intake area; suggest classify/archive/review, not mass-delete. Documents should have stable project and category roots. Never move active repositories, vaults, databases, sync folders or AI configuration without dependency and backup checks. Identical names/sizes alone do not prove duplicates.

## Analysis JSON extension

Preserve legacy green/yellow/red and summary fields. Add:

```json
{
  "organization": {
    "inventory": [],
    "recommendations": [
      {
        "source": "/example/Downloads/report.pdf",
        "target": "/example/Documents/02 Operations/report.pdf",
        "category": "02 Operations",
        "reason": "Illustrative only; confirm content and category first.",
        "risk": "中 — check sync and references",
        "priority": "P1"
      }
    ],
    "desktop": {
      "current": "Observed count and issues, or unknown if not scanned",
      "target": ["00 Inbox", "Project shortcuts"],
      "actions": ["Review candidate paths before moving"]
    },
    "memory": {"status": "not_created", "rules": {}},
    "memory_updates": ["Propose a naming convention for approval"]
  }
}
```

Actual recommendations require observed sources, exact paths, proposed targets, rationale and risk. Never fabricate a path or label a proposal completed. If content or purpose is uncertain, request review. Do not overwrite a destination; check collisions, permissions, sync and path dependencies before execution. No move/rename/delete command is exposed by the organization report.

## Local preference memory

Default: `~/.clearskill/organization-memory.json`. Scans read it; they never write it. Use a user-reviewed complete rules JSON like the following (generic examples only):

```json
{
  "naming_rule": "编号_项目_内容_YYYY-MM-DD.ext",
  "desktop_limit": 10,
  "categories": [
    {"code": "00", "label": "Inbox"},
    {"code": "02", "label": "Operations"},
    {"code": "0201", "label": "Content"}
  ],
  "protected_paths": [],
  "decisions": ["Keep project roots stable; prefer shortcuts."]
}
```

After explicitly approving the exact rules, the user or authorized agent runs:

```bash
python3 scripts/organization.py remember --rules /path/to/reviewed-rules.json --confirm
```

This replaces the complete local preferences atomically; preserve existing approved categories, protected paths and prior decisions when preparing the next version. It is not a file-action authorization. Review invalid memory instead of silently overwriting it. Never upload personal inventory, reports, rules, or machine paths to public repositories. The report itself contains private paths; share only a redacted copy.
