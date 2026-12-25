"""Shared memory. Meko is the only store: this file holds no cache of what was learned."""
import base64
import itertools
import json
import os
import urllib.request


class MekoError(RuntimeError):
    pass


class Meko:
    """Meko's MCP tools over HTTP. The same calls work on Meko Cloud and on a local Meko."""

    def __init__(self, url=None, token=None, datapack=None):
        self.url = url or os.environ.get("MEKO_URL", "http://127.0.0.1:7777/mcp")
        self.token = token or os.environ["MEKO_TOKEN"]
        self.datapack = datapack or os.environ.get("MEKO_DATAPACK_ID", "")
        self._ids = itertools.count(1)

    def call(self, tool: str, **arguments):
        if self.datapack and "datapack_id" not in arguments:
            arguments["datapack_id"] = self.datapack
        body = {"jsonrpc": "2.0", "id": next(self._ids), "method": "tools/call",
                "params": {"name": tool, "arguments": arguments}}
        request = urllib.request.Request(self.url, json.dumps(body).encode(), {
            "Authorization": f"Bearer {self.token}", "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream"})
        with urllib.request.urlopen(request, timeout=60) as response:
            raw = response.read().decode()
        if raw.startswith(("event:", "data:")):
            raw = next(line[5:] for line in raw.splitlines() if line.startswith("data:"))
        reply = json.loads(raw)
        if "error" in reply:
            raise MekoError(f"{tool}: {reply['error'].get('message')}")
        text = "".join(c.get("text", "") for c in reply["result"].get("content", []))
        try:
            result = json.loads(text)
        except json.JSONDecodeError:
            raise MekoError(f"{tool}: {text[:200]}") from None
        if reply["result"].get("isError") or (isinstance(result, dict) and result.get("error")):
            raise MekoError(f"{tool}: {text[:200]}")
        return result

    def open_case(self, agent: str, title: str) -> str:
        return self.call("conversation_create", agent_id=agent, title=title)["id"]

    def record(self, case: str, agent: str, asked: str, decided: str, reasoning: str, plan: list[str]):
        self.call("conversation_add_message", conversation_id=case, agent_id=agent, input=asked,
                  output=decided, reasoning=reasoning, plan=plan)

    def keep_file(self, case: str, agent: str, name: str, value: dict):
        self.call("artifact_put", conversation_id=case, agent_id=agent, filename=name,
                  content_type="application/json",
                  content_base64=base64.b64encode(json.dumps(value, indent=1).encode()).decode())

    def propose(self, case: str, agent: str, text: str, metadata: dict) -> str:
        """Saved as the writer's own learning. No other agent acts on it until it is approved."""
        reply = self.call("memory_add", conversation_id=case, agent_id=agent, text=text,
                          metadata=json.dumps(metadata))
        return reply["results"][0]["id"]

    def approve(self, case: str, agent: str, memory_id: str):
        """A reviewer's yes. Meko can't undo a promotion, so a wrong one is withdrawn by a new record."""
        reply = self.call("memory_promote", conversation_id=case, agent_id=agent, memory_ids=[memory_id])
        if memory_id not in reply.get("inserted_ids", []) + reply.get("updated_ids", []):
            raise MekoError(f"memory_promote: {memory_id} was not promoted")

    def approved(self, case: str, agent: str, question: str) -> list[str]:
        """Approved knowledge only. An unapproved learning, or an uploaded file, never clears a lead."""
        reply = self.call("knowledgebase_search", conversation_id=case, agent_id=agent,
                          query=question, limit=20)
        return [hit["chunk_text"] for hit in reply["results"]
                if (hit.get("metadata_filters") or {}).get("source") == "memory"]


class NoSharedMemory:
    """The same agents with nothing shared: the other half of the comparison."""

    def __init__(self):
        self._cases = itertools.count(1)

    def open_case(self, agent, title):
        return f"unshared-{next(self._cases)}"

    def record(self, *_):
        pass

    def keep_file(self, *_):
        pass

    def approved(self, *_):
        return []
