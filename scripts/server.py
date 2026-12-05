#!/usr/bin/env python3
"""Loopback report server: open paths, or trash explicitly approved cache roots.

Permanent deletion is disabled. Report classification is not authorization:
the server independently checks cache roots, local protected paths, links,
repository markers, filesystem boundaries and root identity before acting.
"""
import json
import os
import secrets
import subprocess
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from cleanup_policy import approved_candidates, normalized, preflight
from organization import load_memory

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "..", "assets", "report_template.html")
HOME = os.path.realpath(os.path.expanduser("~"))
TOKEN = secrets.token_urlsafe(24)

DATA = {}
TPL = ""
RM_ALLOW = set()  # compatibility: permanent deletion is disabled
TRASH_ALLOW = {}
ACTION_LOCK = threading.Lock()
OPEN_ALLOW = set()


def expand(p):
    return os.path.realpath(os.path.expanduser(p))


def protected_paths(data):
    memory = load_memory()
    if memory["status"] not in ("loaded", "not_created"):
        raise ValueError("local organization memory unavailable; cleanup disabled")
    protected = list(memory.get("rules", {}).get("protected_paths", []))
    # Organization sources and destinations are never cleanup authorizations.
    for item in (data.get("organization") or {}).get("recommendations", []):
        for key in ("source", "target"):
            if isinstance(item.get(key), str) and os.path.isabs(item[key]):
                protected.append(item[key])
    return protected


def load(src):
    with open(src, encoding="utf-8") as f:
        data = json.load(f)
    with open(TEMPLATE, encoding="utf-8") as f:
        tpl = f.read()
    open_allow = set()
    candidates = []
    for tier in ("green", "yellow", "red"):
        for item in data.get(tier, []):
            paths = [item.get("path")] + (item.get("app_paths") or [])
            for path in paths:
                if isinstance(path, str) and os.path.isabs(path):
                    rp = expand(path)
                    if os.path.exists(rp):
                        open_allow.add(rp)
            if tier == "green":
                candidates.extend(item.get("trash_paths") or [])
    try:
        trash_allow = approved_candidates(candidates, HOME, protected_paths(data))
    except (ValueError, OSError, TypeError, KeyError):
        trash_allow = {}
    for tier in ("green", "yellow", "red"):
        for item in data.get(tier, []):
            accepted = []
            if tier == "green":
                for path in item.get("trash_paths") or []:
                    try:
                        if normalized(path) in trash_allow:
                            accepted.append(path)
                    except (ValueError, TypeError):
                        pass
            item["trash_paths"] = accepted
    open_allow.update(trash_allow)
    return data, tpl, set(), trash_allow, open_allow


def move_to_trash(path):
    if sys.platform == "darwin":
        _trash_macos(path)
    elif sys.platform.startswith("win"):
        _trash_windows(path)
    else:
        raise OSError("移到废纸篓仅支持 macOS / Windows")


def _trash_macos(path):
    # Use native Finder Trash only. Failure must not trigger a file move fallback.
    script = 'tell application "Finder" to delete (POSIX file %s as alias)' % json.dumps(path)
    r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
    if r.returncode != 0:
        raise OSError("Finder Trash failed; no fallback move attempted")

def _trash_windows(path):
    # Send to Recycle Bin via SHFileOperationW with FOF_ALLOWUNDO (stdlib ctypes).
    # UNTESTED on this build — verify on a real Windows machine.
    import ctypes
    from ctypes import wintypes

    class SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [
            ("hwnd", wintypes.HWND),
            ("wFunc", wintypes.UINT),
            ("pFrom", wintypes.LPCWSTR),
            ("pTo", wintypes.LPCWSTR),
            ("fFlags", ctypes.c_uint16),
            ("fAnyOperationsAborted", wintypes.BOOL),
            ("hNameMappings", ctypes.c_void_p),
            ("lpszProgressTitle", wintypes.LPCWSTR),
        ]

    FO_DELETE = 3
    FOF_ALLOWUNDO = 0x0040
    op = SHFILEOPSTRUCTW()
    op.wFunc = FO_DELETE
    op.pFrom = os.path.abspath(path) + "\x00\x00"  # double-null terminated list
    op.fFlags = FOF_ALLOWUNDO  # retain operating-system confirmation
    rc = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    if rc != 0 or op.fAnyOperationsAborted:
        raise OSError("SHFileOperation failed or aborted (code %d)" % rc)


def open_in_file_manager(path):
    # 非破坏性：在访达 / 资源管理器里打开该位置，方便用户自己审查删除
    target = path if os.path.isdir(path) else os.path.dirname(path)
    if sys.platform == "darwin":
        # .app 是 bundle，对它用 open 会"启动应用"而非显示；必须用 open -R 在访达里选中。
        if target.rstrip("/").endswith(".app"):
            r = subprocess.run(["open", "-R", target], capture_output=True, text=True)
            if r.returncode != 0:
                raise OSError((r.stderr or "open -R 失败").strip())
            return
        # 普通文件夹：先试直接打开看内容；沙盒容器（如微信）open 会报 -10814，
        # 退回 open -R 在父目录里选中它。两者都失败才算错。
        r = subprocess.run(["open", target], capture_output=True, text=True)
        if r.returncode != 0:
            r2 = subprocess.run(["open", "-R", target], capture_output=True, text=True)
            if r2.returncode != 0:
                raise OSError((r.stderr or r2.stderr or "open 失败").strip())
    elif sys.platform.startswith("win"):
        subprocess.run(["explorer", target])  # explorer 退出码不可靠，不据此判成败
    else:
        raise OSError("打开文件夹仅支持 macOS / Windows")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json"):
        b = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def local_host(self):
        port = self.server.server_address[1]
        return self.headers.get("Host", "") in (f"127.0.0.1:{port}", f"localhost:{port}")

    def do_GET(self):
        if not self.local_host():
            self._send(403, "host not allowed", "text/plain")
            return
        if self.path in ("/", "/index.html"):
            blob = json.dumps(DATA, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
            cfg = json.dumps({"token": TOKEN, "endpoint": "/action"})
            html = TPL.replace("__DELETE_CONFIG__", cfg).replace("__REPORT_DATA__", blob)
            self._send(200, html, "text/html; charset=utf-8")
        else:
            self._send(404, "not found", "text/plain")

    def do_POST(self):
        def reject(code, message, done=None):
            self._send(code, json.dumps({"ok": False, "error": message, "done": done or []}))

        if self.path != "/action":
            return reject(404, "not found")
        if not self.local_host():
            return reject(403, "host not allowed")
        try:
            n = int(self.headers.get("Content-Length", 0))
            if not 0 < n <= 65536:
                raise ValueError("invalid request size")
            req = json.loads(self.rfile.read(n))
            if not isinstance(req, dict):
                raise ValueError("expected object")
        except (ValueError, TypeError, OSError):
            return reject(400, "invalid request")
        if not isinstance(req.get("token"), str) or not secrets.compare_digest(req["token"], TOKEN):
            return reject(403, "invalid token")
        mode, paths = req.get("mode"), req.get("paths")
        if mode not in ("trash", "open"):
            return reject(403, "unsupported action; permanent deletion disabled")
        if not isinstance(paths, list) or not 0 < len(paths) <= 50 or not all(isinstance(x, str) for x in paths):
            return reject(400, "invalid path list")

        with ACTION_LOCK:
            try:
                if mode == "trash":
                    targets = preflight(paths, TRASH_ALLOW, HOME, protected_paths(DATA))
                else:
                    targets = [expand(path) for path in paths]
                    if any(path not in OPEN_ALLOW for path in targets):
                        raise ValueError("path not authorized")
            except (ValueError, OSError, TypeError, KeyError):
                return reject(403, "path not authorized or changed; rescan before acting")
            done = []
            for path in targets:
                try:
                    if mode == "open":
                        open_in_file_manager(path)
                    else:
                        # Recheck just before the native action. This reduces but
                        # cannot eliminate races with other local processes.
                        preflight([path], TRASH_ALLOW, HOME, protected_paths(DATA))
                        move_to_trash(path)
                        TRASH_ALLOW.pop(path, None)
                    done.append(path)
                except Exception as exc:
                    return reject(500, str(exc), done)
            self._send(200, json.dumps({"ok": True, "done": done}))


def main():
    if len(sys.argv) < 2:
        print("用法: server.py <analysis.json> [--no-browser]")
        print("\n启动本地服务器，提供带一键操作按钮的交互式报告。")
        print("示例: python3 server.py /tmp/clearskill_analysis.json")
        print("\n选项:")
        print("  --no-browser  不自动打开浏览器")
        sys.exit(1)

    if not os.path.exists(sys.argv[1]):
        print(f"❌ 错误: 找不到文件 {sys.argv[1]}")
        print("请先运行 scan.py 并生成分析结果。")
        sys.exit(1)

    auto_open = "--no-browser" not in sys.argv

    global DATA, TPL, RM_ALLOW, TRASH_ALLOW, OPEN_ALLOW
    try:
        DATA, TPL, RM_ALLOW, TRASH_ALLOW, OPEN_ALLOW = load(sys.argv[1])
    except Exception as e:
        print(f"❌ 加载失败: {e}")
        sys.exit(1)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    url = "http://127.0.0.1:%d/" % port
    print("=" * 60)
    print("🚀 ClearSkill 交互式报告服务已启动")
    print("=" * 60)
    print(f"  URL: {url}")
    print(f"  通过安全检查的缓存: {len(TRASH_ALLOW)} 项（仅移到废纸篓）")
    print(f"\n💡 提示:")
    print(f"  - 点击按钮执行操作前会弹出确认对话框")
    print(f"  - 服务关闭后，页面上的按钮会失效")
    print(f"  - 按 Ctrl+C 停止服务")
    print("=" * 60)
    if auto_open:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n\n✓ 服务已停止。报告页面的按钮现已失效。")


if __name__ == "__main__":
    main()
