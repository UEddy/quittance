"""The language model the investigator, the sealer and the second auditor think with.

Gemma 4 12B runs on this machine through llama.cpp. No key, no account, nothing sent anywhere. Answers are held to a JSON
schema, the temperature is zero, and every answer is kept with a digest of what was asked. Set QUITTANCE_ANSWERS to a file
of kept answers and the whole audit can be repeated without the model: a question that isn't in the file is an error,
never a guess.
"""
import hashlib
import json
import os
import time
from pathlib import Path

NAME = "gemma-4-12b-it-qat-q4_0"
SOURCE = "https://huggingface.co/google/gemma-4-12B-it-qat-q4_0-gguf"
REVISION = "29d097773436b69ff9feafd636ab4cf873786537"
SHA256 = "93567e57a8fe10b23569b9d9ec38cd005deedf71e29477c421a4b83f418a538b"


class NoAnswer(RuntimeError):
    """The model can't be asked, or gave nothing that can be read."""


def digest(system: str, asked: str, schema: dict) -> str:
    return hashlib.sha256(json.dumps([NAME, system, asked, schema], sort_keys=True).encode()).hexdigest()[:20]


class Model:
    def __init__(self, path: str | None = None, answers: str | None = None, keep: str | None = None):
        self.path = path or os.environ.get("QUITTANCE_MODEL")
        given = answers or os.environ.get("QUITTANCE_ANSWERS")
        self.kept = {}
        if given:
            for line in Path(given).read_text(encoding="utf-8").splitlines():
                answer = json.loads(line)
                self.kept[answer["asked"]] = answer
        self.keep = Path(keep) if keep else None
        if self.keep and self.keep.exists():
            for line in self.keep.read_text(encoding="utf-8").splitlines():
                answer = json.loads(line)
                self.kept[answer["asked"]] = answer
        self._llm = None

    def about(self) -> dict:
        return {"name": NAME, "source": SOURCE, "revision": REVISION, "sha256": SHA256}

    def _load(self):
        if not self.path:
            raise NoAnswer("Set QUITTANCE_MODEL to the model file, or QUITTANCE_ANSWERS to a file of kept answers.")
        from llama_cpp import Llama
        self._llm = Llama(self.path, n_ctx=4096, n_threads=os.cpu_count(), seed=1, verbose=False)

    def ask(self, system: str, asked: str, schema: dict, room: int = 500) -> dict:
        """One question. Returns {asked, said, prompt_tokens, answer_tokens, ms}; `said` follows the schema."""
        key = digest(system, asked, schema)
        if key in self.kept:
            return {**self.kept[key], "kept": True}     # the same question, answered before: say so in the trace
        if not self._llm:
            self._load()
        began = time.perf_counter()
        reply = self._llm.create_chat_completion(
            [{"role": "system", "content": system}, {"role": "user", "content": asked}],
            response_format={"type": "json_object", "schema": schema}, temperature=0, max_tokens=room)
        try:
            said = json.loads(reply["choices"][0]["message"]["content"])
        except json.JSONDecodeError as error:
            raise NoAnswer(f"The answer was cut off or malformed: {error}") from None
        answer = {"asked": key, "said": said, "prompt_tokens": reply["usage"]["prompt_tokens"],
                  "answer_tokens": reply["usage"]["completion_tokens"],
                  "ms": round((time.perf_counter() - began) * 1000)}
        self.kept[key] = answer
        if self.keep:
            with self.keep.open("a", encoding="utf-8") as f:
                f.write(json.dumps(answer, ensure_ascii=False) + "\n")
        return answer
