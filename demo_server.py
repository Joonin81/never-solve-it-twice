"""Serve the local ContextCon prototype and proxy its Meko operations."""

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
from threading import Lock
from uuid import uuid4

from meko_memory_smoke import MekoClient, READER, WRITER, parse_meko_target
from meko_support_triage import (
    DEFAULT_CATALOG,
    DEFAULT_KB_DOC,
    fact_object,
    load_catalog,
    nonempty_text,
    save_fix,
    seed,
    ticket_facts,
    triage_ticket,
    unique_object,
)


ROOT = Path(__file__).resolve().parent
STATIC = {
    "/": ("index.html", "text/html"),
    "/index.html": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
}
PRESET_LABELS = {
    "scheduled_export_recurrence": "Export recurrence",
    "wrong_timezone_in_both_exports": "Different export failure",
    "manual_export_unchecked": "Incomplete export evidence",
    "slack_owner_missing": "Missing Slack assignee",
    "slack_delivery_missing": "Slack delivery failure",
}


def load_presets():
    cases = json.loads((ROOT / "triage-demo-cases.json").read_text(encoding="utf-8"))
    return [
        {
            "id": case["case"],
            "label": PRESET_LABELS[case["case"]],
            "subject": case["ticket"]["subject"],
            "message": case["ticket"]["message"],
        }
        for case in cases
    ]


class DemoServer(ThreadingHTTPServer):
    def __init__(self, port, origin, datapack, token):
        self.meko_target = parse_meko_target(origin)
        self.datapack = datapack
        self.token = token
        self.catalog = load_catalog(DEFAULT_CATALOG)
        self.presets = load_presets()
        self.seed_lock = Lock()
        super().__init__(("127.0.0.1", port), DemoHandler)

    def meko_call(self, operation):
        timeout = 20 if self.meko_target["mode"] == "cloud" else 5
        client = MekoClient(self.meko_target, self.token, timeout=timeout)
        try:
            datapack_id = client.resolve_datapack_id(self.datapack)
            return operation(client, datapack_id)
        finally:
            client.close()

    def review(self, ticket):
        def _op(client, datapack_id):
            result = triage_ticket(client, datapack_id, ticket, agent_id=READER)
            trace = result.get("trace", {})
            meko_trace = client.get_message_trace(
                datapack_id, trace.get("conversation_id"), trace.get("message_id"),
            )
            if meko_trace:
                trace["meko_trace"] = meko_trace
            return result

        return self.meko_call(_op)

    def resolve(self, payload):
        extracted = ticket_facts({"subject": payload["subject"], "message": payload["message"]})
        required_facts = payload.get("required_facts") or extracted["facts"]
        if not required_facts:
            required_facts = {"ticket_resolved": True}
        fix = {
            "fix_id": payload.get("fix_id") or f"FIX-{uuid4().hex[:6].upper()}",
            "symptoms": payload["subject"].strip(),
            "cause": payload["cause"].strip(),
            "resolution": payload["resolution"].strip(),
            "required_facts": required_facts,
            "saved_by_agent": WRITER,
            "approver": payload.get("approver", "pending-human-approval").strip(),
        }
        return self.meko_call(lambda client, datapack_id: save_fix(
            client, datapack_id, fix, agent_id=WRITER, promote=False,
        ))

    def approve(self, payload):
        memory_ids = payload["memory_ids"]
        approver = payload["approver"].strip()

        def _op(client, datapack_id):
            res, latency_ms = client.promote_memories(
                datapack_id, memory_ids, WRITER, f"approve-{uuid4().hex[:8]}",
            )
            return {
                "promoted": True,
                "memory_ids": memory_ids,
                "approver": approver,
                "agent_a": WRITER,
                "latency_ms": round(latency_ms, 1),
                "result": res,
            }

        return self.meko_call(_op)


class DemoHandler(BaseHTTPRequestHandler):
    server: DemoServer

    def log_message(self, format, *args):
        pass

    def respond(self, status, data, content_type):
        self.send_response(status)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
        )
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, status, payload):
        self.respond(status, json.dumps(payload).encode("utf-8"), "application/json")

    def local_request(self, *, write=False):
        port = self.server.server_port
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        if port == 80:
            hosts.update(("127.0.0.1", "localhost"))
        host = self.headers.get("Host")
        if host not in hosts or (write and self.headers.get("Origin") != f"http://{host}"):
            self.send_json(403, {"error": "Open the demo using its local URL."})
            return False
        return True

    def do_GET(self):
        if not self.local_request():
            return
        if self.path in STATIC:
            name, content_type = STATIC[self.path]
            self.respond(200, (ROOT / "web" / name).read_bytes(), content_type)
        elif self.path == "/api/config":
            self.send_json(200, {
                "presets": self.server.presets,
                "datapack": self.server.datapack,
                "catalog_count": len(self.server.catalog),
                "agent_a": WRITER,
                "agent_b": READER,
            })
        elif self.path == "/api/status":
            self.with_meko(lambda: self.server.meko_call(lambda *_: {"connected": True}))
        else:
            self.send_json(404, {"error": "Page not found."})

    def do_POST(self):
        if not self.local_request(write=True):
            return
        if self.path == "/api/seed":
            with self.server.seed_lock:
                self.with_meko(lambda: self.server.meko_call(
                    lambda client, datapack_id: seed(
                        client, datapack_id, self.server.catalog, kb_doc=DEFAULT_KB_DOC, promote=True,
                    )
                ))
        elif self.path == "/api/review":
            ticket = self.read_ticket()
            if ticket is not None:
                self.with_meko(lambda: self.server.review(ticket))
        elif self.path == "/api/resolve":
            payload = self.read_resolve_payload()
            if payload is not None:
                self.with_meko(lambda: self.server.resolve(payload))
        elif self.path == "/api/approve":
            payload = self.read_approve_payload()
            if payload is not None:
                self.with_meko(lambda: self.server.approve(payload))
        else:
            self.send_json(404, {"error": "Page not found."})

    def _read_json_body(self):
        length = int(self.headers.get("Content-Length", "0"))
        if not 0 < length <= 32_768 or self.headers.get_content_type() != "application/json":
            raise ValueError
        return json.loads(self.rfile.read(length), object_pairs_hook=unique_object)

    def read_ticket(self):
        try:
            ticket = self._read_json_body()
            if not isinstance(ticket, dict) or set(ticket) != {"subject", "message"}:
                raise ValueError
            if not nonempty_text(ticket["subject"]) or len(ticket["subject"]) > 180:
                raise ValueError
            if not nonempty_text(ticket["message"]) or len(ticket["message"]) > 2000:
                raise ValueError
            for value in ticket.values():
                value.encode("utf-8")
        except (ValueError, RecursionError):
            self.send_json(400, {"error": "Enter a subject of up to 180 characters and a message of up to 2,000 characters."})
            return None
        return ticket

    def read_resolve_payload(self):
        try:
            body = self._read_json_body()
            if not isinstance(body, dict):
                raise ValueError
            for key in ("subject", "message", "cause", "resolution"):
                if not nonempty_text(body.get(key)):
                    raise ValueError
            if "required_facts" in body and not fact_object(body["required_facts"]):
                raise ValueError
        except (ValueError, RecursionError):
            self.send_json(400, {"error": "Subject, message, cause, and fix steps are required."})
            return None
        return body

    def read_approve_payload(self):
        try:
            body = self._read_json_body()
            if not isinstance(body, dict):
                raise ValueError
            ids = body.get("memory_ids")
            if not isinstance(ids, list) or not ids or not all(nonempty_text(i) for i in ids):
                raise ValueError
            if not nonempty_text(body.get("approver")):
                raise ValueError
        except (ValueError, RecursionError):
            self.send_json(400, {"error": "Valid memory_ids and approver name are required."})
            return None
        return body

    def with_meko(self, operation):
        if not self.server.token:
            self.send_json(503, {"error": "Set MEKO_API_TOKEN and restart the demo server."})
            return
        try:
            result = operation()
        except (RuntimeError, UnicodeError, RecursionError):
            self.send_json(503, {
                "error": "Meko could not complete the request. Check its local server, token, and datapack.",
            })
        else:
            self.send_json(200, result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--base-url", default="http://127.0.0.1:17777")
    parser.add_argument("--datapack", default="default")
    args = parser.parse_args()
    try:
        server = DemoServer(args.port, args.base_url, args.datapack, os.environ.get("MEKO_API_TOKEN"))
    except (ValueError, OSError) as error:
        parser.error(str(error))
    with server:
        print(f"ContextCon demo at http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
