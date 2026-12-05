"""Fail-closed policy for report-driven destructive actions (stdlib only)."""
import os
import stat
from pathlib import Path

# Exact, rebuildable cache locations only. Broader developer roots, user files,
# app state, projects, Downloads and sync folders require manual review.
CACHE_ROOTS = (
    '.npm/_cacache', '.cache/pip', '.cache/uv', '.cache/ms-playwright',
    'Library/Caches/pip', 'Library/Caches/uv', 'Library/Caches/ms-playwright',
    'Library/Caches/Homebrew', 'Library/Developer/Xcode/DerivedData',
    'AppData/Local/pip/Cache', 'AppData/Local/uv/cache',
    'AppData/Local/npm-cache/_cacache', 'AppData/Local/ms-playwright',
)
MAX_ENTRIES = 50000


def normalized(path):
    if not isinstance(path, str) or not path or not os.path.isabs(path):
        raise ValueError('absolute path required')
    if '..' in Path(path).parts or '\x00' in path:
        raise ValueError('unsafe path')
    return os.path.normcase(os.path.normpath(path))


def overlaps(a, b):
    try:
        shared = os.path.commonpath([a, b])
    except ValueError:
        return False
    return shared == a or shared == b


def linked(meta):
    return stat.S_ISLNK(meta.st_mode) or bool(getattr(meta, 'st_file_attributes', 0) & 0x400)


def fingerprint(meta):
    return (meta.st_dev, meta.st_ino, meta.st_mtime_ns, meta.st_ctime_ns)


def inspect_candidate(path, home, protected=(), max_entries=MAX_ENTRIES):
    """Return root identity, or raise; never follows links or modifies files."""
    path = normalized(path)
    home = normalized(home)
    roots = {normalized(os.path.join(home, *p.split('/'))) for p in CACHE_ROOTS}
    if path not in roots:
        raise ValueError('not an explicitly supported cache root')
    if any(overlaps(path, normalized(os.path.realpath(os.path.expanduser(p)))) for p in protected):
        raise ValueError('overlaps a protected path')
    if normalized(os.path.realpath(path)) != path:
        raise ValueError('linked or redirected path')
    home_meta = os.lstat(home)
    if linked(home_meta):
        raise ValueError('linked home')
    current = home
    for part in Path(os.path.relpath(path, home)).parts:
        current = os.path.join(current, part)
        meta = os.lstat(current)
        if linked(meta) or not stat.S_ISDIR(meta.st_mode) or meta.st_dev != home_meta.st_dev:
            raise ValueError('link, non-directory or mount in candidate path')
        if os.path.lexists(os.path.join(current, '.git')):
            raise ValueError('repository path')
    identity = fingerprint(meta)
    stack = [path]
    count = 0
    while stack:
        folder = stack.pop()
        with os.scandir(folder) as entries:
            for entry in entries:
                count += 1
                if count > max_entries:
                    raise ValueError('cache inspection limit exceeded; use native cleanup')
                child = entry.stat(follow_symlinks=False)
                if linked(child) or child.st_dev != meta.st_dev or entry.name.casefold() in ('.git', '.hg', '.svn'):
                    raise ValueError('cache contains link, mount or repository marker')
                if stat.S_ISDIR(child.st_mode):
                    stack.append(entry.path)
                elif not stat.S_ISREG(child.st_mode):
                    raise ValueError('cache contains special file')
    if fingerprint(os.lstat(path)) != identity:
        raise ValueError('cache changed during inspection')
    return identity


def approved_candidates(paths, home, protected=()):
    """Snapshot allowed candidates; bad input is excluded, never auto-corrected."""
    result = {}
    for path in paths:
        try:
            result[normalized(path)] = inspect_candidate(path, home, protected)
        except (OSError, ValueError, TypeError):
            continue
    return result


def preflight(paths, approved, home, protected=()):
    """Validate the entire request before any filesystem mutation."""
    if not isinstance(paths, list) or not paths or len(paths) > 50:
        raise ValueError('expected 1–50 paths')
    targets = []
    for path in paths:
        key = normalized(path)
        if key in targets or key not in approved:
            raise ValueError('duplicate or unauthorized path')
        if inspect_candidate(key, home, protected) != approved[key]:
            raise ValueError('cache identity changed; regenerate report')
        targets.append(key)
    return targets
