#!/usr/bin/env python3
"""Gentle Linux.do topic browser using Chrome DevTools Protocol.

This script opens a visible Chrome window, waits until linux.do is logged in,
then keeps reading unvisited topics for the current account. It uses only
Python's standard library.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import random
import re
import socket
import sqlite3
import struct
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(line_buffering=True)
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(line_buffering=True)


GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
DEFAULT_URL = "https://linux.do/"


def find_chrome(explicit: str | None = None) -> str:
    candidates = []
    if explicit:
        candidates.append(explicit)

    env_path = os.environ.get("CHROME_PATH")
    if env_path:
        candidates.append(env_path)

    local_app = os.environ.get("LOCALAPPDATA", "")
    program_files = os.environ.get("PROGRAMFILES", r"C:\Program Files")
    program_files_x86 = os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")
    candidates.extend(
        [
            rf"{program_files}\Google\Chrome\Application\chrome.exe",
            rf"{program_files_x86}\Google\Chrome\Application\chrome.exe",
            rf"{local_app}\Google\Chrome\Application\chrome.exe",
            rf"{program_files}\Microsoft\Edge\Application\msedge.exe",
            rf"{program_files_x86}\Microsoft\Edge\Application\msedge.exe",
        ]
    )

    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return candidate

    raise FileNotFoundError("Could not find Chrome. Pass --chrome-path C:\\path\\to\\chrome.exe")


def port_is_open(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.25)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def choose_port(start: int) -> int:
    for port in range(start, start + 80):
        if not port_is_open(port):
            return port
    raise RuntimeError("No free local debugging port found")


def http_json(url: str, timeout: float = 3.0) -> object:
    with urllib.request.urlopen(url, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def wait_for_cdp(port: int, timeout: float = 12.0) -> None:
    deadline = time.time() + timeout
    last_error = None
    while time.time() < deadline:
        try:
            http_json(f"http://127.0.0.1:{port}/json/version", timeout=1.0)
            return
        except Exception as error:  # noqa: BLE001 - surface final connection error below.
            last_error = error
            time.sleep(0.25)
    raise TimeoutError(f"Chrome DevTools did not start on port {port}: {last_error}")


def launch_chrome(chrome_path: str, port: int, profile_dir: Path, url: str) -> subprocess.Popen:
    profile_dir.mkdir(parents=True, exist_ok=True)
    args = [
        chrome_path,
        f"--remote-debugging-port={port}",
        f"--user-data-dir={profile_dir}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-background-networking",
        url,
    ]
    return subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class CdpSocket:
    def __init__(self, websocket_url: str) -> None:
        if not websocket_url.startswith("ws://"):
            raise ValueError(f"Unsupported websocket URL: {websocket_url}")

        without_scheme = websocket_url[5:]
        host_port, path = without_scheme.split("/", 1)
        host, port_text = host_port.rsplit(":", 1)
        self.host = host
        self.port = int(port_text)
        self.path = "/" + path
        self.sock = socket.create_connection((self.host, self.port), timeout=5)
        self.sock.settimeout(15)
        self.next_id = 1
        self._handshake()

    def _handshake(self) -> None:
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        request = (
            f"GET {self.path} HTTP/1.1\r\n"
            f"Host: {self.host}:{self.port}\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            "Sec-WebSocket-Version: 13\r\n"
            "\r\n"
        )
        self.sock.sendall(request.encode("ascii"))
        response = self.sock.recv(4096).decode("latin1", errors="replace")
        expected = base64.b64encode(hashlib.sha1((key + GUID).encode("ascii")).digest()).decode("ascii")
        if " 101 " not in response or expected not in response:
            raise ConnectionError(f"WebSocket handshake failed: {response[:240]}")

    def close(self) -> None:
        try:
            self.sock.close()
        except OSError:
            pass

    def _send_frame(self, payload: bytes) -> None:
        first = 0x81
        length = len(payload)
        mask_bit = 0x80
        if length < 126:
            header = bytes([first, mask_bit | length])
        elif length < 65536:
            header = bytes([first, mask_bit | 126]) + struct.pack("!H", length)
        else:
            header = bytes([first, mask_bit | 127]) + struct.pack("!Q", length)

        mask = os.urandom(4)
        masked = bytes(byte ^ mask[index % 4] for index, byte in enumerate(payload))
        self.sock.sendall(header + mask + masked)

    def _recv_exact(self, size: int) -> bytes:
        chunks = []
        remaining = size
        while remaining:
            chunk = self.sock.recv(remaining)
            if not chunk:
                raise ConnectionError("WebSocket closed")
            chunks.append(chunk)
            remaining -= len(chunk)
        return b"".join(chunks)

    def _recv_frame(self) -> str | None:
        header = self._recv_exact(2)
        opcode = header[0] & 0x0F
        masked = bool(header[1] & 0x80)
        length = header[1] & 0x7F
        if length == 126:
            length = struct.unpack("!H", self._recv_exact(2))[0]
        elif length == 127:
            length = struct.unpack("!Q", self._recv_exact(8))[0]

        mask = self._recv_exact(4) if masked else b""
        payload = self._recv_exact(length) if length else b""
        if masked:
            payload = bytes(byte ^ mask[index % 4] for index, byte in enumerate(payload))

        if opcode == 0x8:
            raise ConnectionError("WebSocket close frame received")
        if opcode == 0x9:
            self._send_pong(payload)
            return None
        if opcode != 0x1:
            return None
        return payload.decode("utf-8")

    def _send_pong(self, payload: bytes) -> None:
        first = 0x8A
        mask = os.urandom(4)
        masked = bytes(byte ^ mask[index % 4] for index, byte in enumerate(payload))
        self.sock.sendall(bytes([first, 0x80 | len(payload)]) + mask + masked)

    def command(self, method: str, params: dict | None = None, timeout: float = 15.0) -> dict:
        command_id = self.next_id
        self.next_id += 1
        message = {"id": command_id, "method": method}
        if params is not None:
            message["params"] = params
        self._send_frame(json.dumps(message).encode("utf-8"))

        deadline = time.time() + timeout
        old_timeout = self.sock.gettimeout()
        try:
            while time.time() < deadline:
                self.sock.settimeout(max(0.25, deadline - time.time()))
                raw = self._recv_frame()
                if raw is None:
                    continue
                data = json.loads(raw)
                if data.get("id") != command_id:
                    continue
                if "error" in data:
                    raise RuntimeError(f"CDP error from {method}: {data['error']}")
                return data.get("result", {})
        finally:
            self.sock.settimeout(old_timeout)
        raise TimeoutError(f"Timed out waiting for CDP method {method}")


class Browser:
    def __init__(self, cdp: CdpSocket) -> None:
        self.cdp = cdp
        self.cdp.command("Runtime.enable")
        self.cdp.command("Page.enable")

    def eval(self, expression: str, timeout: float = 15.0, by_value: bool = True) -> object:
        result = self.cdp.command(
            "Runtime.evaluate",
            {
                "expression": expression,
                "awaitPromise": True,
                "returnByValue": by_value,
                "timeout": int(timeout * 1000),
            },
            timeout=timeout + 2,
        )
        remote = result.get("result", {})
        if "exceptionDetails" in result:
            raise RuntimeError(result["exceptionDetails"])
        return remote.get("value")

    def navigate(self, url: str) -> None:
        self.cdp.command("Page.navigate", {"url": url}, timeout=10)

    def wait_ready(self, timeout: float = 20.0) -> None:
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                ready = self.eval("document.readyState", timeout=2)
                if ready in {"interactive", "complete"}:
                    time.sleep(0.8)
                    return
            except Exception:
                pass
            time.sleep(0.35)
        raise TimeoutError("Page did not become ready")

    def current_url(self) -> str:
        return str(self.eval("location.href", timeout=2))


TOPIC_LIST_JS = r"""
(() => {
  const selectors = [
    "a.title.raw-link.raw-topic-link[href*='/t/']",
    "a.raw-topic-link[href*='/t/']",
    "tr.topic-list-item a[href*='/t/']",
    "a[href^='/t/']",
    "a[href*='linux.do/t/']"
  ];
  const seen = new Set();
  const links = [];
  function keyFor(href) {
    const url = new URL(href, location.href);
    const parts = url.pathname.split('/').filter(Boolean);
    const topicIndex = parts.indexOf('t');
    const id = topicIndex >= 0 ? (parts[topicIndex + 2] || parts[topicIndex + 1]) : "";
    return /^\d+$/.test(id) ? `topic:${id}` : `${url.origin}${url.pathname}`;
  }
  for (const selector of selectors) {
    for (const element of document.querySelectorAll(selector)) {
      const url = new URL(element.href, location.href);
      if (url.origin !== location.origin || !url.pathname.startsWith('/t/')) continue;
      url.hash = "";
      const title = element.textContent.trim().replace(/\s+/g, " ");
      const key = keyFor(url.href);
      if (seen.has(key) || title.length < 2 || /^\d+(\.\d+)?k?$/i.test(title)) continue;
      seen.add(key);
      links.push({ title, url: url.href, key });
    }
  }
  return links.slice(0, 60);
})()
"""

PAGE_METRICS_JS = r"""
(() => ({
  scrollY: Math.round(window.scrollY),
  innerHeight: Math.round(window.innerHeight),
  scrollHeight: Math.round(document.documentElement.scrollHeight || document.body.scrollHeight || 0),
  postCount: document.querySelectorAll(
    "article, .topic-post, .regular.contents, [data-post-id], .post-stream .topic-body"
  ).length,
  title: document.title,
  href: location.href
}))()
"""

LOGIN_STATUS_JS = r"""
(async () => {
  try {
    const response = await fetch("/session/current.json", { credentials: "include" });
    if (!response.ok) {
      return { loggedIn: false, status: response.status };
    }
    const data = await response.json();
    const user = data.current_user || data.user || null;
    if (!user || !user.username) {
      return { loggedIn: false, status: response.status };
    }
    return {
      loggedIn: true,
      id: user.id || null,
      username: user.username,
      name: user.name || "",
    };
  } catch (error) {
    return { loggedIn: false, error: String(error && error.message || error) };
  }
})()
"""


def load_visited(path: Path) -> set[str]:
    if not path.exists():
        return set()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return set()

    if isinstance(data, list):
        return {str(item) for item in data}
    if isinstance(data, dict) and isinstance(data.get("visited"), list):
        return {str(item) for item in data["visited"]}
    return set()

def safe_slug(value: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9_.-]+", "_", value.strip())
    return slug.strip("._") or "unknown"


def account_key(account: dict) -> str:
    username = safe_slug(str(account.get("username") or "unknown"))
    user_id = account.get("id")
    return f"{username}_{user_id}" if user_id is not None else username


def account_db_path(db_dir: Path, account: dict) -> Path:
    return db_dir / f"linuxdo_{account_key(account)}.sqlite3"


def open_account_db(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path)
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS visited_topics (
            topic_key TEXT PRIMARY KEY,
            url TEXT,
            title TEXT,
            visited_at TEXT NOT NULL
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS metadata (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
        """
    )
    connection.commit()
    return connection


def db_visited_count(connection: sqlite3.Connection) -> int:
    row = connection.execute("SELECT COUNT(*) FROM visited_topics").fetchone()
    return int(row[0] or 0)


def db_has_topic(connection: sqlite3.Connection, topic_key: str) -> bool:
    row = connection.execute("SELECT 1 FROM visited_topics WHERE topic_key = ? LIMIT 1", (topic_key,)).fetchone()
    return row is not None


def db_add_topic(connection: sqlite3.Connection, topic_key: str, url: str = "", title: str = "") -> None:
    connection.execute(
        """
        INSERT OR IGNORE INTO visited_topics (topic_key, url, title, visited_at)
        VALUES (?, ?, ?, ?)
        """,
        (topic_key, url, title, time.strftime("%Y-%m-%d %H:%M:%S")),
    )
    connection.commit()


def db_get_metadata(connection: sqlite3.Connection, key: str) -> str | None:
    row = connection.execute("SELECT value FROM metadata WHERE key = ? LIMIT 1", (key,)).fetchone()
    return None if row is None else str(row[0])


def db_set_metadata(connection: sqlite3.Connection, key: str, value: str) -> None:
    connection.execute(
        "INSERT OR REPLACE INTO metadata (key, value) VALUES (?, ?)",
        (key, value),
    )
    connection.commit()


def migrate_json_history_once(connection: sqlite3.Connection, history_path: Path) -> None:
    if db_get_metadata(connection, "json_history_migrated") == "1":
        return

    old_topics = load_visited(history_path)
    if old_topics:
        print(f"Migrating {len(old_topics)} old visited topic(s) from {history_path}")
        for topic_key in old_topics:
            db_add_topic(connection, topic_key)

    db_set_metadata(connection, "json_history_migrated", "1")


def topic_key_from_url(url: str) -> str:
    try:
        path = urllib.parse.urlparse(url).path
    except Exception:
        return url

    parts = [part for part in path.split("/") if part]
    try:
        topic_index = parts.index("t")
    except ValueError:
        return url

    candidates = parts[topic_index + 1 :]
    for part in candidates:
        if part.isdigit():
            return f"topic:{part}"
    return url


def get_login_status(browser: Browser) -> dict:
    status = browser.eval(LOGIN_STATUS_JS, timeout=8)
    return status if isinstance(status, dict) else {"loggedIn": False}


def wait_for_login(browser: Browser, args: argparse.Namespace) -> dict:
    deadline = None if args.login_wait_seconds <= 0 else time.time() + args.login_wait_seconds

    while True:
        browser.navigate(args.url)
        browser.wait_ready()
        status = get_login_status(browser)
        if status.get("loggedIn"):
            return status

        print("Not logged in to linux.do yet. Please log in in the opened Chrome window.")
        browser.navigate("https://linux.do/login")
        browser.wait_ready()

        while deadline is None or time.time() < deadline:
            time.sleep(args.login_check_interval)
            status = get_login_status(browser)
            if status.get("loggedIn"):
                return status
            print("Still waiting for linux.do login...")

        raise RuntimeError("linux.do login was not detected before the wait timeout.")


def scroll_topic_until_end(browser: Browser, args: argparse.Namespace) -> None:
    started = time.time()
    stable_bottom_hits = 0
    last_height = -1
    last_posts = -1
    step = 0

    print("  reading downward until no more comments load")
    while True:
        metrics = browser.eval(PAGE_METRICS_JS, timeout=5)
        if not isinstance(metrics, dict):
            metrics = {}

        scroll_y = int(metrics.get("scrollY") or 0)
        inner_height = int(metrics.get("innerHeight") or 0)
        scroll_height = int(metrics.get("scrollHeight") or 0)
        post_count = int(metrics.get("postCount") or 0)
        near_bottom = scroll_y + inner_height >= max(0, scroll_height - args.bottom_tolerance)
        stable_content = scroll_height == last_height and post_count == last_posts

        if near_bottom and stable_content:
            stable_bottom_hits += 1
        else:
            stable_bottom_hits = 0

        if stable_bottom_hits >= args.end_stable_checks:
            print(f"  reached end: {post_count} loaded comments/posts")
            return

        if time.time() - started > args.max_topic_seconds:
            print(f"  reached safety limit after {args.max_topic_seconds}s; moving on")
            return

        last_height = scroll_height
        last_posts = post_count
        step += 1

        if step % random.randint(7, 11) == 0 and scroll_y > 1200:
            distance = -random.randint(180, 420)
        elif near_bottom:
            distance = random.randint(120, 260)
        else:
            distance = random.randint(args.min_scroll, args.max_scroll)

        browser.eval(
            f"window.scrollBy({{ top: {distance}, behavior: 'smooth' }}); true",
            timeout=3,
        )
        time.sleep(random.uniform(args.min_pause, args.max_pause))


def run(args: argparse.Namespace) -> int:
    if args.max_stay < args.min_stay:
        raise ValueError("--max-stay must be greater than or equal to --min-stay")
    if args.max_pause < args.min_pause:
        raise ValueError("--max-pause must be greater than or equal to --min-pause")
    if args.max_scroll < args.min_scroll:
        raise ValueError("--max-scroll must be greater than or equal to --min-scroll")

    profile_dir = Path(args.profile_dir).expanduser().resolve()
    history_path = Path(args.history_file).expanduser().resolve()
    db_dir = Path(args.db_dir).expanduser().resolve()
    port = args.port

    process = None
    if args.attach:
        print(f"Attaching to Chrome DevTools on 127.0.0.1:{port}")
        wait_for_cdp(port, timeout=3)
    else:
        port = choose_port(args.port)
        chrome_path = find_chrome(args.chrome_path)
        print(f"Launching Chrome: {chrome_path}")
        print(f"Profile: {profile_dir}")
        print(f"DevTools port: {port}")
        process = launch_chrome(chrome_path, port, profile_dir, args.url)
        wait_for_cdp(port)

    targets = http_json(f"http://127.0.0.1:{port}/json/list")
    pages = [target for target in targets if target.get("type") == "page"]
    if not pages:
        raise RuntimeError("No Chrome page target found")

    page = pages[0]
    cdp = CdpSocket(page["webSocketDebuggerUrl"])
    browser = Browser(cdp)
    run_seen: set[str] = set()
    db_connection: sqlite3.Connection | None = None

    try:
        account = wait_for_login(browser, args)
        db_path = account_db_path(db_dir, account)
        db_connection = open_account_db(db_path)
        migrate_json_history_once(db_connection, history_path)
        print(
            "Logged in as "
            f"{account.get('username')} (id={account.get('id')}); "
            f"using database {db_path}"
        )
        print(f"Loaded {db_visited_count(db_connection)} visited topic(s) for this account")

        visit_index = 1
        dry_run_limit = 20 if args.dry_run and args.visits <= 0 else None
        while args.visits <= 0 or visit_index <= args.visits:
            browser.navigate(args.url)
            browser.wait_ready()
            time.sleep(random.uniform(1.0, 2.0))

            choices = []
            for list_scroll in range(args.max_list_scrolls + 1):
                topics = browser.eval(TOPIC_LIST_JS, timeout=8)
                if not isinstance(topics, list):
                    topics = []

                choices = [
                    topic
                    for topic in topics
                    if topic.get("key") not in run_seen
                    and not db_has_topic(db_connection, str(topic.get("key")))
                ]
                if choices:
                    break

                if list_scroll < args.max_list_scrolls:
                    print("No unvisited topic links visible; scrolling list for more.")
                    browser.eval("window.scrollBy({ top: 1200, behavior: 'smooth' }); true", timeout=3)
                    time.sleep(random.uniform(1.5, 3.0))

            if not choices:
                print("Stopped: no topic links available.")
                return 0

            topic = choices[0]
            topic_key = str(topic["key"])
            run_seen.add(topic_key)
            total_label = "unlimited" if args.visits <= 0 else str(args.visits)
            print(f"[{visit_index}/{total_label}] {topic['title']}")
            print(f"  {topic['url']}")

            if args.dry_run:
                visit_index += 1
                if dry_run_limit is not None and visit_index > dry_run_limit:
                    print("Dry-run limit reached.")
                    return 0
                continue

            browser.navigate(str(topic["url"]))
            browser.wait_ready()
            time.sleep(random.uniform(1.0, 2.4))
            scroll_topic_until_end(browser, args)
            db_add_topic(db_connection, topic_key, str(topic["url"]), str(topic["title"]))
            canonical_key = topic_key_from_url(str(topic["url"]))
            if canonical_key != topic_key:
                db_add_topic(db_connection, canonical_key, str(topic["url"]), str(topic["title"]))
            visit_index += 1

        print("Done.")
        return 0
    except KeyboardInterrupt:
        print("\nStopped by user.")
        return 130
    finally:
        if db_connection is not None:
            db_connection.close()
        cdp.close()
        if process and args.close_when_done:
            process.terminate()


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Gently browse linux.do latest topics in a visible Chrome window.")
    parser.add_argument("--url", default=DEFAULT_URL, help=f"Topic list URL. Default: {DEFAULT_URL}")
    parser.add_argument("--visits", type=int, default=0, help="Maximum number of topics to open. Use 0 for unlimited.")
    parser.add_argument("--min-stay", type=int, default=20, help="Deprecated; kept for older command lines.")
    parser.add_argument("--max-stay", type=int, default=45, help="Deprecated; kept for older command lines.")
    parser.add_argument(
        "--port",
        type=int,
        default=9222,
        help="Starting port for launched Chrome, or exact DevTools port when --attach is used.",
    )
    parser.add_argument(
        "--profile-dir",
        default=str(Path(__file__).with_name(".chrome-profile")),
        help="Chrome user-data directory used by this script.",
    )
    parser.add_argument(
        "--history-file",
        default=str(Path(__file__).with_name(".visited_topics.json")),
        help="Legacy JSON history file to migrate into the account database.",
    )
    parser.add_argument(
        "--db-dir",
        default=str(Path(__file__).with_name("account_databases")),
        help="Directory for per-account SQLite databases.",
    )
    parser.add_argument("--min-scroll", type=int, default=420, help="Minimum downward scroll distance per step.")
    parser.add_argument("--max-scroll", type=int, default=900, help="Maximum downward scroll distance per step.")
    parser.add_argument("--min-pause", type=float, default=2.4, help="Minimum pause between scrolls, in seconds.")
    parser.add_argument("--max-pause", type=float, default=6.5, help="Maximum pause between scrolls, in seconds.")
    parser.add_argument(
        "--end-stable-checks",
        type=int,
        default=3,
        help="Bottom checks with unchanged page height/comment count before moving to the next topic.",
    )
    parser.add_argument(
        "--bottom-tolerance",
        type=int,
        default=220,
        help="Pixels from page bottom treated as the bottom.",
    )
    parser.add_argument(
        "--max-topic-seconds",
        type=int,
        default=900,
        help="Safety limit per topic so very long threads cannot run forever.",
    )
    parser.add_argument(
        "--max-list-scrolls",
        type=int,
        default=8,
        help="How many times to scroll the topic list when visible topics were already visited.",
    )
    parser.add_argument("--chrome-path", default=None, help="Explicit path to chrome.exe or msedge.exe.")
    parser.add_argument(
        "--attach",
        action="store_true",
        help="Attach to an already running Chrome DevTools endpoint at --port instead of launching Chrome.",
    )
    parser.add_argument("--dry-run", action="store_true", help="Print selected topics without opening them.")
    parser.add_argument("--close-when-done", action="store_true", help="Close launched Chrome after finishing.")
    parser.add_argument(
        "--login-wait-seconds",
        type=int,
        default=0,
        help="Seconds to wait for linux.do login. Use 0 to wait forever.",
    )
    parser.add_argument(
        "--login-check-interval",
        type=float,
        default=5.0,
        help="Seconds between login checks while waiting.",
    )
    return parser.parse_args(argv)


if __name__ == "__main__":
    raise SystemExit(run(parse_args(sys.argv[1:])))
