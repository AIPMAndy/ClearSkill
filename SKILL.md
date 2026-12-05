---
name: clear-skill
description: >
  Use when the user wants to analyze or clean disk/storage space on macOS or
  Windows, or organize files, numbered folders, Downloads, Desktop, and local
  organization preferences, including "文件整理", "桌面整理", "磁盘满了", "清理空间", "哪些东西占地方", "storage cleanup",
  "disk cleanup", "clear cache", or when they ask what can be safely deleted.
  Do not use for RAM/process memory questions.
---

# ClearSkill

ClearSkill turns a disk scan into a cleanup decision list. It does not merely
rank large folders; it explains whether each item is safe waste, user data that
needs review, or something that should not be touched directly. Every normal run
also delivers evidence-based file and desktop organization advice and reuses
locally confirmed organization preferences. Organization is not deletion.

## Safety Rules

- Scan first, read-only. Use `df`, `du`, `diskutil`, `stat`, `ls`, and metadata
  inspection only until the user explicitly confirms a cleanup action.
- Never move, rename, archive, or reorganize user files without a separate explicit confirmation and dependency review. Organization proposals never populate cleanup allowlists.
- Do not persist organization preferences until the user approves the exact rules. Keep memory and scan/report data local; never commit personal paths or upload them automatically.
- Never clear Trash automatically. Moving to Trash is reversible; emptying Trash
  is a separate user decision.
- Never perform permanent deletion via the report server. Only green candidates independently accepted by the cache policy can be sent to native Trash; yellow and red are review-only.
- Keep paths and commands exactly as-is. Do not translate filesystem paths.
- Mark all reclaimable space as estimated.
- Use emoji and friendly language in summaries to make results scannable.
- Always explain WHY something is safe or risky — users need context to trust decisions.

## Workflow

### Step 1: Scan

```bash
python3 scripts/scan.py > /tmp/clearskill_scan.json
```

The script detects macOS or Windows and outputs:
- `system`: OS, disk totals, filesystem, home directory, and disks.
- `groups`: size-sorted directories from home, app data, caches, downloads,
  applications, containers, and development caches.
- `denied`: directories that could not be read, when available.
- `organization`: bounded metadata inventory of Desktop, Downloads and Documents (including small/zero-byte files), plus previously confirmed local rules. It does not inspect contents, follow symlinks or create files. Report missing/redirected, partial and truncated roots honestly. For a user-selected custom folder, run `python3 scripts/organization.py scan --root /path/to/folder`.

**Reducing permission prompts**: If the user complains about repeated macOS
permission dialogs ("Paseo wants to access other apps' data"), use fast mode:

```bash
python3 scripts/scan.py --skip-protected > /tmp/clearskill_scan.json
```

This skips `Containers` and `Group Containers` directories that trigger
permission prompts. Faster, no popups, but misses some app data (WeChat, Lark,
etc.). Mention this trade-off to the user when suggesting it.

### Step 2: Classify With Cleanup Decisions

Read the platform reference first:
- macOS: `references/macos.md`
- Windows: `references/windows.md`

Then inspect `/tmp/clearskill_scan.json`. Do not put every large thing into the
cleanup list. Only list items where a human has a cleanup decision to make.
System files and normal active application data can stay in "system and other".

Use these three decision classes:

| Class | Report label | Meaning | Allowed action |
|---|---|---|---|
| Safe Clean | 可清理 | Rebuildable cache, temporary file, installer cache, generated build output | `trash_paths` candidates; server independently validates exact cache roots before Trash |
| Review First | 需确认 | User data, app-managed data, downloads, chat/media, projects, browser profiles | open folder or app instructions; Trash only for verified safe subpaths |
| Do Not Touch | 别乱动 | System files, app bundles, live databases, core app state, risky unknowns | explain safe indirect action only |

For every listed item, write the cleanup decision clearly:

- **为什么占空间**: what this directory stores and why it grew.
- **删了会怎样**: the user-visible effect after removal.
- **推荐动作**: one concrete next action, not generic advice.
- **风险等级**: `低`, `中`, or `高`.
- **可释放估算**: use `size_estimate` for Safe Clean and `size` elsewhere.

Required item fields:

```json
{
  "name": "pnpm 包缓存",
  "path": "/Users/andy/Library/pnpm",
  "size_estimate": "约 2.4 GB",
  "why": "pnpm 保存下载过的包以便复用。",
  "delete_effect": "删除后下次安装依赖会重新下载包，不会删除项目代码。",
  "recommended_action": "先移到废纸篓；确认项目安装依赖正常后再清空废纸篓。",
  "risk_level": "低",
  "trash_paths": ["/Users/andy/Library/pnpm"],
  "commands": [{"label": "官方清理", "cmd": "pnpm store prune"}]
}
```

Compatibility field mapping:
- Safe Clean uses `green[]`; include `why`, `delete_effect`,
  `recommended_action`, `risk_level`, `trash_paths`, and `commands`.
- Review First uses `yellow[]`; include `content_profile`, `why_manual`,
  `disposal`, `risk`, plus `recommended_action` and `risk_level`.
- Do Not Touch uses `red[]`; include `why_keep`, `indirect_release`, plus
  `recommended_action` when useful and `risk_level`.

### Step 3: Plan File and Desktop Organization (required)

Read [references/organization.md](references/organization.md). Use the inventory
and confirmed memory from the scan. Do not infer actual folder contents from
names alone; flag ambiguous files for review. Prefer the user's existing
numbered categories and naming conventions to a new hierarchy.

Always produce an `organization` object in the analysis JSON: preserve scan
`inventory` and `memory`, add `recommendations` (current path, proposed target,
category, evidence/reason, risk and priority), `desktop` (current state, target
layout, actions), and `memory_updates` (new proposed rules or decisions).
Even if no moves are justified, explicitly explain why. If inventory is missing
or unreadable, give clearly labeled provisional guidance and request a local
scan rather than inventing paths or counts. Separate cleanup from organization:
moving files does not reclaim disk space. Check project paths, aliases,
sync roots, application libraries and automation dependencies before any move.
Never add an organization target or source to green/yellow cleanup allowlists.

If the user approves an updated set of local preferences, save the complete
reviewed rules with `python3 scripts/organization.py remember --rules /path/to/reviewed-rules.json --confirm`.
Carry forward prior approved rules/decisions unless the user explicitly changes
them. Do not save unconfirmed suggestions. No automatic file moves.

### Step 4: Generate The Report

Create `/tmp/clearskill_analysis.json`, then choose mode:

```bash
# Static, shareable, no one-click file actions
python3 scripts/build_report.py /tmp/clearskill_analysis.json ~/Desktop/clearskill-report.html

# Interactive local server with guarded actions
python3 scripts/server.py /tmp/clearskill_analysis.json

# Server mode without auto-opening browser (if Claude opens it separately)
python3 scripts/server.py /tmp/clearskill_analysis.json --no-browser
```

Use the server mode when the user wants buttons for cleanup. It binds to
`127.0.0.1`, generates a per-session token, and only accepts independently checked exact cache roots from green entries. See `references/cleanup-safety.md`; permanent deletion is disabled.
Add `--no-browser` flag to prevent duplicate browser windows if Claude Code
already opens the URL separately.

### Step 5: Summarize

In chat, give a short conclusion:
- total Safe Clean estimate
- the first 2-3 actions to take
- the riskiest Review First / Do Not Touch item
- the highest-priority file organization proposal and desktop change, with current and target paths when known
- whether preference memory was loaded, is missing, or has proposed updates awaiting approval
- the report path or local URL

Example summary format:
```
✓ 扫描完成。可清理约 3.2 GB 缓存，建议优先处理：

1. 【可清理 2.4 GB】pnpm 包缓存 — 移到废纸篓，确认项目正常后清空
2. 【可清理 0.8 GB】Homebrew 缓存 — 或运行 brew cleanup

⚠️ 需要你确认的：
- 微信数据 3.0 GB — 在微信内清理聊天文件，不要直接删除目录

📄 详细报告: ~/Desktop/clearskill-report.html
```

Keep the summary actionable and prioritized. Users should know what to do first without reading the full report.

## Classification Guide

### Safe Clean / 可清理

Use only when deletion is normally recoverable by regeneration or re-download:
- package caches: npm, pnpm, pip, uv, cargo registry/cache, Homebrew cache
- Playwright/browser binaries used by test tools
- Xcode DerivedData and build products
- updater caches and installer remnants
- temporary files with no user-authored content

If in doubt, downgrade to Review First.

### Review First / 需确认

Use when the bytes may contain user intent or app state:
- `Desktop`, `Downloads`, documents, media, archives
- chat apps such as WeChat, Feishu/Lark, Slack, Discord
- browser profile folders, extension data, cookies, history
- app containers, UUID containers, unknown hidden folders
- project folders with `node_modules`, build outputs mixed with source

Prefer app-native cleanup instructions for app-managed data. Do not provide yellow `trash_paths`; use app-native cleanup or manual review.

### Do Not Touch / 别乱动

Use when manual deletion is likely to break software or hide a better workflow:
- application bundles in `/Applications`
- system directories, APFS snapshots, swap, protected OS data
- live databases and app core state
- unknown large paths that cannot be identified confidently

Give an indirect action: uninstall via Finder/App Store/vendor uninstaller,
clear inside the app, restart, or change app retention settings.

## Report Shape

The report should read in this order:
1. Current disk state and Safe Clean estimate.
2. "Start here" priorities.
3. Three decision groups: 可清理, 需确认, 别乱动.
4. File organization and desktop layout: observed inventory, numbered categories, concrete proposals, risks, and local memory status.
5. Top usage table for orientation.
6. Long-term habits.

The UI is intentionally simple: plain cards, visible recommended action,
folded technical details, no decorative hero layout, and no dense table as the
first screen.

## Dependencies

All scripts use Python 3 standard library only. macOS includes the required
`du`, `diskutil`, and `osascript` commands. On Windows, use `python` or `py -3`
instead of `python3` if needed.
