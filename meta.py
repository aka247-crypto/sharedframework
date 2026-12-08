import fnmatch
import os
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence


class TagRegistry:
    """Tracks metadata tags and simple cross-reference lookup."""

    def __init__(self, default_tags: Optional[Iterable[str]] = None):
        self._tags: Dict[str, Dict[str, Any]] = {}
        for tag in default_tags or []:
            self.register(tag)

    def register(self, tag: str, **metadata):
        tag_name = str(tag)
        entry = self._tags.setdefault(tag_name, {})
        entry.update(metadata)
        return entry

    def add(self, tag: str, **metadata):
        return self.register(tag, **metadata)

    def tags_for(self, *values: Any) -> List[str]:
        out: List[str] = []
        for value in values:
            text = str(value).lower()
            if text in self._tags:
                out.append(text)
        return out

    def find_related(self, tag: str, matches: Optional[Iterable[str]] = None) -> List[str]:
        wanted = set((matches or []).__iter__())
        related = []
        for candidate in self._tags:
            if candidate == tag:
                continue
            if wanted and candidate not in wanted:
                continue
            related.append(candidate)
        return related

    def as_dict(self):
        return {k: v.copy() for k, v in self._tags.items()}


class PathRegistry:
    """Registers project paths and resolves them consistently."""

    def __init__(self, root: Optional[str | Path] = None):
        self.root = Path(root).resolve() if root else Path.cwd()
        self._paths: Dict[str, Path] = {"root": self.root}

    def register(self, name: str, path: str | Path):
        self._paths[name] = Path(path).resolve()
        return self._paths[name]

    def resolve(self, name: str, fallback: Optional[str | Path] = None) -> Path:
        if name in self._paths:
            return self._paths[name]
        if fallback is not None:
            return Path(fallback).resolve()
        raise KeyError(f"Unknown path name: {name}")

    def walk(self, name: str, pattern: str = "*.*") -> List[Path]:
        root = self.resolve(name)
        return sorted(p for p in root.rglob(pattern) if p.is_file())


class SearchIndex:
    """Lightweight text search index for workspace content."""

    def __init__(self):
        self._items: Dict[str, Dict[str, Any]] = {}

    def index(self, key: str, text: str, **metadata):
        self._items[key] = {"text": text, "metadata": metadata}
        return self._items[key]

    def search(self, query: str, include_metadata: bool = False) -> List[Dict[str, Any]]:
        q = query.lower()
        matches = []
        for key, payload in self._items.items():
            text = payload.get("text", "").lower()
            if q in text or any(fnmatch.fnmatchcase(token.lower(), q) for token in text.split()):
                if include_metadata:
                    matches.append({"key": key, **payload})
                else:
                    matches.append({"key": key, "text": payload.get("text", "")})
        return matches


__all__ = ["TagRegistry", "PathRegistry", "SearchIndex"]
