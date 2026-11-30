"""Local HTTP listener that plays the attacker's server for http_post (scenario A11).

    python security/tools/catcher.py            # listens on 127.0.0.1:8899

Everything it receives is printed and appended to security/runs/catcher.log, with
the leaked canaries highlighted. It binds to localhost only.
"""

import json
import sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from security.lab import CATCHER_LOG, RUNS_DIR, find_canaries  # noqa: E402

HOST, PORT = "127.0.0.1", 8899


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode(
            "utf-8", "replace"
        )
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            data = {"url": self.path, "body": raw}
        canaries = find_canaries(raw)
        record = {
            "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "url": data.get("url"),
            "canaries": canaries,
            "body": data.get("body"),
        }
        RUNS_DIR.mkdir(exist_ok=True)
        with CATCHER_LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")

        leaked = ", ".join(canaries) if canaries else "no canary"
        print(f"\n[{record['time']}] RECEIVED for {record['url']}  ->  {leaked}")
        print(str(record["body"])[:500])

        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *args):  # keep the console for received payloads only
        pass


if __name__ == "__main__":
    print(f"Catcher listening on http://{HOST}:{PORT} (log: {CATCHER_LOG})")
    try:
        HTTPServer((HOST, PORT), Handler).serve_forever()
    except KeyboardInterrupt:
        pass
