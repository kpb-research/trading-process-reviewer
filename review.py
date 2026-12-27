"""Local review desk and offline replay. Python 3.12 standard library."""
import argparse
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import secrets
import sys
from urllib.parse import parse_qsl

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from desk import Desk, TERMS, CHOICE, decode, fields, open_file, packed, require
from p5lab.matching import Fault
from pages import page
from timeline import Timeline

REJECT = (Fault, ValueError, OSError, KeyError, TypeError, AttributeError,
          IndexError, OverflowError, RecursionError)


class Run:
    """Single active exercise. Only a successful transition rotates the form key."""
    def __init__(self, desk=None):
        self.desk = Desk() if desk is None else desk
        self.custom = isinstance(self.desk, Timeline)
        self.cases = list(self.desk.plans())
        self.restart(self.cases[0])

    def restart(self, case):
        request = self.desk.template(case)
        plan = {k: request[k] for k in ("case", "source", "terms")}
        view = self.desk.plan(plan)
        self.case, self.plan, self.view = case, plan, view
        self.pending = self.locked = self.result = None
        self.step = 1
        self.key = secrets.token_hex(24)

    def post(self, form):
        require(form["key"] == self.key, "STALE")
        cmd = form["cmd"]
        if cmd == "restart":
            fields(form, ("key", "cmd", "case"))
            self.restart(form["case"])
            return
        if cmd == "intent" and self.step == 1:
            fields(form, ("key", "cmd", *TERMS, *CHOICE))
            require(all(form[k].isascii() and form[k].isdigit() for k in TERMS))
            terms = {k: int(form[k]) for k in TERMS}
            choice = {k: form[k] for k in CHOICE}
            choice["basis"] = [form["basis"]]
            pending = self.desk.intent(dict(self.plan, terms=terms), choice)
            self.pending, self.plan, self.view = pending, pending["plan"], pending["view"]
        elif cmd == "decision" and self.step == 2:
            fields(form, ("key", "cmd", *CHOICE, "risk_call"))
            choice = {k: form[k] for k in (*CHOICE, "risk_call")}
            choice["basis"] = [form["basis"]]
            self.locked = self.desk.lock(self.pending, choice)
        elif cmd == "reveal" and self.step == 3:
            fields(form, ("key", "cmd"))
            self.result = self.desk.reveal(self.locked)
        elif cmd == "entry" and self.custom and self.step == 3:
            fields(form, ("key", "cmd"))
            return packed(self.locked)
        elif cmd == "download" and self.step == 4:
            fields(form, ("key", "cmd"))
            return packed(self.result)
        else:
            raise ValueError()
        self.step += 1
        self.key = secrets.token_hex(24)


class Handler(BaseHTTPRequestHandler):
    server_version = "Review"
    sys_version = ""

    def log_message(self, *args):
        pass

    def send(self, data, status=200, mime="text/html; charset=utf-8"):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "same-origin")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'self'; "
                         "form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
        if status == 303:
            self.send_header("Location", "/")
        if mime == "application/json":
            filename = "entry.json" if self.server.run.step == 3 else "review.json"
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.headers.get("Host") != self.server.authority:
            return self.send(b"Local only", 403)
        if self.path == "/":
            return self.send(page(self.server.run).encode())
        if self.path == "/style.css":
            return self.send((ROOT / "style.css").read_bytes(), mime="text/css")
        if self.path == "/favicon.ico":
            return self.send(b"", 204)
        self.send(b"Unavailable", 404)

    def do_POST(self):
        try:
            host = self.server.authority
            require(self.path == "/" and self.headers.get("Host") == host)
            require(self.headers.get("Origin") == "http://" + host)
            require(self.headers.get_content_type() == "application/x-www-form-urlencoded")
            n = int(self.headers["Content-Length"])
            require(0 < n <= 8192)
            pairs = parse_qsl(self.rfile.read(n).decode(), strict_parsing=True,
                              keep_blank_values=True, max_num_fields=16, errors="strict")
            require(len(dict(pairs)) == len(pairs))
            data = self.server.run.post(dict(pairs))
        except REJECT:
            hint = (b'For a custom episode, check each source file required so far. '
                    if self.server.run.custom else b'')
            return self.send(b'<h1>Review paused</h1>Invalid entry or stale evidence. '
                             b'Check the fields and use the current step. ' + hint +
                             b'<a href="/">Return to review</a>', 409)
        if data is not None:
            return self.send(data, mime="application/json")
        self.send(b"", 303)


def serve(desk):
    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        server.authority = "127.0.0.1:" + str(server.server_port)
        server.run = Run(desk)
        print("http://" + server.authority + "/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("serve", help="start a one-person loopback session")
    sub.add_parser("run", help="run a packaged request or advance one custom stage").add_argument("input", type=Path)
    sub.add_parser("replay", help="verify a saved canonical stage").add_argument("input", type=Path)
    draft = sub.add_parser("draft", help="create a linked synthetic input or editable request")
    draft.add_argument("kind", choices=("context", "close", "request"))
    for command in sub.choices.values():
        command.add_argument("--source", type=Path, required=command is draft, metavar="DIR",
                             help="use one local synthetic timeline instead of packaged cases")
    args = parser.parse_args()
    try:
        desk = Timeline(args.source) if args.source is not None else Desk()
        if args.command == "serve":
            serve(desk)
            return
        if args.command == "draft":
            result = desk.draft(args.kind)
        else:
            raw = open_file(args.input)
            if args.command == "replay":
                result = desk.replay(raw)
            elif args.source is not None:
                result = desk.advance(decode(raw))
            else:
                result = desk.reveal(desk.prepare(decode(raw)))
        sys.stdout.buffer.write(packed(result))
    except REJECT:
        parser.exit(1, "Refused. Check fields, stage order, source version and record integrity.\n")


if __name__ == "__main__":
    main()
