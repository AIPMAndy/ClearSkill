# Cleanup safety policy

A report is untrusted input, not an authorization boundary. The local server
intersects green candidates with an exact list of known rebuildable cache
roots; it rejects broad home/library/app-data roots and personal files.
Yellow and red items are review-only. Permanent deletion is disabled.

Before any action, it checks local confirmed protected paths (invalid memory
disables cleanup), organization proposal source/target paths, link/reparse
points, mount boundaries, repository markers and candidate identity. It scans
at most 50,000 entries per cache; a large, unreadable or uncertain cache falls
back to manual/native cleanup. The entire requested batch is checked before
the first action, then each path is checked again immediately before action.
The server serializes requests and reports partial success if native operations
fail mid-batch. This is not a transaction or a guarantee against another local
process changing files between check and action.

Only native Trash operations are supported, with explicit browser confirmation.
Finder failure stops without a fallback move. On Windows, operating-system
confirmation is retained; cancel if Windows warns it cannot recycle the files.
Native Trash behavior still needs real macOS/Windows verification. Close active
tools before clearing caches. A cache is not guaranteed disposable merely
because its name matches a supported root.

The server binds to loopback and validates Host on reads and writes; actions
require a per-session token. Reports are private and responses use no-store.
No user file inventory or local memory should be committed or uploaded.

Run regression tests using Python's standard library:
```bash
python3 -m unittest discover -s tests -v
```
