"""Persistent ACL-aware ChromaDB + BM25 retrieval with RRF fusion."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import warnings
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Protocol, Sequence

from rank_bm25 import BM25Okapi

try:
    from .eval_recall import (
        DEFAULT_ROLES,
        evaluate_recall,
        load_acl_policy,
        load_chunks,
        load_gold,
        tokenize,
    )
except ImportError:
    from eval_recall import (
        DEFAULT_ROLES,
        evaluate_recall,
        load_acl_policy,
        load_chunks,
        load_gold,
        tokenize,
    )


DEFAULT_MODEL_ID = "Qwen/Qwen3-Embedding-0.6B"
CHUNK_METADATA_KEYS = {
    "chunk_id",
    "document_id",
    "source",
    "content_type",
    "section",
    "start_line",
    "end_line",
    "allowed_roles",
}
CHUNK_KEYS = CHUNK_METADATA_KEYS | {"text"}


class Embedder(Protocol):
    model_id: str

    def encode(self, texts: Sequence[str]) -> Sequence[Sequence[float]]:
        ...


class Reranker(Protocol):
    def score(self, query: str, passages: Sequence[str]) -> Sequence[float]:
        ...


RERANKER_MODEL_ID = "Qwen/Qwen3-Reranker-0.6B"
DEFAULT_RERANKER_MODEL_PATH = (
    Path(__file__).resolve().parent
    / "data_index"
    / "experiment_models"
    / "qwen3-reranker-0.6B"
)


def _select_embedding_device() -> tuple[str, str]:
    import torch

    if torch.cuda.is_available():
        return "cuda", torch.cuda.get_device_name(0)
    return "cpu", "CPU"


class Qwen3Embedder:
    """Load Qwen locally on CUDA when available and normalize its output vectors."""

    def __init__(self, model_id: str = DEFAULT_MODEL_ID) -> None:
        from sentence_transformers import SentenceTransformer

        self.model_id = model_id
        requested_device, self.device_name = _select_embedding_device()
        self._model = SentenceTransformer(
            model_id,
            local_files_only=True,
            trust_remote_code=False,
            device=requested_device,
        )
        self.device = str(self._model.device)
        if requested_device == "cuda" and not self.device.startswith("cuda"):
            raise RuntimeError(
                f"CUDA is available but Qwen loaded on {self.device!r}"
            )

    def encode(self, texts: Sequence[str]) -> Sequence[Sequence[float]]:
        return self._encode(texts)

    def encode_queries(self, texts: Sequence[str]) -> Sequence[Sequence[float]]:
        instructed = [
            "Instruct: Given a question, retrieve relevant passages that answer the question\n"
            f"Query: {text}"
            for text in texts
        ]
        return self._encode(instructed)

    def _encode(self, texts: Sequence[str]) -> Sequence[Sequence[float]]:
        vectors = self._model.encode(
            list(texts),
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
            device=self.device,
            batch_size=4 if self.device.startswith("cuda") else 32,
        )
        return vectors.tolist()


class Qwen3Reranker:
    """Score passages with Qwen's documented yes/no chat-template format."""

    batch_size = 2

    def __init__(
        self,
        model_id: str = RERANKER_MODEL_ID,
        device: str | None = None,
    ) -> None:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        if device is None:
            device, _ = _select_embedding_device()
        self._tokenizer = AutoTokenizer.from_pretrained(
            model_id,
            local_files_only=True,
            padding_side="left",
            trust_remote_code=False,
        )
        self._model = AutoModelForCausalLM.from_pretrained(
            model_id,
            local_files_only=True,
            trust_remote_code=False,
            dtype=torch.float16,
        ).to(device).eval()
        self._device = device
        self._max_length = 8192
        prefix = (
            "<|im_start|>system\n"
            "Judge whether the Document meets the requirements based on the Query "
            "and the Instruct provided. Note that the answer can only be \"yes\" "
            "or \"no\".<|im_end|>\n<|im_start|>user\n"
        )
        suffix = (
            "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
        )
        self._prefix_tokens = self._tokenizer.encode(
            prefix,
            add_special_tokens=False,
        )
        self._suffix_tokens = self._tokenizer.encode(
            suffix,
            add_special_tokens=False,
        )
        self._true_token_id = self._tokenizer.convert_tokens_to_ids("yes")
        self._false_token_id = self._tokenizer.convert_tokens_to_ids("no")
        self._instruction = (
            "Given a web search query, retrieve relevant passages that answer the query"
        )

    def score(self, query: str, passages: Sequence[str]) -> Sequence[float]:
        import torch

        scores: list[float] = []
        token_limit = (
            self._max_length
            - len(self._prefix_tokens)
            - len(self._suffix_tokens)
        )
        batch_size = self.batch_size
        for offset in range(0, len(passages), batch_size):
            pairs = [
                (
                    f"<Instruct>: {self._instruction}\n"
                    f"<Query>: {query}\n"
                    f"<Document>: {passage}"
                )
                for passage in passages[offset:offset + batch_size]
            ]
            tokenized = self._tokenizer(
                pairs,
                padding=False,
                truncation="longest_first",
                return_attention_mask=False,
                max_length=token_limit,
            )
            features = [
                {
                    "input_ids": (
                        self._prefix_tokens
                        + input_ids
                        + self._suffix_tokens
                    )
                }
                for input_ids in tokenized["input_ids"]
            ]
            inputs = self._tokenizer.pad(
                features,
                padding=True,
                return_tensors="pt",
            )
            inputs = {
                key: value.to(self._device)
                for key, value in inputs.items()
            }
            with torch.inference_mode():
                logits = self._model(
                    **inputs,
                    use_cache=False,
                    logits_to_keep=1,
                ).logits[:, -1, :]
                yes_no_logits = torch.stack(
                    (
                        logits[:, self._false_token_id],
                        logits[:, self._true_token_id],
                    ),
                    dim=1,
                )
                scores.extend(
                    torch.softmax(yes_no_logits, dim=1)[:, 1].tolist()
                )
        return scores


@dataclass(frozen=True)
class SearchResult:
    chunk: dict
    rrf_score: float
    vector_rank: int | None
    bm25_rank: int | None
    vector_score: float | None = None
    bm25_score: float | None = None


def _source_key(value: str) -> str:
    source = value.replace("\\", "/").strip("/")
    if (
        not source
        or source.startswith("/")
        or any(part in {".", ".."} for part in source.split("/"))
    ):
        raise ValueError(f"invalid relative source path: {value!r}")
    return source


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _canonical_hash(value: object) -> str:
    encoded = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _write_json_atomic(path: Path, data: object) -> None:
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(
        json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def _validated_roles(value: object, label: str) -> set[str]:
    if not isinstance(value, list) or any(
        not isinstance(role, str) or not role for role in value
    ):
        raise ValueError(f"{label}: allowed_roles must be a list of role names")
    roles = set(value)
    if len(roles) != len(value):
        raise ValueError(f"{label}: duplicate ACL role")
    return roles


def _roles_for_source(source: str, policy: dict[str, set[str]]) -> set[str]:
    normalized = _source_key(source)
    matching = [
        (prefix, roles)
        for prefix, roles in policy.items()
        if normalized == prefix or normalized.startswith(prefix + "/")
    ]
    if not matching:
        return set()
    longest = max(len(prefix) for prefix, _ in matching)
    specific = [roles for prefix, roles in matching if len(prefix) == longest]
    if any(roles != specific[0] for roles in specific[1:]):
        return set()
    return set(specific[0])


def _validate_chunk(chunk: object, position: int) -> dict:
    label = f"chunk {position}"
    if not isinstance(chunk, dict) or set(chunk) != CHUNK_KEYS:
        raise ValueError(f"{label}: expected text and exactly eight metadata fields")
    if not isinstance(chunk["text"], str) or not chunk["text"].strip():
        raise ValueError(f"{label}: text must be a non-empty string")
    for field in ("chunk_id", "document_id", "content_type", "section"):
        if not isinstance(chunk[field], str) or not chunk[field]:
            raise ValueError(f"{label}: {field} must be a non-empty string")
    chunk["source"] = _source_key(chunk["source"])
    for field in ("start_line", "end_line"):
        number = chunk[field]
        if isinstance(number, bool) or not isinstance(number, int) or number < 1:
            raise ValueError(f"{label}: {field} must be a positive integer")
    if chunk["end_line"] < chunk["start_line"]:
        raise ValueError(f"{label}: reversed source line range")
    chunk["allowed_roles"] = sorted(_validated_roles(chunk["allowed_roles"], label))
    return chunk


def _validate_embeddings(
    texts: Sequence[str],
    embedder: Embedder,
    query: bool = False,
) -> list[list[float]]:
    query_encoder = getattr(embedder, "encode_queries", None)
    vectors = query_encoder(texts) if query and callable(query_encoder) else embedder.encode(texts)
    if len(vectors) != len(texts):
        raise ValueError("embedder returned a different number of vectors than texts")
    normalized: list[list[float]] = []
    dimensions: int | None = None
    for index, vector in enumerate(vectors):
        values = [float(value) for value in vector]
        if not values or any(not math.isfinite(value) for value in values):
            raise ValueError(f"embedding {index} is empty or contains non-finite values")
        if dimensions is None:
            dimensions = len(values)
        elif len(values) != dimensions:
            raise ValueError("embedding dimensions are inconsistent")
        normalized.append(values)
    return normalized


def _role_slug(role: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]", "_", role)
    if not slug:
        raise ValueError(f"invalid role name: {role!r}")
    return slug.lower()


def _chunk_signature(chunk: dict) -> tuple:
    return (
        _source_key(chunk["source"]),
        chunk["start_line"],
        chunk["end_line"],
        chunk["text"],
        chunk["section"],
        chunk["content_type"],
    )


class HybridSearchIndex:
    """Persisted role-partitioned vector and lexical indexes."""

    def __init__(
        self,
        persist_directory: str | Path,
        acl_policy_path: str | Path,
        model_id: str = DEFAULT_MODEL_ID,
        embedder: Embedder | None = None,
        rrf_k: int = 60,
        candidate_k: int = 50,
        reranker: Reranker | None = None,
        reranker_model_id: str = RERANKER_MODEL_ID,
    ) -> None:
        if rrf_k < 1 or candidate_k < 1:
            raise ValueError("rrf_k and candidate_k must be positive")
        self.persist_directory = Path(persist_directory)
        self.persist_directory.mkdir(parents=True, exist_ok=True)
        self.acl_policy_path = Path(acl_policy_path)
        self.policy = load_acl_policy(self.acl_policy_path)
        self.model_id = getattr(embedder, "model_id", model_id)
        self._embedder = embedder
        self.rrf_k = rrf_k
        self.candidate_k = candidate_k
        self._reranker = reranker
        self._reranker_model_id = reranker_model_id
        self._reranker_checked = reranker is not None
        self.manifest_path = self.persist_directory / "index_manifest.json"
        self._manifest: dict | None = None
        self._role_data: dict[str, dict] = {}
        self._bm25_indexes: dict[str, BM25Okapi] = {}
        self._chroma_client: Any | None = None

    def _get_embedder(self) -> Embedder:
        if self._embedder is None:
            self._embedder = Qwen3Embedder(self.model_id)
        return self._embedder

    def _client(self) -> Any:
        import chromadb

        if self._chroma_client is not None:
            return self._chroma_client

        chroma_path = self.persist_directory / "chroma"
        chroma_path.mkdir(parents=True, exist_ok=True)
        self._chroma_client = chromadb.PersistentClient(path=str(chroma_path))
        return self._chroma_client

    def close(self) -> None:
        """Release the persistent ChromaDB client and its file handles."""
        client, self._chroma_client = self._chroma_client, None
        if client is not None:
            client.close()

    def _validate_acl_metadata(self, chunks: Sequence[dict]) -> None:
        for position, chunk in enumerate(chunks):
            actual_roles = _roles_for_source(chunk["source"], self.policy)
            indexed_roles = set(chunk["allowed_roles"])
            if not actual_roles:
                raise ValueError(
                    f"chunk {position}: ACL is missing or ambiguous for {chunk['source']}"
                )
            if indexed_roles != actual_roles:
                raise ValueError(
                    f"chunk {position}: ACL metadata does not match policy for "
                    f"{chunk['source']}"
                )

    def build(self, chunks_path: str | Path) -> dict:
        """Build a new generation without modifying the source chunks file."""
        self.policy = load_acl_policy(self.acl_policy_path)
        path = Path(chunks_path)
        chunks = [
            _validate_chunk(chunk, position)
            for position, chunk in enumerate(load_chunks(path))
        ]
        if not chunks:
            raise ValueError("cannot build an index with no chunks")
        chunk_ids = [chunk["chunk_id"] for chunk in chunks]
        if len(set(chunk_ids)) != len(chunk_ids):
            raise ValueError("chunk_id values must be unique")
        self._validate_acl_metadata(chunks)

        chunks_sha256 = _canonical_hash(chunks)
        policy_sha256 = _sha256_file(self.acl_policy_path)
        generation = _canonical_hash({
            "chunks_sha256": chunks_sha256,
            "policy_sha256": policy_sha256,
            "model_id": self.model_id,
        })[:24]
        roles = sorted({role for role_set in self.policy.values() for role in role_set})
        slugs = [_role_slug(role) for role in roles]
        if len(set(slugs)) != len(slugs):
            raise ValueError("ACL role names collide after collection-name normalization")

        if self.manifest_path.is_file():
            existing_manifest = json.loads(
                self.manifest_path.read_text(encoding="utf-8")
            )
            if (
                existing_manifest.get("generation") == generation
                and existing_manifest.get("chunks_sha256") == chunks_sha256
                and existing_manifest.get("policy_sha256") == policy_sha256
                and existing_manifest.get("model_id") == self.model_id
            ):
                self.load()
                return self._manifest

        client = self._client()
        embeddings = self._embed_incrementally([chunk["text"] for chunk in chunks])
        role_collections: dict[str, str] = {}
        role_data: dict[str, dict] = {}

        for role, slug in zip(roles, slugs):
            collection_name = f"ilia_{generation}_{slug}"
            collection = client.get_or_create_collection(
                name=collection_name,
                metadata={"hnsw:space": "cosine"},
            )
            visible_indices = [
                index for index, chunk in enumerate(chunks)
                if role in chunk["allowed_roles"]
            ]
            if visible_indices:
                collection.upsert(
                    ids=[chunks[index]["chunk_id"] for index in visible_indices],
                    embeddings=[embeddings[index] for index in visible_indices],
                    documents=[chunks[index]["text"] for index in visible_indices],
                    metadatas=[
                        self._chroma_metadata(chunks[index])
                        for index in visible_indices
                    ],
                )

            current_ids = {chunks[index]["chunk_id"] for index in visible_indices}
            existing = collection.get(include=["metadatas"])
            stale_ids = [chunk_id for chunk_id in existing["ids"] if chunk_id not in current_ids]
            if stale_ids:
                collection.delete(ids=stale_ids)

            role_chunks = [chunks[index] for index in visible_indices]
            tokens = [tokenize(chunk["text"]) for chunk in role_chunks]
            role_file = f"bm25_{generation}_{slug}.json"
            role_payload = {
                "generation": generation,
                "role": role,
                "chunks": role_chunks,
                "tokens": tokens,
            }
            _write_json_atomic(self.persist_directory / role_file, role_payload)
            role_data[role] = role_payload
            role_collections[role] = collection_name

        role_files = {
            role: {
                "path": f"bm25_{generation}_{_role_slug(role)}.json",
                "sha256": _sha256_file(
                    self.persist_directory / f"bm25_{generation}_{_role_slug(role)}.json"
                ),
            }
            for role in roles
        }
        manifest = {
            "version": 1,
            "generation": generation,
            "model_id": self.model_id,
            "chunks_sha256": chunks_sha256,
            "policy_sha256": policy_sha256,
            "roles": roles,
            "collections": role_collections,
            "bm25_files": role_files,
            "rrf_k": self.rrf_k,
            "candidate_k": self.candidate_k,
        }
        _write_json_atomic(self.manifest_path, manifest)
        self._remove_old_generations(manifest)
        self._manifest = manifest
        self._role_data = role_data
        self._bm25_indexes = {
            role: BM25Okapi(payload["tokens"])
            for role, payload in role_data.items()
            if any(payload["tokens"])
        }
        return manifest

    @property
    def _vector_cache_path(self) -> Path:
        return self.persist_directory / "embeddings_cache.npz"

    def _embed_incrementally(self, texts: Sequence[str]) -> list[list[float]]:
        """Encode only texts absent from the vector cache written by the previous build."""
        import numpy as np

        keys = [hashlib.sha256(text.encode("utf-8")).hexdigest() for text in texts]
        known: dict[str, list[float]] = {}
        if self._vector_cache_path.is_file():
            try:
                with np.load(self._vector_cache_path, allow_pickle=False) as cache:
                    if str(cache["model_id"]) == self.model_id:
                        known = dict(zip(cache["keys"].tolist(), cache["vectors"].tolist()))
            except (OSError, ValueError, KeyError, zipfile.BadZipFile):
                known = {}
        missing = {key: text for key, text in zip(keys, texts) if key not in known}
        if missing:
            encoded = _validate_embeddings(list(missing.values()), self._get_embedder())
            known.update(zip(missing, encoded))
        vectors = [known[key] for key in keys]
        if len({len(vector) for vector in vectors}) > 1:
            raise ValueError("embedding dimensions are inconsistent")
        self.persist_directory.mkdir(parents=True, exist_ok=True)
        temporary = self._vector_cache_path.with_suffix(".tmp.npz")
        np.savez(
            temporary,
            model_id=np.array(self.model_id),
            keys=np.array(keys),
            vectors=np.array(vectors, dtype=np.float32),
        )
        temporary.replace(self._vector_cache_path)
        return vectors

    def _get_reranker(self) -> Reranker | None:
        if self._reranker_checked:
            return self._reranker
        self._reranker_checked = True
        model_id = self._reranker_model_id
        model_path = Path(model_id)
        if model_path.is_dir():
            cached = (model_path / "config.json").is_file()
        elif (
            model_id == RERANKER_MODEL_ID
            and (DEFAULT_RERANKER_MODEL_PATH / "config.json").is_file()
        ):
            model_id = str(DEFAULT_RERANKER_MODEL_PATH)
            cached = True
        else:
            from huggingface_hub import try_to_load_from_cache

            cached_path = try_to_load_from_cache(
                model_id,
                filename="config.json",
            )
            cached = isinstance(cached_path, str) and Path(cached_path).is_file()
        if not cached:
            warnings.warn(
                f"{model_id} is not cached locally; using RRF ranking.",
                RuntimeWarning,
                stacklevel=2,
            )
            return None
        device, _ = _select_embedding_device()
        try:
            self._reranker = Qwen3Reranker(model_id, device=device)
        except (ImportError, OSError, RuntimeError) as exc:
            self._warn_rrf_fallback(exc)
        return self._reranker

    @staticmethod
    def _warn_rrf_fallback(error: Exception) -> None:
        """Signal a reranker failure (e.g. CUDA out of memory) and keep RRF ranking."""
        warnings.warn(
            f"reranker unavailable ({type(error).__name__}); using RRF ranking.",
            RuntimeWarning,
            stacklevel=3,
        )

    def _remove_old_generations(self, manifest: dict) -> None:
        """Delete collections and BM25 files that the current manifest no longer uses."""
        client = self._client()
        current = set(manifest["collections"].values())
        for collection in client.list_collections():
            if collection.name.startswith("ilia_") and collection.name not in current:
                client.delete_collection(collection.name)
        files = {record["path"] for record in manifest["bm25_files"].values()}
        for path in self.persist_directory.glob("bm25_*.json"):
            if path.name not in files:
                path.unlink()

    @staticmethod
    def _chroma_metadata(chunk: dict) -> dict:
        return {
            "chunk_id": chunk["chunk_id"],
            "document_id": chunk["document_id"],
            "source": chunk["source"],
            "content_type": chunk["content_type"],
            "section": chunk["section"],
            "start_line": chunk["start_line"],
            "end_line": chunk["end_line"],
            "allowed_roles": ",".join(chunk["allowed_roles"]),
        }

    @staticmethod
    def _metadata_matches_chunk(metadata: dict, chunk: dict) -> bool:
        expected = HybridSearchIndex._chroma_metadata(chunk)
        return metadata == expected

    def load(self) -> None:
        """Load and cross-check the manifest, BM25 corpora, and Chroma collections."""
        if not self.manifest_path.exists():
            raise FileNotFoundError(f"index manifest not found: {self.manifest_path}")
        manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        if manifest.get("version") != 1:
            raise ValueError("unsupported index manifest version")
        if manifest.get("model_id") != self.model_id:
            raise ValueError("index embedding model differs from configured model")
        if manifest.get("policy_sha256") != _sha256_file(self.acl_policy_path):
            raise ValueError("ACL policy changed; rebuild the index before searching")
        if manifest.get("rrf_k") != self.rrf_k:
            raise ValueError("RRF configuration differs from persisted index")
        if manifest.get("candidate_k") != self.candidate_k:
            raise ValueError("candidate_k differs from persisted index")
        expected_roles = sorted({
            role for role_set in self.policy.values() for role in role_set
        })
        if manifest.get("roles") != expected_roles:
            raise ValueError("persisted index roles differ from the ACL policy")

        client = self._client()
        existing_collections = {
            collection.name for collection in client.list_collections()
        }
        loaded_roles: dict[str, dict] = {}
        for role in manifest.get("roles", []):
            collection_name = manifest["collections"].get(role)
            file_record = manifest["bm25_files"].get(role)
            if not isinstance(collection_name, str) or collection_name not in existing_collections:
                raise RuntimeError(f"Chroma collection is missing for role {role!r}")
            if not isinstance(file_record, dict):
                raise ValueError(f"BM25 manifest entry is missing for role {role!r}")
            role_path = self.persist_directory / file_record["path"]
            if not role_path.is_file() or _sha256_file(role_path) != file_record.get("sha256"):
                raise RuntimeError(f"BM25 data is missing or corrupted for role {role!r}")
            payload = json.loads(role_path.read_text(encoding="utf-8"))
            if payload.get("generation") != manifest["generation"] or payload.get("role") != role:
                raise ValueError(f"BM25 generation or role mismatch for {role!r}")
            role_chunks = payload.get("chunks")
            tokenized = payload.get("tokens")
            if not isinstance(role_chunks, list) or not isinstance(tokenized, list):
                raise ValueError(f"BM25 corpus is invalid for role {role!r}")
            if len(role_chunks) != len(tokenized):
                raise ValueError(f"BM25 corpus and token list differ for role {role!r}")
            for index, chunk in enumerate(role_chunks):
                _validate_chunk(chunk, index)
                self._validate_acl_metadata([chunk])
                if role not in chunk["allowed_roles"]:
                    raise ValueError(f"unauthorized chunk stored in role {role!r} BM25 corpus")
                if tokenized[index] != tokenize(chunk["text"]):
                    raise ValueError(f"BM25 tokens do not match chunk text for role {role!r}")

            collection = client.get_collection(collection_name)
            stored = collection.get(include=["documents", "metadatas"])
            expected_by_id = {chunk["chunk_id"]: chunk for chunk in role_chunks}
            if set(stored["ids"]) != set(expected_by_id):
                raise RuntimeError(f"Chroma and BM25 IDs differ for role {role!r}")
            for chunk_id, text, metadata in zip(
                stored["ids"], stored["documents"], stored["metadatas"]
            ):
                expected_chunk = expected_by_id[chunk_id]
                if (
                    text != expected_chunk["text"]
                    or not self._metadata_matches_chunk(metadata, expected_chunk)
                ):
                    raise RuntimeError(
                        f"Chroma content or metadata differs from BM25 record for {chunk_id!r}"
                    )
            loaded_roles[role] = payload

        self._manifest = manifest
        self._role_data = loaded_roles
        self._bm25_indexes = {
            role: BM25Okapi(payload["tokens"])
            for role, payload in loaded_roles.items()
            if any(payload["tokens"])
        }

    def _ensure_loaded(self) -> None:
        if self._manifest is None:
            self.load()

    def search(
        self,
        query: str,
        role: str,
        top_k: int = 5,
        use_reranker: bool = True,
    ) -> list[SearchResult]:
        """Search only the persistent collection and BM25 corpus for the given role."""
        if not isinstance(query, str) or not query.strip():
            raise ValueError("query must be a non-empty string")
        if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 1:
            raise ValueError("top_k must be a positive integer")
        self._ensure_loaded()
        if self._manifest["policy_sha256"] != _sha256_file(self.acl_policy_path):
            raise RuntimeError("ACL policy changed; rebuild the index before searching")
        if role not in self._role_data:
            raise ValueError(f"unknown or unauthorized role: {role!r}")
        role_payload = self._role_data[role]
        chunks: list[dict] = role_payload["chunks"]
        if not chunks:
            return []

        client = self._client()
        collection = client.get_collection(self._manifest["collections"][role])
        candidate_limit = min(
            len(chunks),
            max(top_k, self.candidate_k),
        )
        query_vector = _validate_embeddings(
            [query],
            self._get_embedder(),
            query=True,
        )[0]
        vector_data = collection.query(
            query_embeddings=[query_vector],
            n_results=candidate_limit,
            include=["documents", "metadatas", "distances"],
        )
        chunk_by_id = {chunk["chunk_id"]: chunk for chunk in chunks}
        vector_rank_by_id: dict[str, int] = {}
        vector_score_by_id: dict[str, float] = {}
        for rank, (chunk_id, text, metadata, distance) in enumerate(
            zip(
                vector_data["ids"][0],
                vector_data["documents"][0],
                vector_data["metadatas"][0],
                vector_data["distances"][0],
            ),
            start=1,
        ):
            chunk = chunk_by_id.get(chunk_id)
            if (
                chunk is None
                or text != chunk["text"]
                or not self._metadata_matches_chunk(metadata, chunk)
            ):
                raise RuntimeError(f"Chroma returned inconsistent metadata for {chunk_id!r}")
            if role not in chunk["allowed_roles"] or role not in _roles_for_source(chunk["source"], self.policy):
                continue
            vector_rank_by_id[chunk_id] = rank
            vector_score_by_id[chunk_id] = 1.0 - float(distance)

        bm25_rank_by_id: dict[str, int] = {}
        bm25_score_by_id: dict[str, float] = {}
        query_tokens = tokenize(query)
        tokenized: list[list[str]] = role_payload["tokens"]
        bm25 = self._bm25_indexes.get(role)
        if query_tokens and bm25 is not None:
            scores = bm25.get_scores(query_tokens)
            query_terms = set(query_tokens)
            lexical_order = sorted(
                (
                    index
                    for index, terms in enumerate(tokenized)
                    if query_terms.intersection(terms)
                ),
                key=lambda index: (-float(scores[index]), index),
            )
            for lexical_rank, index in enumerate(lexical_order[:candidate_limit], start=1):
                chunk_id = chunks[index]["chunk_id"]
                bm25_rank_by_id[chunk_id] = lexical_rank
                bm25_score_by_id[chunk_id] = float(scores[index])

        all_ids = set(vector_rank_by_id) | set(bm25_rank_by_id)
        result_by_id: dict[str, SearchResult] = {}
        for chunk_id in all_ids:
            vector_rank = vector_rank_by_id.get(chunk_id)
            bm25_rank = bm25_rank_by_id.get(chunk_id)
            score = sum(
                1.0 / (self.rrf_k + rank)
                for rank in (vector_rank, bm25_rank)
                if rank is not None
            )
            result_by_id[chunk_id] = SearchResult(
                chunk=chunk_by_id[chunk_id],
                rrf_score=score,
                vector_rank=vector_rank,
                bm25_rank=bm25_rank,
                vector_score=vector_score_by_id.get(chunk_id),
                bm25_score=bm25_score_by_id.get(chunk_id),
            )
        ranked = sorted(
            result_by_id.values(),
            key=lambda result: (-result.rrf_score, result.chunk["chunk_id"]),
        )
        if use_reranker and ranked:
            reranker = self._get_reranker()
            if reranker is not None:
                rerank_count = min(20, len(ranked))
                candidates = ranked[:rerank_count]
                try:
                    scores = reranker.score(
                        query,
                        [result.chunk["text"] for result in candidates],
                    )
                except RuntimeError as exc:
                    self._warn_rrf_fallback(exc)
                    return ranked[:top_k]
                if len(scores) != rerank_count:
                    raise ValueError("reranker returned an unexpected number of scores")
                normalized_scores = [float(score) for score in scores]
                if any(not math.isfinite(score) for score in normalized_scores):
                    raise ValueError("reranker returned a non-finite score")
                candidates = [
                    result
                    for _, result in sorted(
                        zip(normalized_scores, candidates),
                        key=lambda item: (-item[0], -item[1].rrf_score),
                    )
                ]
                ranked = candidates + ranked[rerank_count:]
        return ranked[:top_k]

    def filtered_chunk_count(self, role: str) -> int:
        """Count indexed chunks excluded from a role's ACL-partitioned corpus."""
        self._ensure_loaded()
        if role not in self._role_data:
            raise ValueError(f"unknown or unauthorized role: {role!r}")
        all_chunk_ids = {
            chunk["chunk_id"]
            for role_data in self._role_data.values()
            for chunk in role_data["chunks"]
        }
        visible_ids = {
            chunk["chunk_id"] for chunk in self._role_data[role]["chunks"]
        }
        return len(all_chunk_ids - visible_ids)

    def as_retriever(
        self,
        role: str,
        use_reranker: bool = True,
    ) -> Callable[[str, Sequence[dict], int], list[dict]]:
        """Adapt this index to eval_recall's role-filtered retriever protocol."""
        def retrieve(question: str, candidates: Sequence[dict], limit: int) -> list[dict]:
            allowed_signatures = {_chunk_signature(chunk) for chunk in candidates}
            results = self.search(
                question,
                role,
                top_k=limit,
                use_reranker=use_reranker,
            )
            return [
                result.chunk
                for result in results
                if _chunk_signature(result.chunk) in allowed_signatures
            ][:limit]

        return retrieve

    def evaluate_gold(
        self,
        gold: dict,
        chunks: Sequence[dict],
        roles: Sequence[str] = DEFAULT_ROLES,
    ) -> dict:
        """Run the unchanged Gold evaluator using an RRF retriever per role."""
        reports = {
            role: evaluate_recall(
                gold,
                chunks,
                self.policy,
                roles=[role],
                retriever=self.as_retriever(role),
            )["by_role"][role]
            for role in roles
        }
        global_result = reports.get("admin", next(iter(reports.values()), None))
        return {
            "retriever": "HybridSearchIndex.RRF",
            "metric": "mean passage-level recall at k",
            "cutoffs": [1, 3, 5],
            "global": global_result["summary"] if global_result else {
                "questions_evaluated": 0,
                "recall@1": 0.0,
                "recall@3": 0.0,
                "recall@5": 0.0,
            },
            "by_role": reports,
        }


def build_index(
    chunks_path: str | Path,
    acl_policy_path: str | Path,
    persist_directory: str | Path,
    model_id: str = DEFAULT_MODEL_ID,
) -> dict:
    return HybridSearchIndex(
        persist_directory,
        acl_policy_path,
        model_id=model_id,
    ).build(chunks_path)


def main() -> None:
    base = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description="Build or query the hybrid RAG index")
    subparsers = parser.add_subparsers(dest="command", required=True)

    build_parser = subparsers.add_parser("build", help="build/persist vector and BM25 indexes")
    build_parser.add_argument("--chunks", default=str(base / "data_index" / "chunks.jsonl"))
    build_parser.add_argument("--acl", default=str(base / "acl_policy.json"))
    build_parser.add_argument("--persist", default=str(base / "data_index" / "hybrid_index"))
    build_parser.add_argument("--model", default=DEFAULT_MODEL_ID)

    search_parser = subparsers.add_parser("search", help="search as an authorized role")
    search_parser.add_argument("--query", required=True)
    search_parser.add_argument("--role", choices=DEFAULT_ROLES, required=True)
    search_parser.add_argument("--top-k", type=int, default=5)
    search_parser.add_argument("--acl", default=str(base / "acl_policy.json"))
    search_parser.add_argument("--persist", default=str(base / "data_index" / "hybrid_index"))

    eval_parser = subparsers.add_parser("eval", help="evaluate persisted RRF retrieval")
    eval_parser.add_argument("--gold", default=str(base / "paires_gold.json"))
    eval_parser.add_argument("--chunks", default=str(base / "data_index" / "chunks.jsonl"))
    eval_parser.add_argument("--acl", default=str(base / "acl_policy.json"))
    eval_parser.add_argument("--persist", default=str(base / "data_index" / "hybrid_index"))
    eval_parser.add_argument("--role", action="append", choices=DEFAULT_ROLES)
    args = parser.parse_args()

    if args.command == "build":
        index = HybridSearchIndex(
            args.persist,
            args.acl,
            model_id=args.model,
        )
        device, device_name = _select_embedding_device()
        print(f"Embedding device: {device} ({device_name})")
        print(json.dumps(
            index.build(args.chunks),
            ensure_ascii=True,
            indent=2,
        ))
        return

    index = HybridSearchIndex(args.persist, args.acl)
    embedder = index._get_embedder()
    print(f"Embedding device: {embedder.device} ({embedder.device_name})")
    index.load()
    if args.command == "search":
        results = index.search(args.query, args.role, args.top_k)
        print(json.dumps([
            {
                "chunk": result.chunk,
                "rrf_score": result.rrf_score,
                "vector_rank": result.vector_rank,
                "bm25_rank": result.bm25_rank,
            }
            for result in results
        ], ensure_ascii=True, indent=2))
        return

    chunks = load_chunks(args.chunks)
    report = index.evaluate_gold(
        load_gold(args.gold),
        chunks,
        roles=args.role or DEFAULT_ROLES,
    )
    print(json.dumps(report, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
