"""Build a private report, preview a sample or open the interactive local dashboard."""
import argparse
from datetime import date, datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import sys
import threading
import time
import webbrowser

from campaign_links import campaign
import daily_report as dr


def demo():
    """Fictional counts. Never read settings, a credential, real run data or a cache."""
    end = date.today()
    result = {"brand": "North Row Studio", "date": end.isoformat(), "demo": True, "warnings": [],
              "channels": dr.CHANNELS, "items": []}
    for n, (key, name, base) in enumerate((("shelf", "Shelf Slip", 110), ("loop", "Loop Notes", 62),
                                           ("field", "Field Guide", 35))):
        product = {"id": key, "enabled": True, "publicUrl": "https://" + key + ".example/"}
        rows, plans, activity = [], {}, []
        item = {"name": name, "key": key, "host": key + ".example", "source": "Sample", "users": {},
                "campaigns": plans, "daily": rows, "placements": activity, "limited": False, "error": "",
                "first": (end - timedelta(days=179)).isoformat(), "end": str(end)}
        for age in range(179, -1, -1):
            day = str(end - timedelta(days=age))
            total = base - age * base // 390 + ((age * 19 + n * 13) % 34)
            if age == 0:
                total //= 2
            rows.append(dict(date=day, sessions=total, engaged=total*6//10, views=total*3,
                             requests=total*17, registrations=total//18, activations=total//24,
                             signups=total//21))
            if age % 9 == n*3 and age < 91:
                record = campaign({"products": [product]}, key, day)
                code = record["campaignId"]
                planned = age == 0
                posted = {} if planned else {c: day for c in dr.CHANNELS[::2]}
                plans[code] = {"date": day, "checked": True, "links": record["links"], "posted": posted}
                for j, channel in enumerate(posted):
                    for delay in range(min(age + 1, 7)):
                        hits = max(0, (base//8 + j*3 + (age % 5))//(delay + 1))
                        activity.append(dict(date=str(end-timedelta(days=age-delay)), campaign=code,
                                             placement=channel, sessions=hits, engaged=hits*2//3,
                                             signups=hits//12, registrations=hits//14,
                                             activations=hits//19))
        for period in (7, 30, 90):
            total = sum(r["sessions"] for r in rows[-period:])
            item["users"][str(period)] = {"active": total*3//5, "new": total//4}
        result["items"].append(item)
    return result


def html(data, token=""):
    template = (dr.HERE/"dashboard.html").read_text(encoding="utf-8")
    payload = json.dumps(data, ensure_ascii=True, separators=(",", ":"))
    payload = payload.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return template.replace("__LOCAL_TOKEN__", token).replace("__REPORT_JSON__", payload)


def build(settings):
    data = dr.report(settings)
    path = dr.LOCAL/"dashboard.html"
    dr.save_file(path, html(data))
    return path, data


def morning(settings, checked):
    options = settings.get("dashboard", {})
    if checked and options.get("syncOnMorningCheck") is True and dr.sync(settings):
        print("One or more GA4 reports are delayed. Last available readings retained.")
    path, _ = build(settings)
    print("Dashboard", path)


def serve(settings, port, launch=True):
    """A local UI for one user. Never serve files from the working directory."""
    build(settings)
    guard = threading.Lock()
    token = secrets.token_urlsafe(32)
    last_sync = [None]

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            return

        def reply(self, status, data, kind="application/json"):
            body = (data if isinstance(data, str) else json.dumps(data)).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", kind + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "private, no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy",
                             "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
                             "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(body)

        def local(self):
            return (self.client_address[0] == "127.0.0.1" and self.headers.get("Host") == host
                    and self.headers.get("Sec-Fetch-Site") in (None, "same-origin", "none"))

        def do_GET(self):
            if self.path != "/" or not self.local():
                return self.reply(404, {})
            try:
                with guard:
                    page = html(dr.report(dr.load(dr.LOCAL/"settings.json")), token)
            except (KeyError, ValueError, OSError, TypeError):
                return self.reply(409, {"error": "Check settings and local CSV files."})
            self.reply(200, page, "text/html")

        def do_POST(self):
            if (self.path not in ("/data", "/sync", "/mark") or not self.local()
                    or self.headers.get("Origin") != origin
                    or self.headers.get("Content-Type") != "application/json"
                    or not secrets.compare_digest(self.headers.get("X-Local-Token", ""), token)):
                return self.reply(403, {})
            try:
                size = int(self.headers.get("Content-Length", "-1"))
                if not 0 < size <= 1024 or self.headers.get("Transfer-Encoding"):
                    return self.reply(400, {})
                request = json.loads(self.rfile.read(size))
                if not isinstance(request, dict):
                    raise ValueError("Invalid input")
                with guard:
                    cfg = dr.load(dr.LOCAL/"settings.json")
                    auto = cfg.get("dashboard", {}).get("syncWhileOpen") is True
                    due = last_sync[0] is None or time.monotonic() - last_sync[0] >= 1800
                    if self.path == "/sync" or (self.path == "/data" and auto and due):
                        dr.sync(cfg)
                        last_sync[0] = time.monotonic()
                    if self.path == "/mark":
                        dr.mark(cfg, request["product"], request["campaign"],
                                request["placement"], request["date"])
                    if self.path == "/data" and not (auto and due):
                        data = dr.report(cfg)
                    else:
                        _, data = build(cfg)
            except (KeyError, ValueError, OSError, IndexError, TypeError):
                return self.reply(409, {"error": "Check the date, campaign, local files and settings."})
            self.reply(200, data)

    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        host = "127.0.0.1:" + str(server.server_port)
        origin = "http://" + host
        print("Open", origin + "/", "on this computer. Press Ctrl+C to stop.", flush=True)
        if launch:
            webbrowser.open(origin + "/")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for action in ("demo", "build", "sync"):
        sub.add_parser(action)
    local = sub.add_parser("serve")
    local.add_argument("--port", type=int, default=8791)
    local.add_argument("--no-open", action="store_true")
    confirm = sub.add_parser("record", help="Record a post you made. This never sends anything.")
    confirm.add_argument("product")
    confirm.add_argument("campaign")
    confirm.add_argument("placement", choices=dr.CHANNELS)
    confirm.add_argument("day", help="Publication date YYYY-MM-DD, or clear")
    args = parser.parse_args()
    try:
        if args.command == "demo":
            path = dr.LOCAL/"demo.html"
            dr.save_file(path, html(demo()))
            print(path)
            return 0
        cfg = dr.load(dr.LOCAL/"settings.json")
        if args.command == "serve":
            serve(cfg, args.port, not args.no_open)
            return 0
        if args.command == "record":
            dr.mark(cfg, args.product, args.campaign, args.placement,
                    None if args.day == "clear" else args.day)
        failed = dr.sync(cfg) if args.command == "sync" else 0
        path, data = build(cfg)
        print(path, len(data["items"]), "properties")
        if failed:
            print(failed, "refresh failures. Check the source panel.")
            return 1
    except (OSError, ValueError, KeyError, TypeError, OverflowError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    os.umask(0o077)
    sys.exit(main())
