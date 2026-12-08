from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple, Union

from .pathing import PathEngine, PathLike


@dataclass
class TagEntry:
    name: str
    value: Any = None
    source: Optional[str] = None
    weight: float = 1.0
    metadata: Dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "value": self.value,
            "source": self.source,
            "weight": self.weight,
            "metadata": self.metadata,
        }


class MetaTagEngine:
    """A ubiquitous tagging engine for paths, objects, files, and concepts.

    It enables:
    - tags on filesystem paths and nested state paths
    - metadata collection and weighting
    - conceptual classification (purpose, construct, approach, workflow)
    - search and lookup by tag or metadata
    - Bloom-like identity key generation for path and object deduplication
    """

    def __init__(self, path_engine: Optional[PathEngine] = None):
        self.path_engine = path_engine or PathEngine()
        self.registry: Dict[str, TagEntry] = {}
        self.path_tags: Dict[str, Set[str]] = {}
        self.object_tags: Dict[str, Set[str]] = {}
        self.tag_graph: Dict[str, Set[str]] = {}

    def _stable_key(self, value: Any) -> str:
        if isinstance(value, (str, int, float, bool, type(None))):
            payload = json.dumps(value, sort_keys=True, default=str).encode("utf-8")
            return hashlib.sha256(payload).hexdigest()

        if isinstance(value, Path):
            return hashlib.sha256(str(value.resolve()).encode("utf-8")).hexdigest()

        return hashlib.sha256(repr(value).encode("utf-8", "ignore")).hexdigest()

    def tag(self, target: Any, tag: str, *, value: Any = None, source: Optional[str] = None, weight: float = 1.0, **metadata) -> TagEntry:
        key = self._stable_key(target)
        entry = TagEntry(name=str(tag), value=value, source=source, weight=float(weight), metadata=dict(metadata))
        self.registry[f"{key}:{tag}"] = entry

        if isinstance(target, (str, Path)):
            path_key = self.path_engine.join(str(target)) if isinstance(target, str) else self.path_engine.join(str(target.resolve()))
            self.path_tags.setdefault(path_key, set()).add(tag)
        else:
            self.object_tags.setdefault(key, set()).add(tag)

        self.tag_graph.setdefault(tag, set()).add(str(target))
        return entry

    def tag_path(self, path: PathLike, tag: str, **kwargs) -> TagEntry:
        return self.tag(path, tag, **kwargs)

    def tag_object(self, obj: Any, tag: str, **kwargs) -> TagEntry:
        return self.tag(obj, tag, **kwargs)

    def add_relationship(self, left: str, right: str):
        self.tag_graph.setdefault(left, set()).add(right)
        self.tag_graph.setdefault(right, set()).add(left)

    def resolve_tags_for_path(self, path: PathLike) -> List[str]:
        path_key = self.path_engine.join(str(path)) if isinstance(path, str) else self.path_engine.join(str(Path(path)))
        return sorted(self.path_tags.get(path_key, set()))

    def resolve_tags_for_object(self, obj: Any) -> List[str]:
        key = self._stable_key(obj)
        return sorted(self.object_tags.get(key, set()))

    def search_by_tag(self, tag: str) -> List[TagEntry]:
        matches = []
        for key, entry in self.registry.items():
            if key.endswith(f":{tag}") or entry.name == tag:
                matches.append(entry)
        return matches

    def classify(self, target: Any, *, purpose: Optional[str] = None, construct: Optional[str] = None, approach: Optional[str] = None, workflow: Optional[str] = None, **metadata):
        parts = [
            ("purpose", purpose),
            ("construct", construct),
            ("approach", approach),
            ("workflow", workflow),
        ]
        for field_name, value in parts:
            if value:
                self.tag(target, value, source="classification", metadata={"field": field_name, **metadata})

    def as_summary(self) -> Dict[str, Any]:
        return {
            "tags": sorted(self.registry.keys()),
            "path_tags": {k: sorted(v) for k, v in self.path_tags.items()},
            "object_tags": {k: sorted(v) for k, v in self.object_tags.items()},
            "relationships": {k: sorted(v) for k, v in self.tag_graph.items()},
        }


__all__ = ["TagEntry", "MetaTagEngine"]
