#!/usr/bin/env python3
"""Verify that two ContextCon support roles can share a Meko memory."""

import argparse
import base64
import hashlib
import http.client
import json
import os
from pathlib import Path
import sys
import time
import urllib.request
import uuid
from urllib.parse import quote, urlsplit


WRITER = "contextcon-support-triage"
READER = "contextcon-support-followup"
QUERY = "S01 scheduled CSV export still uses UTC after workspace time zone changed"
CLOUD_HOSTS = {"mcp.mekodata.ai", "api.mekodata.ai"}
CLOUD_API_HOST = "api.mekodata.ai"
CLOUD_MCP_HOST = "mcp.mekodata.ai"
USER_AGENT = "contextcon-support-triage/1.0"


def parse_meko_target(base_url):
    """Validate a local HTTP origin or an allowlisted Meko Cloud HTTPS origin."""
    url = urlsplit(base_url)
    if url.username is not None or url.query or url.fragment:
        raise ValueError("--base-url must be a local HTTP origin or Meko Cloud HTTPS URL")
    if url.scheme == "http" and url.hostname in {"localhost", "127.0.0.1", "::1"} and url.path in {"", "/"}:
        return {"mode": "local", "hostname": url.hostname, "port": url.port}
    if url.scheme == "https" and url.hostname in CLOUD_HOSTS and url.path in {"", "/", "/mcp", "/api/v1"}:
        return {"mode": "cloud", "hostname": url.hostname, "port": url.port}
    raise ValueError("--base-url must be a local HTTP origin or Meko Cloud HTTPS URL")


def request(connection, token, path, body=None):
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json", "User-Agent": USER_AGENT}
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


def mcp_call(token, tool_name, arguments, *, timeout=20):
    """Invoke a Meko Cloud MCP tool over HTTPS and return the parsed JSON payload."""
    headers = {
        "Authorization": f"Bearer {token}",
        "User-Agent": USER_AGENT,
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    payload = json.dumps({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": tool_name, "arguments": arguments},
    }).encode("utf-8")
    connection = http.client.HTTPSConnection(CLOUD_MCP_HOST, timeout=timeout)
    start = time.monotonic()
    try:
        connection.request("POST", "/mcp", body=payload, headers=headers)
        response = connection.getresponse()
        raw = response.read().decode("utf-8")
        if not 200 <= response.status < 300:
            raise RuntimeError(f"MCP {tool_name} returned HTTP {response.status}")
        message = None
        for line in raw.splitlines():
            if line.startswith("data:"):
                message = json.loads(line[5:])
                break
        if message is None:
            message = json.loads(raw)
    except (OSError, http.client.HTTPException, ValueError, UnicodeDecodeError) as error:
        raise RuntimeError(f"MCP {tool_name} failed ({type(error).__name__})") from None
    finally:
        connection.close()

    if "error" in message:
        raise RuntimeError(f"MCP {tool_name} returned an error")
    content = message.get("result", {}).get("content", [])
    if not content or not isinstance(content[0].get("text"), str):
        raise RuntimeError(f"MCP {tool_name} returned an unexpected payload")
    try:
        parsed = json.loads(content[0]["text"])
    except ValueError:
        raise RuntimeError(f"MCP {tool_name} returned non-JSON tool output") from None
    if isinstance(parsed, dict) and parsed.get("error"):
        raise RuntimeError(f"MCP {tool_name} failed: {parsed['error']}")
    return parsed, (time.monotonic() - start) * 1000


class MekoClient:
    """Unified client for local Meko REST and Meko Cloud MCP/REST."""

    def __init__(self, target, token, *, timeout=15):
        self.mode = target["mode"]
        self.token = token
        self.timeout = timeout
        self._conv_cache = {}
        host = CLOUD_API_HOST if self.mode == "cloud" else target["hostname"]
        if self.mode == "cloud":
            self.connection = http.client.HTTPSConnection(host, target["port"], timeout=timeout)
        else:
            self.connection = http.client.HTTPConnection(host, target["port"], timeout=timeout)

    def close(self):
        self.connection.close()

    def resolve_datapack_id(self, datapack_name):
        datapacks, _ = request(self.connection, self.token, "/api/v1/datapacks")
        if isinstance(datapacks, dict):
            datapacks = datapacks.get("datapacks")
        if not isinstance(datapacks, list):
            raise RuntimeError("Meko returned an unexpected datapack list")
        ids = [
            pack.get("datapack_id")
            for pack in datapacks
            if isinstance(pack, dict) and pack.get("datapack_name") == datapack_name
        ]
        if len(ids) != 1 or not isinstance(ids[0], str) or not ids[0]:
            raise RuntimeError("Could not resolve one datapack with the requested name")
        return ids[0]

    def _cloud_conversation_id(self, datapack_id, agent_id, session_id, *, title=None, metadata=None):
        key = (datapack_id, agent_id, session_id)
        if key not in self._conv_cache:
            args = {
                "datapack_id": datapack_id,
                "agent_id": agent_id,
                "session_id": session_id,
            }
            if title:
                args["title"] = title
            if metadata:
                args["metadata"] = json.dumps(metadata) if isinstance(metadata, dict) else metadata
            conv, _ = mcp_call(self.token, "conversation_create", args, timeout=self.timeout)
            conv_id = conv.get("id")
            if not isinstance(conv_id, str) or not conv_id:
                raise RuntimeError("Meko Cloud did not return a conversation id")
            self._conv_cache[key] = conv_id
        return self._conv_cache[key]

    def create_conversation(self, datapack_id, agent_id, session_id, *, title=None, metadata=None):
        """Create or retrieve a conversation container for a ticket thread."""
        if self.mode == "local":
            return session_id
        return self._cloud_conversation_id(
            datapack_id, agent_id, session_id, title=title, metadata=metadata,
        )

    def add_conversation_message(
        self, datapack_id, conversation_id, input_text, output_text, agent_id,
        *, reasoning=None, metadata=None,
    ):
        """Append a ticket input/output turn to a Meko conversation."""
        if self.mode == "local":
            return {"status": "local_noop", "conversation_id": conversation_id}, 0.0
        conv_id = self._cloud_conversation_id(datapack_id, agent_id, conversation_id)
        args = {
            "datapack_id": datapack_id,
            "conversation_id": conv_id,
            "input": input_text,
            "output": output_text,
            "agent_id": agent_id,
        }
        if reasoning:
            args["reasoning"] = reasoning
        if metadata:
            args["metadata"] = json.dumps(metadata) if isinstance(metadata, dict) else metadata
        return mcp_call(self.token, "conversation_add_message", args, timeout=self.timeout)

    def add_memory(self, datapack_id, text, agent_id, conversation_id, *, metadata=None):
        if self.mode == "local":
            pack_path = f"/api/v1/datapacks/{quote(datapack_id, safe='')}"
            payload = {
                "text": text,
                "agent_id": agent_id,
                "conversation_id": conversation_id,
            }
            if metadata is not None:
                payload["metadata"] = metadata
            return request(self.connection, self.token, f"{pack_path}/memories", payload)
        conv_id = self._cloud_conversation_id(datapack_id, agent_id, conversation_id)
        args = {
            "text": text,
            "agent_id": agent_id,
            "conversation_id": conv_id,
            "datapack_id": datapack_id,
        }
        if metadata is not None:
            args["metadata"] = json.dumps(metadata) if isinstance(metadata, dict) else metadata
        return mcp_call(self.token, "memory_add", args, timeout=self.timeout)

    def promote_memories(self, datapack_id, memory_ids, agent_id, conversation_id):
        """Promote human-approved memories into Meko Learnings / shared knowledge base."""
        if not memory_ids:
            return {"promoted": []}, 0.0
        if self.mode == "local":
            return request(self.connection, self.token, "/api/v1/promote-memories", {
                "datapack_id": datapack_id,
                "memory_ids": list(memory_ids),
                "agent_id": agent_id,
            })
        conv_id = self._cloud_conversation_id(datapack_id, agent_id, conversation_id)
        return mcp_call(self.token, "memory_promote", {
            "datapack_id": datapack_id,
            "memory_ids": list(memory_ids),
            "agent_id": agent_id,
            "conversation_id": conv_id,
        }, timeout=self.timeout)

    def get_promoted_memories(self, datapack_id, conversation_id, *, agent_id=READER, page_size=100):
        """Return memories that have been promoted to Learnings."""
        if self.mode == "local":
            path = f"/api/v1/promoted-memories?datapack_id={quote(datapack_id, safe='')}&page_size={page_size}"
            data, latency_ms = request(self.connection, self.token, path)
            items = data.get("promoted_memories") if isinstance(data, dict) else []
            return (items if isinstance(items, list) else []), latency_ms
        conv_id = self._cloud_conversation_id(datapack_id, agent_id, conversation_id)
        data, latency_ms = mcp_call(self.token, "memory_get_all", {
            "datapack_id": datapack_id,
            "conversation_id": conv_id,
            "agent_id": agent_id,
            "promoted": True,
            "page_size": page_size,
        }, timeout=self.timeout)
        items = data.get("promoted_memories") if isinstance(data, dict) else None
        if not isinstance(items, list):
            raise RuntimeError("Meko Cloud returned an unexpected promoted memories response")
        return items, latency_ms

    def upload_knowledge_document(self, datapack_id, file_path, agent_id, conversation_id, *, poll_seconds=30):
        """Upload a product doc or FAQ file to the datapack Knowledge Base and wait for indexing."""
        raw = Path(file_path).read_bytes()
        filename = Path(file_path).name
        if self.mode == "local":
            return {"status": "local_skipped", "filename": filename}, 0.0
        conv_id = self._cloud_conversation_id(datapack_id, agent_id, conversation_id)
        upload_info, latency_ms = mcp_call(self.token, "knowledgebase_upload_document", {
            "filename": filename,
            "size": len(raw),
            "content_hash": hashlib.sha256(raw).hexdigest(),
            "content_head_base64": base64.b64encode(raw[:3072]).decode("ascii"),
            "conversation_id": conv_id,
            "datapack_id": datapack_id,
            "agent_id": agent_id,
        }, timeout=self.timeout)
        if not upload_info.get("already_uploaded"):
            boundary = "----MekoFormBoundary" + uuid.uuid4().hex
            parts = []
            for key, value in upload_info.get("fields", {}).items():
                parts.append(
                    f"--{boundary}\r\nContent-Disposition: form-data; name=\"{key}\"\r\n\r\n{value}\r\n".encode("utf-8")
                )
            parts.append(
                f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\n"
                f"Content-Type: text/markdown\r\n\r\n".encode("utf-8")
            )
            parts.append(raw)
            parts.append(f"\r\n--{boundary}--\r\n".encode("utf-8"))
            req = urllib.request.Request(upload_info["url"], data=b"".join(parts), method="POST")
            req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                if not 200 <= resp.status < 300:
                    raise RuntimeError(f"KB S3 upload failed with HTTP {resp.status}")
        doc_key = upload_info.get("key")
        deadline = time.monotonic() + poll_seconds
        status = {"state": "already_uploaded" if upload_info.get("already_uploaded") else "uploaded"}
        while doc_key and time.monotonic() < deadline:
            status, _ = mcp_call(self.token, "knowledgebase_document_status", {
                "document_key": doc_key,
                "conversation_id": conv_id,
                "datapack_id": datapack_id,
                "agent_id": agent_id,
            }, timeout=self.timeout)
            if status.get("state") in ("indexed", "completed", "ready", "failed", "error"):
                break
            time.sleep(2)
        return {"filename": filename, "key": doc_key, **status}, latency_ms

    def context_search(self, datapack_id, query, agent_id, conversation_id, limit=10):
        """Search across knowledge_base, memory, and conversation using context_search."""
        if self.mode == "local":
            pack_path = f"/api/v1/datapacks/{quote(datapack_id, safe='')}"
            data, latency_ms = request(self.connection, self.token, f"{pack_path}/search", {
                "query": query,
                "limit": limit,
                "agent_id": agent_id,
                "conversation_id": conversation_id,
            })
            results = data.get("results") if isinstance(data, dict) else None
            if not isinstance(results, dict):
                raise RuntimeError("Meko returned an unexpected context_search response")
            return {
                "knowledge_base": results.get("knowledge_base") or [],
                "memory": results.get("memory") or [],
                "conversation": results.get("conversation") or [],
                "token_savings": data.get("token_savings"),
                "match_quality": data.get("match_quality"),
                "agent_hint": data.get("agent_hint"),
            }, latency_ms
        conv_id = self._cloud_conversation_id(datapack_id, agent_id, conversation_id)
        data, latency_ms = mcp_call(self.token, "context_search", {
            "query": query,
            "limit": limit,
            "agent_id": agent_id,
            "conversation_id": conv_id,
            "datapack_id": datapack_id,
        }, timeout=self.timeout)
        results = data.get("results") if isinstance(data, dict) else None
        if not isinstance(results, dict):
            raise RuntimeError("Meko Cloud returned an unexpected context_search response")
        return {
            "knowledge_base": results.get("knowledge_base") or [],
            "memory": results.get("memory") or [],
            "conversation": results.get("conversation") or [],
            "token_savings": data.get("token_savings"),
            "match_quality": data.get("match_quality"),
            "agent_hint": data.get("agent_hint"),
        }, latency_ms

    def search_memories(self, datapack_id, query, agent_id, conversation_id, limit=10):
        """Compatibility wrapper that uses context_search and returns memory results."""
        ctx, latency_ms = self.context_search(
            datapack_id, query, agent_id, conversation_id, limit=limit,
        )
        memories = ctx["memory"]
        if any(not isinstance(m, dict) or not isinstance(m.get("memory"), str) for m in memories):
            raise RuntimeError("Meko returned a memory result without text")
        return memories, latency_ms

    def get_message_trace(self, datapack_id, conversation_id, message_id):
        """Fetch the Meko trace for a conversation message if available."""
        if self.mode == "local" or not conversation_id or not message_id:
            return None
        path = (
            f"/api/v1/datapacks/{quote(datapack_id, safe='')}"
            f"/conversations/{quote(conversation_id, safe='')}"
            f"/messages/{quote(message_id, safe='')}/trace"
        )
        try:
            data, _ = request(self.connection, self.token, path)
            return data
        except RuntimeError:
            return None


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


def run(client, datapack_name):
    datapack_id = client.resolve_datapack_id(datapack_name)

    run_id = uuid.uuid4().hex
    marker = f"contextcon-s01-{run_id}"
    before, before_ms = client.search_memories(
        datapack_id, QUERY, READER, f"followup-{run_id}", limit=10,
    )
    if any(marker in memory["memory"] for memory in before):
        raise RuntimeError("Found the smoke marker before writing")

    text = (
        "Synthetic ContextCon ticket S01. Export menus ignore time zone. "
        "Scheduled CSV still uses UTC after the workspace time zone changed. "
        "Manual export uses local time. Approved fix code: RESAVE_EXPORT_SCHEDULE. "
        f"Smoke marker: {marker}"
    )
    _, write_ms = client.add_memory(datapack_id, text, WRITER, f"triage-{run_id}")
    after, after_ms = client.search_memories(
        datapack_id, QUERY, READER, f"followup-{run_id}", limit=10,
    )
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
        target = parse_meko_target(args.base_url)
    except ValueError as error:
        parser.error(str(error))

    client = MekoClient(target, token, timeout=15)
    try:
        run(client, args.datapack)
    except RuntimeError as error:
        print(f"FAIL {error}", file=sys.stderr)
        return 1
    finally:
        client.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
