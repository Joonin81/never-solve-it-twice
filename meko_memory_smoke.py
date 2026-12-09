#!/usr/bin/env python3
"""Verify that two ContextCon support roles can share a Meko memory."""

import argparse
import http.client
import json
import os
import sys
import time
import uuid
from urllib.parse import quote, urlsplit


WRITER = "contextcon-support-triage"
READER = "contextcon-support-followup"
QUERY = "S01 scheduled CSV export still uses UTC after workspace time zone changed"


def request(connection, token, path, body=None):
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
    payload = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        payload = json.dumps(body).encode("utf-8")

    method = "GET" if body is None else "POST"
    start = time.monotonic()
    try:
        connection.request(method, path, body=payload, headers=headers)
        response = connection.getresponse()
        raw = response.read()
        if not 200 <= response.status < 300:
            raise RuntimeError(f"{method} {path} returned HTTP {response.status}")
        result = json.loads(raw)
    except (OSError, http.client.HTTPException, ValueError) as error:
        raise RuntimeError(f"{method} {path} failed ({type(error).__name__})") from None

    if not isinstance(result, dict) or "data" not in result:
        raise RuntimeError(f"{method} {path} returned an unexpected response")
    return result["data"], (time.monotonic() - start) * 1000


def search_memories(connection, token, pack_path, query):
    data, latency_ms = request(connection, token, f"{pack_path}/search", query)
    results = data.get("results") if isinstance(data, dict) else None
    if not isinstance(results, dict) or not isinstance(results.get("memory"), list):
        raise RuntimeError("Meko returned an unexpected memory search response")
    memories = results["memory"]
    if any(not isinstance(memory, dict) or not isinstance(memory.get("memory"), str)
           for memory in memories):
        raise RuntimeError("Meko returned a memory result without text")
    return memories, latency_ms


def run(connection, token, datapack_name):
    datapacks, _ = request(connection, token, "/api/v1/datapacks")
    if isinstance(datapacks, dict):
        datapacks = datapacks.get("datapacks")
    if not isinstance(datapacks, list):
        raise RuntimeError("Meko returned an unexpected datapack list")

    datapack_ids = [
        pack.get("datapack_id")
        for pack in datapacks
        if isinstance(pack, dict) and pack.get("datapack_name") == datapack_name
    ]
    if len(datapack_ids) != 1 or not isinstance(datapack_ids[0], str) or not datapack_ids[0]:
        raise RuntimeError("Could not resolve one datapack with the requested name")
    pack_path = f"/api/v1/datapacks/{quote(datapack_ids[0], safe='')}"

    run_id = uuid.uuid4().hex
    marker = f"contextcon-s01-{run_id}"
    search = {
        "query": QUERY,
        "limit": 10,
        "force_source": "memory",
        "agent_id": READER,
        "conversation_id": f"followup-{run_id}",
    }
    before, before_ms = search_memories(connection, token, pack_path, search)
    if any(marker in memory["memory"] for memory in before):
        raise RuntimeError("Found the smoke marker before writing")

    memory = {
        "text": (
            "Synthetic ContextCon ticket S01. Export menus ignore time zone. "
            "Scheduled CSV still uses UTC after the workspace time zone changed. "
            "Manual export uses local time. Approved fix code: RESAVE_EXPORT_SCHEDULE. "
            f"Smoke marker: {marker}"
        ),
        "agent_id": WRITER,
        "conversation_id": f"triage-{run_id}",
    }
    _, write_ms = request(connection, token, f"{pack_path}/memories", memory)
    after, after_ms = search_memories(connection, token, pack_path, search)
    if not any(marker in memory["memory"] and memory.get("agent_id") == WRITER
               for memory in after):
        raise RuntimeError(f"Search did not return the writer's saved memory marker {marker}")

    print(f"PASS {WRITER} -> {READER} | {datapack_name} | {marker}")
    print(
        f"Before absent ({before_ms:.1f} ms), write ({write_ms:.1f} ms), "
        f"after present ({after_ms:.1f} ms)"
    )


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Each run appends one synthetic S01 memory. Use a fresh demo datapack for each run.",
    )
    parser.add_argument("--base-url", default="http://127.0.0.1:17777")
    parser.add_argument("--datapack", default="default", help="datapack name (default: default)")
    args = parser.parse_args()

    token = os.environ.get("MEKO_API_TOKEN")
    if not token:
        parser.error("set MEKO_API_TOKEN in the environment")

    try:
        url = urlsplit(args.base_url)
        port = url.port
    except ValueError:
        parser.error("--base-url must be a local HTTP origin")
    if (url.scheme != "http" or url.hostname not in {"localhost", "127.0.0.1", "::1"}
        or url.username is not None or url.path not in {"", "/"} or url.query or url.fragment):
        parser.error("--base-url must be a local HTTP origin")

    connection = http.client.HTTPConnection(url.hostname, port, timeout=15)
    try:
        run(connection, token, args.datapack)
    except RuntimeError as error:
        print(f"FAIL {error}", file=sys.stderr)
        return 1
    finally:
        connection.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
