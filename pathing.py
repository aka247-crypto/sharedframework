import fnmatch
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, Iterator, List, Optional, Sequence, Tuple, Union


PathLike = Union[str, Path, Sequence[str], Sequence[int], "PathToken"]


@dataclass(frozen=True)
class PathToken:
    value: str
    separator: str = "/"

    def __str__(self):
        return self.value


class PathEngine:
    """Unified path engine for nested state objects and real filesystem paths.

    This is the foundation for:
    - object nesting path identification (`a.b.c` or `a/b/c`)
    - message routing and event filtering
    - real file path resolution and lookup
    - wildcard matching and path-based indexing
    """

    def __init__(self, workspace_root: Optional[Union[str, Path]] = None):
        self.workspace_root = Path(workspace_root).resolve() if workspace_root else Path.cwd()
        self.file_index: Dict[str, Path] = {}
        self._routing_table: Dict[str, list] = {}

    def normalize(self, path: PathLike) -> Tuple[str, ...]:
        if isinstance(path, Path):
            raw = str(path)
            if raw.startswith(str(self.workspace_root)):
                raw = os.path.relpath(raw, self.workspace_root)
            return tuple(part for part in re.split(r"[/\\]+|\.", raw) if part and part not in {".", ".."})

        if isinstance(path, str):
            if path.startswith("file://"):
                path = Path(path[7:]).as_posix()
            if path.startswith(str(self.workspace_root)):
                path = os.path.relpath(path, self.workspace_root)
            return tuple(part for part in re.split(r"[/\\]+|\.", path) if part and part not in {".", ".."})

        if isinstance(path, PathToken):
            return self.normalize(path.value)

        if isinstance(path, (list, tuple)):
            result: List[str] = []
            for item in path:
                if isinstance(item, (int, float)):
                    result.append(str(item))
                else:
                    result.extend(self.normalize(str(item)))
            return tuple(result)

        return tuple(str(path).split(".")) if str(path) else tuple()

    def join(self, *parts: PathLike) -> str:
        tokens: List[str] = []
        for part in parts:
            tokens.extend(self.normalize(part))
        return "/".join(tokens)

    def resolve_state(self, container: Any, path: PathLike, default: Any = None):
        steps = self.normalize(path)
        current = container
        for step in steps:
            if isinstance(current, dict):
                current = current.get(step, default)
            elif isinstance(current, (list, tuple)):
                try:
                    idx = int(step)
                    current = current[idx]
                except (ValueError, IndexError):
                    return default
            else:
                try:
                    current = getattr(current, step)
                except AttributeError:
                    return default
        return current

    def set_state(self, container: Any, path: PathLike, value: Any, create_missing: bool = True):
        steps = list(self.normalize(path))
        if not steps:
            return value

        current = container
        for step in steps[:-1]:
            if isinstance(current, dict):
                if step not in current:
                    if not create_missing:
                        raise KeyError(step)
                    current[step] = {}
                current = current[step]
            elif isinstance(current, list):
                idx = int(step)
                while len(current) <= idx:
                    if not create_missing:
                        raise IndexError(idx)
                    current.append({})
                current = current[idx]
            else:
                if not hasattr(current, step):
                    if not create_missing:
                        raise AttributeError(step)
                    setattr(current, step, {})
                current = getattr(current, step)

        final_key = steps[-1]
        if isinstance(current, dict):
            current[final_key] = value
        elif isinstance(current, list):
            idx = int(final_key)
            while len(current) <= idx:
                if not create_missing:
                    raise IndexError(idx)
                current.append(None)
            current[idx] = value
        else:
            setattr(current, final_key, value)
        return value

    def match(self, path: PathLike, pattern: str) -> bool:
        normalized = self.normalize(path)
        pattern_parts = tuple(part for part in re.split(r"[/\\]+|\.", pattern) if part and part not in {".", ".."})
        if not pattern_parts:
            return True

        if any(token in {"*", "**"} for token in pattern_parts):
            pattern_string = "/".join(pattern_parts)
            for candidate in ("/".join(normalized), "/".join(normalized[:-1]), "/".join(normalized[:1])):
                if fnmatch.fnmatch(candidate, pattern_string):
                    return True
            return any(fnmatch.fnmatch("/".join(normalized), pattern_string))

        return tuple(normalized) == pattern_parts

    def route_message(self, message: Dict[str, Any], path: PathLike):
        normalized = self.normalize(path)
        route_key = "/".join(normalized)
        if route_key in self._routing_table:
            listeners = list(self._routing_table[route_key])
            for callback in listeners:
                callback(message)
        for prefix in ["*", "/".join(normalized[:-1]), "/".join(normalized[:1])]:
            if prefix in self._routing_table:
                for callback in list(self._routing_table[prefix]):
                    callback(message)
        return route_key

    def subscribe(self, path: PathLike, callback):
        route_key = "/".join(self.normalize(path))
        self._routing_table.setdefault(route_key, []).append(callback)
        return route_key

    def unsubscribe(self, path: PathLike, callback):
        route_key = "/".join(self.normalize(path))
        if route_key in self._routing_table:
            self._routing_table[route_key] = [cb for cb in self._routing_table[route_key] if cb is not callback]
            if not self._routing_table[route_key]:
                del self._routing_table[route_key]

    def register_file(self, name: str, file_path: Union[str, Path]):
        resolved = Path(file_path).resolve()
        self.file_index[name] = resolved
        return resolved

    def resolve_file(self, name: str, fallback: Optional[Union[str, Path]] = None) -> Path:
        if name in self.file_index:
            return self.file_index[name]
        if fallback is not None:
            return Path(fallback).resolve()
        return (self.workspace_root / name).resolve()

    def find_files(self, pattern: str, root: Optional[Union[str, Path]] = None) -> List[Path]:
        base = Path(root).resolve() if root else self.workspace_root
        files = []
        for item in base.rglob("*"):
            if item.is_file() and fnmatch.fnmatch(item.name, pattern):
                files.append(item)
        return sorted(files)

    def relative_to_root(self, file_path: Union[str, Path]) -> str:
        path = Path(file_path).resolve()
        return os.path.relpath(path, self.workspace_root)

    def split_path(self, path: PathLike) -> Tuple[str, ...]:
        return self.normalize(path)

    def __call__(self, *args, **kwargs):
        return self.resolve_state(*args, **kwargs)


__all__ = ["PathEngine", "PathToken"]
