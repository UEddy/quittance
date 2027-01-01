"""Everything Quittance asks of Meko. It is the only store: this file holds no cache of what was learned.

  open_case              conversation_create          one case to a lead and agent. Opened again, it is the same case
  record                 conversation_add_message     the answer, its reasoning and plan, and every step behind them
  keep_file, file        artifact_put, artifact_get   the lead, its published rows and the query that found them
  propose                memory_add                   a new reason. Only the agent that wrote it can see it
  approve                memory_promote               the same reason, sealed, in the knowledge every agent searches
  approved, passages     knowledgebase_search         sealed reasons, and passages of the government's own notes
  cases, turns           conversation_list, _get      what a run has decided, for resuming, replays and reports

The published records stay in Postgres. An agent takes a reason from here and tests it there.
"""
import base64
import itertools
import json
import os
import urllib.request
from typing import NamedTuple


class MekoError(RuntimeError):
    pass


class Found(NamedTuple):
    """One approved record, as a search returned it."""
    text: str
    memory: str | None = None
    score: float | None = None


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

    def open_case(self, agent: str, title: str, run: str = "", about: dict | None = None) -> str:
        """The same run, agent and subject give the same case, so a run that stopped can carry on in it."""
        extra = {"run_id": run, "session_id": f"{run}/{agent}/{about['key']}"} if run else {}
        return self.call("conversation_create", agent_id=agent, title=title[:120],
                         metadata=json.dumps(about or {}), **extra)["id"]

    def record(self, case: str, agent: str, asked: str, answered: str, reasoning: str, plan: list[str],
               kept: dict | None = None):
        """One turn. `kept` holds its steps. The case and the kind of turn make it one turn however often it is sent."""
        kept = kept or {}
        self.call("conversation_add_message", conversation_id=case, agent_id=agent, input=asked, output=answered,
                  reasoning=reasoning, plan=plan, metadata=json.dumps(kept), seed=f"{case}/{kept.get('kind', asked)}/{kept.get('again', '')}")

    def keep_file(self, case: str, agent: str, name: str, value: dict) -> str:
        return self.call("artifact_put", conversation_id=case, agent_id=agent, filename=name,
                         content_type="application/json",
                         content_base64=base64.b64encode(json.dumps(value, indent=1).encode()).decode())["content_hash"]

    def file(self, case: str, agent: str, content_hash: str) -> dict:
        reply = self.call("artifact_get", conversation_id=case, agent_id=agent, content_hash=content_hash)
        return json.loads(base64.b64decode(reply["content_base64"]))

    def cases(self, run: str = "") -> list[dict]:
        """Every case of one run, or of every run in this datapack, without its turns."""
        found, offset = {}, 0
        while True:
            reply = self.call("conversation_list", limit=200, offset=offset)
            found |= {c["id"]: c for c in reply["conversations"] if not run or c["run_id"] == run}
            if not reply["has_more"]:
                return list(found.values())
            offset += 200

    def turns(self, case: str, agent: str) -> list[dict]:
        return self.call("conversation_get", conversation_id=case, agent_id=agent, include_messages=True)["messages"]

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

    def approved(self, case: str, agent: str, question: str) -> list[Found]:
        """Approved knowledge only. An unapproved learning, or an uploaded file, never clears a lead."""
        reply = self.call("knowledgebase_search", conversation_id=case, agent_id=agent,
                          query=question, limit=20)
        return [Found(hit["chunk_text"], hit["metadata_filters"].get("memory_id"), hit.get("rerank_score"))
                for hit in reply["results"] if (hit.get("metadata_filters") or {}).get("source") == "memory"]


    def passages(self, case: str, agent: str, question: str, limit: int = 20) -> list[dict]:
        """What the library's documents say. Meko puts each document's name at the top of every passage it returns."""
        reply = self.call("knowledgebase_search", conversation_id=case, agent_id=agent, query=question, limit=limit)
        found = []
        for hit in reply["results"]:
            first, _, rest = hit["chunk_text"].partition("\n")
            if first.startswith("Document: "):
                found.append({"note": first.removeprefix("Document: ").strip(), "text": rest.removeprefix("Section: ").strip(),
                              "score": hit.get("rerank_score")})
        return found


class NoSharedMemory:
    """The same agents with nothing shared."""

    def __init__(self):
        self._cases = itertools.count(1)

    def open_case(self, *_):
        return f"unshared-{next(self._cases)}"

    def record(self, *_):
        pass

    def keep_file(self, *_):
        return None

    def approved(self, *_):
        return []
