#!/usr/bin/env python3
"""Triage support tickets using Meko context_search, Knowledge Base, Conversations, and Learnings."""

import argparse
import json
import os
from pathlib import Path
import re
import sys
from uuid import uuid4

from meko_memory_smoke import MekoClient, READER, WRITER, parse_meko_target
from support_fact_extractor import extract_facts


DEFAULT_CATALOG = Path(__file__).with_name("approved-fixes.json")
DEFAULT_KB_DOC = Path(__file__).with_name("product-docs-faq.md")
SEARCH_LIMIT = 10
FIX_ID_RE = re.compile(r"\[((?:FIX-)?[A-Z0-9_-]{3,24})\]")


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("JSON object contains a duplicate key")
        result[key] = value
    return result


def load_json(path):
    content = sys.stdin.buffer.read() if path == "-" else Path(path).read_bytes()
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
    """Compatibility wrapper for catalog-based unit tests; delegates to decide_from_context."""
    promoted = []
    for item in memories:
        parsed = parse_fix_record(item)
        if not parsed:
            continue
        entry = catalog.get(parsed["fix_id"])
        if not entry or item.get("agent_id") != WRITER:
            continue
        promoted.append({
            "id": parsed.get("memory_id") or parsed["fix_id"],
            "memory": item.get("memory", ""),
            "metadata": {
                "fix_id": entry["id"],
                "required_facts": entry["required_facts"],
                "resolution": entry["resolution"],
                "saved_by_agent": WRITER,
                "approver": "catalog-test",
            },
        })
    return decide_from_context(
        facts,
        {"knowledge_base": [], "memory": promoted, "conversation": []},
        promoted,
        conflicts=conflicts,
    )


def format_fix_memory(fix):
    """Format a complete support fix record for Meko memory_add."""
    fix_id = fix["fix_id"]
    required_json = json.dumps(fix["required_facts"], sort_keys=True)
    return (
        f"Support fix [{fix_id}] | "
        f"Symptoms: {fix['symptoms']} | "
        f"Cause: {fix['cause']} | "
        f"Fix steps: {fix['resolution']} | "
        f"Required facts: {required_json} | "
        f"Saved by: {fix['saved_by_agent']} | "
        f"Approver: {fix['approver']}"
    )


def build_fix_metadata(fix):
    return {
        "record_type": "support_fix",
        "fix_id": fix["fix_id"],
        "symptoms": fix["symptoms"],
        "cause": fix["cause"],
        "resolution": fix["resolution"],
        "required_facts": fix["required_facts"],
        "saved_by_agent": fix["saved_by_agent"],
        "approver": fix["approver"],
    }


def _extract_field(text, label):
    match = re.search(rf"{re.escape(label)}\s*:\s*([^|]+)", text)
    return match.group(1).strip() if match else None


def parse_fix_record(record):
    """Extract fix ID, required facts, resolution, and provenance from metadata or text."""
    if not isinstance(record, dict):
        return None
    raw_meta = record.get("metadata")
    if isinstance(raw_meta, str):
        try:
            raw_meta = json.loads(raw_meta)
        except ValueError:
            raw_meta = {}
    metadata = raw_meta if isinstance(raw_meta, dict) else {}
    text = (
        record.get("memory")
        or record.get("chunk_text")
        or record.get("data")
        or record.get("text")
        or ""
    )

    fix_id = metadata.get("fix_id")
    if not fix_id and text:
        match = FIX_ID_RE.search(text)
        if match:
            fix_id = match.group(1)
    if not fix_id:
        return None

    required_facts = metadata.get("required_facts")
    if not isinstance(required_facts, dict) and text:
        raw_facts = _extract_field(text, "Required facts")
        if raw_facts:
            try:
                parsed = json.loads(raw_facts)
                if fact_object(parsed):
                    required_facts = parsed
            except ValueError:
                required_facts = None

    resolution = metadata.get("resolution") or (_extract_field(text, "Fix steps") if text else None)
    symptoms = metadata.get("symptoms") or (_extract_field(text, "Symptoms") if text else None)
    cause = metadata.get("cause") or (_extract_field(text, "Cause") if text else None)
    saved_by_agent = (
        metadata.get("saved_by_agent")
        or record.get("agent_id")
        or (_extract_field(text, "Saved by") if text else None)
    )
    approver = (
        metadata.get("approver")
        or record.get("promoted_by_email")
        or record.get("promoted_by_name")
        or (_extract_field(text, "Approver") if text else None)
    )

    return {
        "memory_id": record.get("id") or record.get("memory_id"),
        "fix_id": fix_id,
        "symptoms": symptoms,
        "cause": cause,
        "resolution": resolution,
        "required_facts": required_facts if isinstance(required_facts, dict) else {},
        "saved_by_agent": saved_by_agent,
        "approver": approver,
        "raw_text": text,
    }


def _extract_doc_resolution(chunk_text):
    match = re.search(r"Resolution:\s*(.+?)(?:\n\n|\n-\s*Note:|$)", chunk_text, re.DOTALL)
    if match:
        return " ".join(match.group(1).split())
    return " ".join(chunk_text.split())[:320]


def decide_from_context(facts, context_results, promoted_memories, *, conflicts=()):
    """Decide whether to reuse a Learning, solve from Knowledge docs, or escalate."""
    learnings_by_id = {}
    learnings_by_fix = {}
    for item in promoted_memories or []:
        parsed = parse_fix_record(item)
        if not parsed:
            continue
        if parsed["memory_id"]:
            learnings_by_id[parsed["memory_id"]] = parsed
        learnings_by_fix[parsed["fix_id"]] = parsed

    kb_items = context_results.get("knowledge_base") or []
    mem_items = context_results.get("memory") or []

    approved_candidates = {}
    pending_candidates = {}
    doc_passages = []

    for item in mem_items + kb_items:
        parsed = parse_fix_record(item)
        if parsed:
            learning = (
                learnings_by_id.get(parsed["memory_id"])
                or learnings_by_fix.get(parsed["fix_id"])
            )
            if learning:
                merged = {**parsed, **{k: v for k, v in learning.items() if v}}
                approved_candidates[merged["fix_id"]] = merged
            else:
                pending_candidates[parsed["fix_id"]] = parsed
        elif item in kb_items and isinstance(item.get("chunk_text"), str):
            doc_passages.append({
                "id": item.get("id"),
                "document_id": item.get("document_id"),
                "excerpt": item["chunk_text"][:500],
                "score": item.get("rerank_score") or item.get("distance"),
            })

    # Also match directly against promoted Learnings if context_search returned any KB/memory overlap
    candidate_ids = sorted(approved_candidates.keys())
    pending_ids = sorted(pending_candidates.keys() - approved_candidates.keys())
    candidates = []
    matches = []

    for fix_id in candidate_ids:
        entry = approved_candidates[fix_id]
        required = entry.get("required_facts") or {}
        if not required:
            continue
        missing = sorted(required.keys() - facts.keys())
        mismatched = sorted(
            key for key in required.keys() & facts.keys()
            if type(facts[key]) is not type(required[key]) or facts[key] != required[key]
        )
        candidates.append({
            "id": fix_id,
            "memory_id": entry.get("memory_id"),
            "saved_by_agent": entry.get("saved_by_agent"),
            "approver": entry.get("approver"),
            "missing_facts": missing,
            "mismatched_facts": mismatched,
        })
        if not missing and not mismatched:
            matches.append(fix_id)

    base = {
        "candidate_ids": candidate_ids,
        "pending_candidate_ids": pending_ids,
        "candidates": candidates,
        "doc_passages": doc_passages[:3],
    }

    if conflicts:
        return {"decision": "escalate", "reason": "conflicting_facts", **base}

    if len(matches) == 1:
        fix_id = matches[0]
        chosen = approved_candidates[fix_id]
        return {
            "decision": "reuse_fix",
            "reason": "confirmed_facts_match",
            "source_ticket": fix_id,
            "learning_id": chosen.get("memory_id"),
            "resolution": chosen.get("resolution") or "",
            "cause": chosen.get("cause") or "",
            "symptoms": chosen.get("symptoms") or "",
            "saved_by_agent": chosen.get("saved_by_agent") or WRITER,
            "approver": chosen.get("approver") or "approved-learning",
            **base,
        }

    if len(matches) > 1:
        return {"decision": "escalate", "reason": "multiple_matching_fixes", **base}

    has_fact_overlap = any(
        bool((approved_candidates[c["id"]].get("required_facts") or {}).keys() & facts.keys())
        for c in candidates
    )
    if not has_fact_overlap and doc_passages:
        top_chunk = kb_items[0].get("chunk_text", "") if kb_items else doc_passages[0]["excerpt"]
        return {
            "decision": "solve_from_docs",
            "reason": "matched_knowledge_base",
            "resolution": _extract_doc_resolution(top_chunk),
            **base,
        }

    reason = "no_candidate_matches_facts" if candidates else (
        "pending_learning_approval" if pending_ids else "no_approved_candidates"
    )
    return {"decision": "escalate", "reason": reason, **base}


def save_fix(client, datapack_id, fix, *, agent_id=WRITER, conversation_id=None, promote=False):
    """Save a complete support fix to Meko memory_add and optionally promote to Learnings."""
    conv_key = conversation_id or f"fix-{fix['fix_id']}-{uuid4().hex[:8]}"
    text = format_fix_memory(fix)
    metadata = build_fix_metadata(fix)
    receipt, write_ms = client.add_memory(
        datapack_id, text, agent_id, conv_key, metadata=metadata,
    )
    results = receipt.get("results") if isinstance(receipt, dict) else None
    memory_ids = [
        item.get("id") for item in (results or [])
        if isinstance(item, dict) and item.get("id")
    ]
    promoted = False
    if promote and memory_ids:
        client.promote_memories(datapack_id, memory_ids, agent_id, conv_key)
        promoted = True
    return {
        "fix_id": fix["fix_id"],
        "memory_ids": memory_ids,
        "saved_by_agent": agent_id,
        "approver": fix["approver"],
        "promoted": promoted,
        "write_ms": round(write_ms, 1),
    }


def seed(client, datapack_id, catalog, *, kb_doc=DEFAULT_KB_DOC, promote=True):
    """Load the Knowledge Base doc and seed full support fixes (promoted to Learnings)."""
    kb_result = None
    if kb_doc and Path(kb_doc).exists():
        kb_result, _ = client.upload_knowledge_document(
            datapack_id, kb_doc, WRITER, "kb-product-docs-seed",
        )

    existing_promoted, _ = client.get_promoted_memories(datapack_id, "approved-catalog-check")
    existing_fix_ids = {
        parsed["fix_id"]
        for item in existing_promoted
        if (parsed := parse_fix_record(item)) is not None
    }

    written = []
    already_found = []
    for ticket_id, entry in catalog.items():
        if ticket_id in existing_fix_ids:
            already_found.append(ticket_id)
            continue
        fix = {
            "fix_id": ticket_id,
            "symptoms": entry["summary"],
            "cause": entry["summary"],
            "resolution": entry["resolution"],
            "required_facts": entry["required_facts"],
            "saved_by_agent": WRITER,
            "approver": "support-lead@contextcon.dev",
        }
        saved = save_fix(
            client, datapack_id, fix,
            agent_id=WRITER, conversation_id=f"approved-fix-{ticket_id}", promote=promote,
        )
        written.append(saved["fix_id"])
    return {"kb_document": kb_result, "written": written, "already_found": already_found}


def triage_ticket(client, datapack_id, ticket, *, agent_id=READER, session_id=None):
    """Run full ticket triage: create Conversation, context_search, check Learnings, log turn."""
    ticket_session = session_id or f"ticket-{uuid4().hex[:12]}"
    conv_id = client.create_conversation(
        datapack_id, agent_id, ticket_session,
        title=ticket["subject"][:120],
        metadata={"source": "support_triage", "agent_id": agent_id},
    )
    fact_state = ticket_facts(ticket)
    query = f"{ticket['subject']}\n{ticket['message']}"
    ctx, search_ms = client.context_search(
        datapack_id, query, agent_id, ticket_session, limit=SEARCH_LIMIT,
    )
    promoted, _ = client.get_promoted_memories(
        datapack_id, ticket_session, agent_id=agent_id,
    )
    decision = decide_from_context(
        fact_state["facts"], ctx, promoted, conflicts=fact_state["conflicts"],
    )

    output_summary = (
        f"Decision: {decision['decision']} ({decision['reason']}). "
        + (f"Resolution: {decision.get('resolution', '')}" if decision.get("resolution") else "")
    ).strip()
    msg_receipt, _ = client.add_conversation_message(
        datapack_id,
        ticket_session,
        f"Subject: {ticket['subject']}\n\n{ticket['message']}",
        output_summary,
        agent_id,
        reasoning=f"facts={json.dumps(fact_state['facts'], sort_keys=True)}",
        metadata={"decision": decision["decision"], "source_ticket": decision.get("source_ticket")},
    )
    message_id = msg_receipt.get("message_id") if isinstance(msg_receipt, dict) else None

    trace = {
        "conversation_id": conv_id,
        "message_id": message_id,
        "agent_b": agent_id,
        "agent_a": decision.get("saved_by_agent"),
        "approver": decision.get("approver"),
        "reused_fix_id": decision.get("source_ticket"),
        "learning_id": decision.get("learning_id"),
        "search_ms": round(search_ms, 1),
        "search_counts": {
            "knowledge_base": len(ctx.get("knowledge_base") or []),
            "memory": len(ctx.get("memory") or []),
            "conversation": len(ctx.get("conversation") or []),
            "learnings": len(promoted),
        },
        "token_savings": ctx.get("token_savings"),
        "match_quality": ctx.get("match_quality"),
    }
    return {**decision, **fact_state, "trace": trace}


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
    parser.add_argument("--catalog", default=DEFAULT_CATALOG, help="path to initial fix catalog")
    commands = parser.add_subparsers(dest="command", required=True)
    seed_parser = commands.add_parser("seed", help="upload KB docs and seed promoted Learnings")
    seed_parser.add_argument("--no-promote", action="store_true", help="keep seeded fixes as unpromoted memories")
    decide_parser = commands.add_parser("decide", help="triage a ticket via context_search and Learnings")
    decide_parser.add_argument("input", nargs="?", default="-", help="ticket JSON file or - for stdin")
    resolve_parser = commands.add_parser("resolve", help="save a full fix via memory_add and optionally promote")
    resolve_parser.add_argument("input", help="resolved fix JSON file")
    resolve_parser.add_argument("--promote", action="store_true", help="promote to Learnings immediately")
    args = parser.parse_args(argv)

    if args.command == "decide":
        try:
            ticket = load_ticket(args.input)
        except (OSError, ValueError, RecursionError) as error:
            failure(args.command, "invalid_ticket")
            print(f"Could not read ticket JSON ({type(error).__name__})", file=sys.stderr)
            return 2

    try:
        target = parse_meko_target(args.base_url)
        catalog = load_catalog(args.catalog) if args.command == "seed" else None
    except (OSError, ValueError, RecursionError) as error:
        failure(args.command, "invalid_configuration")
        print(f"Invalid catalog or Meko origin: {error}", file=sys.stderr)
        return 2

    token = os.environ.get("MEKO_API_TOKEN")
    if not token:
        failure(args.command, "missing_token")
        print("Set MEKO_API_TOKEN in the environment", file=sys.stderr)
        return 2

    client = MekoClient(target, token, timeout=20)
    try:
        datapack_id = client.resolve_datapack_id(args.datapack)
        if args.command == "seed":
            result = seed(client, datapack_id, catalog, promote=not args.no_promote)
        elif args.command == "resolve":
            fix_data = load_json(args.input)
            result = save_fix(client, datapack_id, fix_data, promote=args.promote)
        else:
            result = triage_ticket(client, datapack_id, ticket)
    except RuntimeError as error:
        failure(args.command, "meko_request_failed")
        print(str(error).replace(token, "[redacted]"), file=sys.stderr)
        return 1
    except (UnicodeError, RecursionError):
        failure(args.command, "meko_request_failed")
        print("Meko returned a response with invalid Unicode or excessive nesting", file=sys.stderr)
        return 1
    finally:
        client.close()
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
