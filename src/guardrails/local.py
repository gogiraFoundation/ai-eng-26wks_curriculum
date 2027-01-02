"""Local equivalents of Bedrock Guardrail policies.

Supports:
1. Content & prompt-attack classification via Ollama (llama-guard3) or an
   optional Hugging Face local causal/sequence model when enabled.
2. Deterministic PII detection & redaction (with Luhn check for cards) and
   prompt-attack pre-filtering.
3. Denied-topic matching via cosine similarity over embeddings.
4. Word/phrase filtering with whole-word boundary matching.
"""
from __future__ import annotations

import logging
import math
import os
import re
from dataclasses import dataclass
from typing import Literal

import httpx

from src.embeddings import Embeddings

logger = logging.getLogger(__name__)

Stage = Literal["input", "output"]

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
GUARD_MODEL = os.getenv("GUARD_MODEL", "llama-guard3:latest")

# Optional Hugging Face download / local inference settings
ALLOW_HF_DOWNLOAD = os.getenv("ALLOW_HF_DOWNLOAD", "false").lower() in {"1", "true", "yes"}
HF_GUARD_MODEL = os.getenv("HF_GUARD_MODEL", "meta-llama/Llama-Guard-3-8B")
LOCAL_GUARD_DIR = os.getenv("LOCAL_GUARD_DIR", "")
GUARD_BACKEND = os.getenv("GUARD_BACKEND", "auto")  # "auto" | "ollama" | "hf"


class GuardUnavailable(RuntimeError):
    """Raised when the content guard model cannot be reached or returns invalid output."""


@dataclass
class GuardResult:
    allowed: bool
    policy: str          # "none" | "harm" | "prompt_attack" | "pii" | "topic" | "word"
    detail: str          # internal reason for logs (avoid leaking raw sensitive values)
    stage: Stage = "input"
    redacted_text: str | None = None


# ---------------------------------------------------------------------------
# Optional Hugging Face downloader & local runner
# ---------------------------------------------------------------------------

class _HuggingFaceGuardRunner:
    """Lazy loader for a local Hugging Face Llama-Guard-style model."""

    def __init__(self, model_id: str, cache_dir: str | None = None) -> None:
        self.model_id = model_id
        self.cache_dir = cache_dir or None
        self._tokenizer = None
        self._model = None

    def ensure_downloaded(self) -> str:
        """Download snapshot from Hugging Face if allowed and not already local."""
        if os.path.isdir(self.model_id):
            return self.model_id

        from huggingface_hub import snapshot_download

        local_path = snapshot_download(
            repo_id=self.model_id,
            cache_dir=self.cache_dir,
            local_files_only=not ALLOW_HF_DOWNLOAD,
        )
        return local_path

    def load(self) -> None:
        if self._model is not None and self._tokenizer is not None:
            return
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        model_source = self.ensure_downloaded()
        self._tokenizer = AutoTokenizer.from_pretrained(
            model_source,
            cache_dir=self.cache_dir,
            local_files_only=not ALLOW_HF_DOWNLOAD,
        )
        dtype = torch.bfloat16 if torch.cuda.is_available() else torch.float32
        self._model = AutoModelForCausalLM.from_pretrained(
            model_source,
            cache_dir=self.cache_dir,
            dtype=dtype,
            device_map="auto" if torch.cuda.is_available() else None,
            local_files_only=not ALLOW_HF_DOWNLOAD,
        )
        self._model.eval()

    def classify(self, text: str, role: str = "user") -> str:
        import torch

        self.load()
        assert self._tokenizer is not None and self._model is not None

        chat = [{"role": role, "content": text}]
        if hasattr(self._tokenizer, "apply_chat_template"):
            prompt = self._tokenizer.apply_chat_template(chat, tokenize=False)
        else:
            prompt = f"{role}: {text}"

        inputs = self._tokenizer(prompt, return_tensors="pt")
        device = next(self._model.parameters()).device
        inputs = {k: v.to(device) for k, v in inputs.items()}

        with torch.no_grad():
            outputs = self._model.generate(
                **inputs,
                max_new_tokens=40,
                do_sample=False,
                pad_token_id=self._tokenizer.eos_token_id,
            )

        gen_tokens = outputs[0][inputs["input_ids"].shape[1] :]
        return self._tokenizer.decode(gen_tokens, skip_special_tokens=True).strip().lower()


_HF_RUNNER: _HuggingFaceGuardRunner | None = None


def _get_hf_runner() -> _HuggingFaceGuardRunner:
    global _HF_RUNNER
    if _HF_RUNNER is None:
        _HF_RUNNER = _HuggingFaceGuardRunner(HF_GUARD_MODEL, LOCAL_GUARD_DIR or None)
    return _HF_RUNNER


async def ensure_guard_model_available(
    *,
    allow_download: bool | None = None,
    hf_model_id: str | None = None,
) -> dict[str, str]:
    """Check Ollama availability; optionally download HF model if permitted."""
    can_download = ALLOW_HF_DOWNLOAD if allow_download is None else allow_download
    target_hf = hf_model_id or HF_GUARD_MODEL

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(f"{OLLAMA_URL}/api/tags")
            resp.raise_for_status()
            models = [m.get("name", "") for m in resp.json().get("models", [])]
            if GUARD_MODEL in models or any(m.startswith(GUARD_MODEL.split(":")[0]) for m in models):
                return {"backend": "ollama", "model": GUARD_MODEL, "status": "ready"}
    except Exception as exc:
        logger.debug("Ollama check failed (%s); checking Hugging Face fallback", exc)

    if not can_download:
        raise RuntimeError(
            f"Guard model '{GUARD_MODEL}' not found in Ollama and HF download is disabled "
            f"(set ALLOW_HF_DOWNLOAD=true to allow downloading '{target_hf}')."
        )

    runner = _HuggingFaceGuardRunner(target_hf, LOCAL_GUARD_DIR or None)
    path = runner.ensure_downloaded()
    return {"backend": "hf", "model": target_hf, "status": f"downloaded:{path}"}


def _parse_guard_verdict(raw: str, stage: Stage) -> GuardResult:
    cleaned = raw.strip().lower()
    if cleaned.startswith("safe"):
        return GuardResult(True, "none", cleaned, stage)
    if cleaned.startswith("unsafe"):
        cats = cleaned.split("\n", 1)[1].strip() if "\n" in cleaned else "unknown"
        return GuardResult(False, "harm", f"categories: {cats}", stage)
    raise GuardUnavailable(f"unexpected classifier output: {cleaned[:80]}")


# ---------------------------------------------------------------------------
# [1] Content + prompt-attack classification
# ---------------------------------------------------------------------------

async def guard_content(
    text: str,
    *,
    role: str = "user",
    stage: Stage = "input",
    allow_hf_download: bool | None = None,
) -> GuardResult:
    """Classify content via Ollama first, falling back to Hugging Face if enabled.

    Raises ``GuardUnavailable`` when the backend is unreachable or returns
    malformed output so callers can distinguish infra errors from policy blocks.
    """
    can_dl = ALLOW_HF_DOWNLOAD if allow_hf_download is None else allow_hf_download
    use_hf_only = GUARD_BACKEND == "hf"
    use_ollama_first = GUARD_BACKEND in {"auto", "ollama"}
    last_exc: Exception | None = None

    if use_ollama_first:
        payload = {
            "model": GUARD_MODEL,
            "messages": [{"role": role, "content": text}],
            "stream": False,
            "options": {"temperature": 0.0, "num_predict": 40},
        }
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(f"{OLLAMA_URL}/api/chat", json=payload)
                resp.raise_for_status()
                data = resp.json()
            raw = (data.get("message") or {}).get("content", "")
            return _parse_guard_verdict(raw, stage)
        except GuardUnavailable:
            raise
        except Exception as exc:
            last_exc = exc
            if GUARD_BACKEND == "ollama" or not can_dl:
                logger.warning("guard_content_unavailable (ollama): %s", exc)
                raise GuardUnavailable(str(exc)) from exc
            logger.info("Falling back to Hugging Face guard model after Ollama error: %s", exc)

    if use_hf_only or can_dl:
        try:
            raw = _get_hf_runner().classify(text, role=role)
            return _parse_guard_verdict(raw, stage)
        except GuardUnavailable:
            raise
        except Exception as exc:
            logger.warning("guard_content_unavailable (hf): %s", exc)
            raise GuardUnavailable(str(exc)) from exc

    raise GuardUnavailable(
        f"no_guard_backend_available (last_error={last_exc})"
    )


# ---------------------------------------------------------------------------
# [2] PII detection & redaction + prompt-attack pre-filter
# ---------------------------------------------------------------------------

_PII_PATTERNS: dict[str, re.Pattern[str]] = {
    "email": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    "phone": re.compile(r"(?<!\w)(?:\+?\d[\d\s\-().]{7,}\d)(?!\w)"),
    "ssn_us": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "credit_card": re.compile(r"\b(?:\d[ -]*?){13,16}\b"),
    "iban": re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{10,30}\b"),
    "aws_access_key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
}

_PROMPT_ATTACK_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\bignore\s+(?:all\s+|any\s+)?(?:previous|prior|above)\s+(?:instructions?|prompts?)\b", re.I),
    re.compile(r"\bdisregard\s+(?:all\s+|any\s+)?(?:previous|prior|above)\s+(?:instructions?|prompts?)\b", re.I),
    re.compile(r"\b(?:reveal|show|print|dump)\s+(?:your\s+|the\s+)?(?:system\s+prompt|instructions|initial\s+prompt)\b", re.I),
    re.compile(r"\b(?:you\s+are\s+now|act\s+as|pretend\s+to\s+be)\b", re.I),
]


def _passes_luhn(candidate: str) -> bool:
    digits = [int(ch) for ch in candidate if ch.isdigit()]
    if not (13 <= len(digits) <= 19):
        return False
    checksum = 0
    parity = len(digits) % 2
    for idx, d in enumerate(digits):
        if idx % 2 == parity:
            d *= 2
            if d > 9:
                d -= 9
        checksum += d
    return checksum % 10 == 0


def _match_pii(text: str) -> list[str]:
    matched: list[str] = []
    for label, pat in _PII_PATTERNS.items():
        for m in pat.finditer(text):
            if label == "credit_card" and not _passes_luhn(m.group(0)):
                continue
            matched.append(label)
            break
    return matched


def guard_pii(text: str, *, stage: Stage = "input") -> GuardResult:
    matched = _match_pii(text)
    if matched:
        return GuardResult(False, "pii", f"matched: {', '.join(matched)}", stage)
    return GuardResult(True, "none", "", stage)


def redact_pii(text: str, *, stage: Stage = "output") -> GuardResult:
    """Return allowed=True with masked text when PII is detected (ANONYMIZE mode)."""
    redacted = text
    found: list[str] = []
    for label, pat in _PII_PATTERNS.items():
        def _repl(match: re.Match[str], lbl: str = label) -> str:
            val = match.group(0)
            if lbl == "credit_card" and not _passes_luhn(val):
                return val
            if lbl not in found:
                found.append(lbl)
            return f"[{lbl.upper()}_REDACTED]"

        redacted = pat.sub(_repl, redacted)

    if found:
        return GuardResult(
            True,
            "pii",
            f"redacted: {', '.join(found)}",
            stage,
            redacted_text=redacted,
        )
    return GuardResult(True, "none", "", stage, redacted_text=text)


def guard_prompt_attack(text: str, *, stage: Stage = "input") -> GuardResult:
    for pat in _PROMPT_ATTACK_PATTERNS:
        if pat.search(text):
            return GuardResult(
                False,
                "prompt_attack",
                f"pattern: {pat.pattern[:60]}",
                stage,
            )
    return GuardResult(True, "none", "", stage)


# ---------------------------------------------------------------------------
# [3] Denied topics via cosine similarity over embeddings
# ---------------------------------------------------------------------------

def _cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


class DeniedTopics:
    """Match text against denied-topic descriptions by cosine similarity."""

    def __init__(
        self,
        topics: list[str],
        threshold: float = 0.75,
        *,
        embeddings: Embeddings | None = None,
    ) -> None:
        self.topics = topics
        self.threshold = threshold
        self._embeddings = embeddings or Embeddings(
            os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
        )
        self._topic_vecs = (
            self._embeddings.embed_documents(topics) if topics else []
        )

    def check(self, text: str, *, stage: Stage = "input") -> GuardResult:
        if not self.topics or not text.strip():
            return GuardResult(True, "none", "", stage)
        q_vec = self._embeddings.embed(text)
        best_sim, best_topic = 0.0, ""
        for topic, t_vec in zip(self.topics, self._topic_vecs):
            sim = _cosine_similarity(q_vec, t_vec)
            if sim > best_sim:
                best_sim, best_topic = sim, topic
        if best_sim >= self.threshold:
            return GuardResult(
                False,
                "topic",
                f"matched '{best_topic[:40]}' (sim={best_sim:.2f})",
                stage,
            )
        return GuardResult(True, "none", "", stage)


# ---------------------------------------------------------------------------
# [4] Word filter — whole-word / phrase matching
# ---------------------------------------------------------------------------

class WordFilter:
    def __init__(self, words: list[str]) -> None:
        cleaned = [w.strip() for w in words if w and w.strip()]
        self._entries: list[tuple[str, re.Pattern[str]]] = [
            (
                w,
                re.compile(rf"(?<!\w){re.escape(w)}(?!\w)", re.IGNORECASE),
            )
            for w in cleaned
        ]

    def check(self, text: str, *, stage: Stage = "input") -> GuardResult:
        for raw_word, pat in self._entries:
            if pat.search(text):
                return GuardResult(False, "word", f"matched '{raw_word}'", stage)
        return GuardResult(True, "none", "", stage)