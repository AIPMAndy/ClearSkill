#!/usr/bin/env python3
"""Bounded, metadata-only organization inventory and explicitly saved local preferences."""
import argparse
import json
import os
import re
import stat
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from organization_plan import plan_organization

MEMORY = Path.home() / ".clearskill" / "organization-memory.json"
LIMIT = 500
PREFIX = re.compile(r"^(\d{2,4})(?=[\s_.-]|$)")


def validate_rules(rules):
    if not isinstance(rules, dict):
        raise ValueError("rules must be an object")
    allowed = {"naming_rule", "desktop_limit", "categories", "protected_paths", "decisions"}
    if set(rules) - allowed:
        raise ValueError("unknown rules field")
    if not isinstance(rules.get("naming_rule", ""), str):
        raise ValueError("naming_rule must be text")
    limit = rules.get("desktop_limit", 10)
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("desktop_limit must be an integer between 1 and 100")
    categories = rules.get("categories", [])
    if not isinstance(categories, list):
        raise ValueError("categories must be a list")
    codes = set()
    for category in categories:
        if not isinstance(category, dict) or set(category) - {"code", "label", "description"}:
            raise ValueError("invalid category")
        code = category.get("code")
        label = category.get("label")
        if not isinstance(code, str) or not re.fullmatch(r"\d{2,4}", code) or code in codes:
            raise ValueError("category codes must be unique 2-4 digit strings")
        if not isinstance(label, str) or not label.strip() or not isinstance(category.get("description", ""), str):
            raise ValueError("category label and description must be text")
        codes.add(code)
    for key in ("protected_paths", "decisions"):
        value = rules.get(key, [])
        if not isinstance(value, list) or not all(isinstance(x, str) and x.strip() for x in value):
            raise ValueError(key + " must be a list of nonempty strings")
    return rules


def load_memory(path=MEMORY):
    try:
        with Path(path).open(encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict) or data.get("version") != 1:
            raise ValueError("unsupported memory version")
        validate_rules(data["rules"])
        return {"status": "loaded", "rules": data["rules"],
                "confirmed_at": data.get("confirmed_at", "")}
    except FileNotFoundError:
        return {"status": "not_created", "rules": {}}
    except (OSError, ValueError, KeyError, TypeError):
        return {"status": "invalid_or_unreadable", "rules": {}}


def save_memory(rules, path=MEMORY):
    """Called only by the explicit remember --confirm CLI, never by a scan."""
    validate_rules(rules)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {"version": 1, "rules": rules,
            "confirmed_at": datetime.now(timezone.utc).isoformat()}
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         delete=False) as f:
            tmp = f.name
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(tmp, path)
    finally:
        if tmp and os.path.exists(tmp):
            os.unlink(tmp)
    return data


def inventory(root, label, limit=LIMIT):
    """Inspect immediate visible children only; no content reads or symlink traversal."""
    root = Path(root)
    out = {"label": label, "path": str(root), "status": "ok", "entries": [],
           "observed_count": 0, "numbered_count": 0, "truncated": False,
           "skipped_hidden": 0}
    try:
        if root.is_symlink():
            out["status"] = "linked_root_skipped"
            return out
        with os.scandir(root) as entries:
            for index, entry in enumerate(entries):
                if index >= limit:
                    out["truncated"] = True
                    break
                if entry.name.startswith("."):
                    out["skipped_hidden"] += 1
                    continue
                try:
                    meta = entry.stat(follow_symlinks=False)
                    mode = meta.st_mode
                    # Reparse points include Windows junctions and some cloud placeholders.
                    linked = stat.S_ISLNK(mode) or bool(getattr(meta, "st_file_attributes", 0) & 0x400)
                    kind = "link" if linked else "folder" if stat.S_ISDIR(mode) else "file" if stat.S_ISREG(mode) else "other"
                    prefix = PREFIX.match(entry.name)
                    item = {"name": entry.name, "path": entry.path, "kind": kind,
                            "number_prefix": prefix.group(1) if prefix else "",
                            "extension": Path(entry.name).suffix.lower() if kind == "file" else "",
                            "size_bytes": meta.st_size if kind == "file" else None}
                    out["entries"].append(item)
                    out["numbered_count"] += bool(prefix)
                except OSError:
                    out["status"] = "partial"
    except FileNotFoundError:
        out["status"] = "not_found"
    except OSError:
        out["status"] = "unreadable"
    out["entries"].sort(key=lambda x: x["name"].casefold())
    out["observed_count"] = len(out["entries"])
    return out


def scan_organization(home=None, memory_path=MEMORY):
    home = Path(home) if home is not None else Path.home()
    # Standard folders only. Redirected/custom roots can be inspected explicitly.
    roots = [inventory(home / name, name) for name in ("Desktop", "Downloads", "Documents")]
    data = {"inventory": roots, "memory": load_memory(memory_path)}
    data.update(plan_organization(data))
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    scan = sub.add_parser("scan")
    scan.add_argument("--root", action="append", default=[], help="Additional user-selected folder")
    scan.add_argument("--memory", type=Path, default=MEMORY)
    remember = sub.add_parser("remember")
    remember.add_argument("--rules", type=Path, required=True, help="User-reviewed complete rules JSON")
    remember.add_argument("--memory", type=Path, default=MEMORY)
    remember.add_argument("--confirm", action="store_true", help="Confirm writing local preference memory")
    args = parser.parse_args()
    if args.command == "scan":
        data = scan_organization(memory_path=args.memory)
        data["inventory"].extend(inventory(Path(p).expanduser(), "Custom") for p in args.root)
    else:
        if not args.confirm:
            parser.error("review the rules and pass --confirm before saving")
        with args.rules.open(encoding="utf-8") as f:
            rules = json.load(f)
        data = save_memory(rules, args.memory)
    print(json.dumps(data, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
