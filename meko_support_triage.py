#!/usr/bin/env python3
"""Seed approved Meko memories and decide whether to reuse a support fix."""

import argparse
import http.client
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import quote, urlsplit

from meko_memory_smoke import READER, WRITER, request, search_memories
from support_fact_extractor import extract_facts


DEFAULT_CATALOG = Path(__file__).with_name("approved-fixes.json")
SEARCH_LIMIT = 10


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("JSON object contains a duplicate key")
        result[key] = value
    return result


def load_json(path):
    content = (sys.stdin.buffer.read() if path == "-" else Path(path).read_bytes())
    return json.loads(content.decode("utf-8-sig"), object_pairs_hook=unique_object)


def nonempty_text(value):
    return isinstance(value, str) and bool(value.strip())


def fact_object(value):
    return isinstance(value, dict) and all(
        nonempty_text(key) and type(fact) in (str, bool) for key, fact in value.items()
    )


def load_catalog(path):
    entries = load_json(path)
    if not isinstance(entries, list) or not entries:
        raise ValueError("catalog must be a nonempty JSON array")

    catalog = {}
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {
            "id", "summary", "required_facts", "resolution"
        }:
            raise ValueError("each catalog record requires id, summary, required_facts, resolution")
        ticket_id = entry["id"]
        if not isinstance(ticket_id, str) or not re.fullmatch(r"S[0-9]{2}", ticket_id):
            raise ValueError("catalog ticket IDs must use S followed by two digits")
        if ticket_id in catalog:
            raise ValueError(f"duplicate catalog ID {ticket_id}")
        if not nonempty_text(entry["summary"]) or not nonempty_text(entry["resolution"]):
            raise ValueError(f"{ticket_id} requires a nonempty summary and resolution")
        if not fact_object(entry["required_facts"]) or not entry["required_facts"]:
            raise ValueError(f"{ticket_id} requires at least one boolean or string fact")
        catalog[ticket_id] = entry
    return catalog


def load_ticket(path):
    ticket = load_json(path)
    if not isinstance(ticket, dict) or not all(
        nonempty_text(ticket.get(key)) for key in ("subject", "message")
    ):
        raise ValueError("ticket requires nonempty subject and message strings")
    if "facts" in ticket and not fact_object(ticket["facts"]):
        raise ValueError("facts must be an object with boolean or string values")
    return ticket


def ticket_facts(ticket):
    extracted = extract_facts(ticket["subject"], ticket["message"])
    automatic = extracted["facts"]
    manual = ticket.get("facts", {})
    conflicts = set(extracted["conflicts"])
    conflicts.update(
        key for key in manual.keys() & automatic.keys() if manual[key] != automatic[key]
    )
    facts = {
        key: value for key, value in (automatic | manual).items() if key not in conflicts
    }
    return {"facts": facts, "evidence": extracted["evidence"], "conflicts": sorted(conflicts)}


def memory_text(entry):
    return f"Approved support fix [{entry['id']}]: {entry['summary']}"


def decide(catalog, facts, memories, *, conflicts=()):
    approved_texts = {memory_text(entry): ticket_id for ticket_id, entry in catalog.items()}
    # A client with the token can assert the writer ID. Approval still requires catalog text and confirmed facts.
    candidate_ids = sorted({
        approved_texts[memory["memory"]]
        for memory in memories[:SEARCH_LIMIT]
        if memory.get("agent_id") == WRITER and memory["memory"] in approved_texts
    })
    candidates = []
    matches = []
    for ticket_id in candidate_ids:
        required = catalog[ticket_id]["required_facts"]
        missing = sorted(required.keys() - facts.keys())
        mismatched = sorted(
            key for key in required.keys() & facts.keys()
            if type(facts[key]) is not type(required[key]) or facts[key] != required[key]
        )
        candidates.append({"id": ticket_id, "missing_facts": missing, "mismatched_facts": mismatched})
        if not missing and not mismatched:
            matches.append(ticket_id)

    result = {"candidate_ids": candidate_ids, "candidates": candidates}
    if conflicts:
        return {"decision": "escalate", "reason": "conflicting_facts", **result}
    if len(matches) == 1:
        ticket_id = matches[0]
        return {
            "decision": "reuse_fix",
            "reason": "confirmed_facts_match",
            "source_ticket": ticket_id,
            "resolution": catalog[ticket_id]["resolution"],
            **result,
        }
    if len(matches) > 1:
        reason = "multiple_matching_fixes"
    elif candidates:
        reason = "no_candidate_matches_facts"
    else:
        reason = "no_approved_candidates"
    return {"decision": "escalate", "reason": reason, **result}


def resolve_pack_path(connection, token, datapack_name):
    datapacks, _ = request(connection, token, "/api/v1/datapacks")
    if isinstance(datapacks, dict):
        datapacks = datapacks.get("datapacks")
    if not isinstance(datapacks, list):
        raise RuntimeError("Meko returned an unexpected datapack list")
    matches = [
        pack.get("datapack_id")
        for pack in datapacks
        if isinstance(pack, dict) and pack.get("datapack_name") == datapack_name
    ]
    if len(matches) != 1 or not nonempty_text(matches[0]):
        raise RuntimeError("Could not resolve one datapack with the requested name")
    return f"/api/v1/datapacks/{quote(matches[0], safe='')}"


def find_memories(connection, token, pack_path, query, conversation_id):
    memories, _ = search_memories(connection, token, pack_path, {
        "query": query,
        "limit": SEARCH_LIMIT,
        "force_source": "memory",
        "agent_id": READER,
        "conversation_id": conversation_id,
    })
    memories = memories[:SEARCH_LIMIT]
    for memory in memories:
        memory["memory"].encode("utf-8")
        if isinstance(memory.get("agent_id"), str):
            memory["agent_id"].encode("utf-8")
    return memories


def seed(connection, token, pack_path, catalog):
    written = []
    already_found = []
    for ticket_id, entry in catalog.items():
        text = memory_text(entry)
        memories = find_memories(connection, token, pack_path, text, "approved-catalog-check")
        if any(memory.get("agent_id") == WRITER and memory["memory"] == text for memory in memories):
            already_found.append(ticket_id)
            continue
        receipt, _ = request(connection, token, f"{pack_path}/memories", {
            "text": text,
            "agent_id": WRITER,
            "conversation_id": f"approved-fix-{ticket_id}",
        })
        events = receipt.get("results") if isinstance(receipt, dict) else None
        if not isinstance(events, list) or not any(
            isinstance(event, dict) and event.get("event") == "ADD" and event.get("memory") == text
            for event in events
        ):
            raise RuntimeError(f"Meko did not confirm adding {ticket_id}. Check the datapack for a conflicting record.")
        written.append(ticket_id)
    return {"written": written, "already_found": already_found}


def local_origin(base_url):
    url = urlsplit(base_url)
    if (url.scheme != "http" or url.hostname not in {"localhost", "127.0.0.1", "::1"}
        or url.username is not None or url.path not in {"", "/"} or url.query or url.fragment):
        raise ValueError("--base-url must be a local HTTP origin")
    return url.hostname, url.port


def failure(command, reason):
    if command == "decide":
        result = {"decision": "escalate", "reason": reason, "candidate_ids": [], "candidates": []}
    else:
        result = {"status": "error", "reason": reason}
    print(json.dumps(result))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:17777")
    parser.add_argument("--datapack", default="default", help="Meko datapack name (default: default)")
    parser.add_argument("--catalog", default=DEFAULT_CATALOG, help="path to the approved fix catalog")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser(
        "seed",
        help="store each approved record",
        description="Append approved fixes unless Meko search already returns the same text. "
                    "Duplicate avoidance is best effort and depends on search visibility. "
                    "A conflicting memory may require a fresh trusted datapack.",
    )
    decide_parser = commands.add_parser("decide", help="retrieve candidates and check ticket facts")
    decide_parser.add_argument("input", nargs="?", default="-", help="ticket JSON file or - for stdin")
    args = parser.parse_args(argv)

    if args.command == "decide":
        try:
            ticket = load_ticket(args.input)
            fact_state = ticket_facts(ticket)
        except (OSError, ValueError, RecursionError) as error:
            failure(args.command, "invalid_ticket")
            print(f"Could not read ticket JSON ({type(error).__name__})", file=sys.stderr)
            return 2

    try:
        if args.catalog == "-":
            raise ValueError("catalog must be a file")
        catalog = load_catalog(args.catalog)
        hostname, port = local_origin(args.base_url)
    except (OSError, ValueError, RecursionError) as error:
        failure(args.command, "invalid_configuration")
        print(f"Invalid catalog or local Meko origin: {error}", file=sys.stderr)
        return 2

    token = os.environ.get("MEKO_API_TOKEN")
    if not token:
        failure(args.command, "missing_token")
        print("Set MEKO_API_TOKEN in the environment", file=sys.stderr)
        return 2

    connection = http.client.HTTPConnection(hostname, port, timeout=15)
    try:
        pack_path = resolve_pack_path(connection, token, args.datapack)
        if args.command == "seed":
            result = seed(connection, token, pack_path, catalog)
        else:
            memories = find_memories(
                connection, token, pack_path, f"{ticket['subject']}\n{ticket['message']}",
                "approved-support-followup",
            )
            result = decide(catalog, fact_state["facts"], memories, conflicts=fact_state["conflicts"])
            result.update(fact_state)
    except RuntimeError as error:
        failure(args.command, "meko_request_failed")
        print(str(error).replace(token, "[redacted]"), file=sys.stderr)
        return 1
    except (UnicodeError, RecursionError):
        failure(args.command, "meko_request_failed")
        print("Meko returned a response with invalid Unicode or excessive nesting", file=sys.stderr)
        return 1
    finally:
        connection.close()
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
