"""Mem0 OSS (library mode) long-term memory backend."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse

from .long_term import LongTermMemory

DEFAULT_COLLECTION = "agent_eval_memory"
_SCOPE_KEYS = ("user_id", "agent_id", "run_id", "app_id")
_MEMORY_SCOPES = ("task", "model", "run")


def resolve_memory_scope(
    scope: str,
    *,
    task_name: str | None = None,
    model_name: str | None = None,
    run_id: str | None = None,
) -> dict[str, str]:
    """Map a harness scope name to Mem0 identity/filter fields.

    - task:  shared across runs/models for the same task.
    - model: shared across runs for the same task+model.
    - run:   isolated to the current run (smoke/debug).
    """
    if scope not in _MEMORY_SCOPES:
        raise ValueError(f"memory_scope must be one of {_MEMORY_SCOPES}, got {scope!r}")

    resolved: dict[str, str] = {"memory_scope": scope}
    if scope == "task":
        if task_name:
            resolved["user_id"] = str(task_name)
    elif scope == "model":
        if task_name:
            resolved["user_id"] = str(task_name)
        if model_name:
            resolved["agent_id"] = str(model_name)
    elif scope == "run":
        if run_id:
            resolved["user_id"] = str(run_id)
    return resolved


def _as_list(response: Any) -> list[dict[str, Any]]:
    """Normalize the several shapes Mem0 add/search may return."""
    if isinstance(response, dict):
        response = response.get("results", [])
    if not isinstance(response, list):
        return []
    return [item for item in response if isinstance(item, dict)]


@dataclass
class Mem0LongTermMemory(LongTermMemory):
    """Use Mem0 as a Python library with an external Qdrant vector store.

    Mem0 is imported lazily: constructing this object and calling
    :meth:`build_config` work without the optional ``[memory]`` extra.
    """

    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: str | None = field(default=None, repr=False)
    collection_name: str = DEFAULT_COLLECTION
    llm_provider: str = "openai"
    llm_model: str | None = None
    llm_base_url: str | None = None
    llm_api_key: str | None = field(default=None, repr=False)
    embedder_provider: str = "openai"
    embedder_model: str | None = None
    embedder_base_url: str | None = None
    embedder_api_key: str | None = field(default=None, repr=False)
    embedding_dims: int | None = None
    history_db_path: str | None = None
    memory_scope: str = "task"
    _client: Any = field(default=None, init=False, repr=False)

    def build_config(self) -> dict[str, Any]:
        """Return the ``Memory.from_config`` dictionary for this backend."""
        parsed = urlparse(self.qdrant_url)
        qdrant_config: dict[str, Any] = {
            "collection_name": self.collection_name,
            "host": parsed.hostname or "localhost",
            "port": parsed.port or 6333,
        }
        if self.qdrant_api_key:
            qdrant_config["api_key"] = self.qdrant_api_key
        if self.embedding_dims is not None:
            qdrant_config["embedding_model_dims"] = int(self.embedding_dims)

        llm_config: dict[str, Any] = {}
        if self.llm_model:
            llm_config["model"] = self.llm_model
        if self.llm_base_url:
            # mem0 OpenAI-compatible configs use openai_base_url (2.2.x).
            llm_config["openai_base_url"] = self.llm_base_url
        if self.llm_api_key:
            llm_config["api_key"] = self.llm_api_key

        embedder_config: dict[str, Any] = {}
        if self.embedder_model:
            embedder_config["model"] = self.embedder_model
        if self.embedder_base_url:
            # mem0 OpenAI-compatible configs use openai_base_url (2.2.x).
            embedder_config["openai_base_url"] = self.embedder_base_url
        if self.embedder_api_key:
            embedder_config["api_key"] = self.embedder_api_key
        if self.embedding_dims is not None:
            embedder_config["embedding_dims"] = int(self.embedding_dims)

        config: dict[str, Any] = {
            "vector_store": {"provider": "qdrant", "config": qdrant_config},
            "llm": {"provider": self.llm_provider, "config": llm_config},
            "embedder": {"provider": self.embedder_provider, "config": embedder_config},
        }
        if self.history_db_path:
            config["history_db_path"] = self.history_db_path
        # History stays local (Mem0 default SQLite); no PostgreSQL is needed.
        return config

    def _get_client(self) -> Any:
        if self._client is None:
            try:
                from mem0 import Memory
            except ImportError as exc:
                raise RuntimeError(
                    "Mem0 backend requires the optional `[memory]` extra. "
                    "Install it with: pip install -e '.[memory]'"
                ) from exc
            self._client = Memory.from_config(self.build_config())
        return self._client

    def resolve_scope(
        self,
        *,
        task_name: str | None = None,
        model_name: str | None = None,
        run_id: str | None = None,
    ) -> dict[str, Any]:
        """Resolve the configured memory scope into Mem0 identity/filter kwargs.

        Combined with any caller-supplied metadata (which may already contain
        ``user_id``/``agent_id``/``run_id``/``app_id``). ``memory_scope`` itself
        is never forwarded to Mem0.
        """
        resolved = resolve_memory_scope(
            self.memory_scope,
            task_name=task_name,
            model_name=model_name,
            run_id=run_id,
        )
        # Drop the harness-only key; keep only valid Mem0 identity fields.
        return {k: v for k, v in resolved.items() if k in _SCOPE_KEYS}

    def add(
        self,
        messages: list[dict[str, Any]],
        *,
        metadata: dict[str, Any] | None = None,
        task_name: str | None = None,
        model_name: str | None = None,
        run_id: str | None = None,
    ) -> list[str]:
        metadata = dict(metadata or {})
        scope_kwargs = self.resolve_scope(
            task_name=task_name or metadata.get("task_name"),
            model_name=model_name or metadata.get("model_name"),
            run_id=run_id or metadata.get("run_id"),
        )
        # Forward any identity fields already present in metadata as top-level
        # Mem0 kwargs, then remove them from metadata so they are not duplicated.
        for key in _SCOPE_KEYS:
            if key in metadata:
                scope_kwargs.setdefault(key, metadata.pop(key))
        response = self._get_client().add(
            messages,
            metadata=metadata,
            **scope_kwargs,
        )
        return [str(item["id"]) for item in _as_list(response) if "id" in item]

    def search(
        self,
        query: str,
        *,
        top_k: int = 3,
        filters: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        if top_k <= 0:
            return []
        filters = dict(filters or {})
        scope_kwargs = self.resolve_scope(
            task_name=filters.get("task_name"),
            model_name=filters.get("model_name"),
            run_id=filters.get("run_id"),
        )
        # Mem0 2.2.x search() requires identity fields in filters (not top-level kwargs).
        search_filters: dict[str, Any] = {}
        for key in _SCOPE_KEYS:
            if key in filters:
                search_filters.setdefault(key, filters[key])
        for key, value in scope_kwargs.items():
            search_filters[key] = value
        response = self._get_client().search(
            query,
            limit=top_k,
            filters=search_filters or None,
        )
        return _as_list(response)[:top_k]

    def delete(self, memory_id: str) -> bool:
        try:
            self._get_client().delete(memory_id)
        except Exception:
            return False
        return True

    def clear(self) -> None:
        self._get_client().delete_all()

