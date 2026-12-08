from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

from .events import EventBus
from .metadata import MetaTagEngine
from .pathing import PathEngine, PathLike


@dataclass
class GraphNode:
    key: str
    kind: str
    value: Any = None
    path: str = ""
    tags: Set[str] = field(default_factory=set)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class GraphEdge:
    source: str
    target: str
    kind: str = "relates_to"
    metadata: Dict[str, Any] = field(default_factory=dict)


class RuntimeRegistry:
    """Unified runtime registry graph connecting paths, tags, objects, config entries, and events.

    This is the single source of truth for the framework: every relevant runtime entity is
    indexed here, with path-based identity, metadata tags, and event bus integration.
    """

    def __init__(self, path_engine: Optional[PathEngine] = None, meta_engine: Optional[MetaTagEngine] = None, event_bus: Optional[EventBus] = None):
        self.path_engine = path_engine or PathEngine()
        self.meta_engine = meta_engine or MetaTagEngine(self.path_engine)
        self.event_bus = event_bus or EventBus(self.path_engine, self.meta_engine)

        self.nodes: Dict[str, GraphNode] = {}
        self.edges: List[GraphEdge] = []
        self._adj: Dict[str, List[GraphEdge]] = defaultdict(list)

    def register_object(self, key: str, obj: Any, *, kind: str = "object", path: Optional[PathLike] = None, tags: Optional[Iterable[str]] = None, **metadata):
        node_key = str(key)
        node_path = self.path_engine.join(path) if path is not None else (str(path) if isinstance(path, str) else "")
        node = GraphNode(
            key=node_key,
            kind=kind,
            value=obj,
            path=node_path,
            tags=set(tags or []),
            metadata=dict(metadata),
        )
        self.nodes[node_key] = node
        for tag in node.tags:
            self.meta_engine.tag(node_key, tag, source="registry", weight=1.0)
        if path is not None:
            self.meta_engine.tag_path(path, kind, source="registry", weight=1.0)
        self.event_bus.emit("registry_node_registered", {"key": node_key, "kind": kind, "path": node_path}, path=node_path or "registry", source=self)
        return node

    def connect(self, source: str, target: str, *, kind: str = "relates_to", **metadata):
        edge = GraphEdge(source=source, target=target, kind=kind, metadata=dict(metadata))
        self.edges.append(edge)
        self._adj[source].append(edge)
        self._adj[target].append(GraphEdge(source=target, target=source, kind="inverse_" + kind, metadata=dict(metadata)))
        self.meta_engine.add_relationship(source, target)
        self.event_bus.emit("registry_edge_connected", {"source": source, "target": target, "kind": kind}, path="registry", source=self)
        return edge

    def get_neighbors(self, key: str) -> List[GraphEdge]:
        return list(self._adj.get(key, []))

    def find_by_tag(self, tag: str) -> List[GraphNode]:
        matches = []
        for node in self.nodes.values():
            if tag in node.tags:
                matches.append(node)
        return matches

    def find_by_path(self, path: PathLike) -> List[GraphNode]:
        normalized = self.path_engine.join(path)
        matches = []
        for node in self.nodes.values():
            if node.path and self.path_engine.normalize(node.path) == self.path_engine.normalize(normalized):
                matches.append(node)
        return matches

    def to_dict(self) -> Dict[str, Any]:
        return {
            "nodes": {key: {"kind": node.kind, "path": node.path, "tags": sorted(node.tags), "metadata": node.metadata} for key, node in self.nodes.items()},
            "edges": [{"source": edge.source, "target": edge.target, "kind": edge.kind, "metadata": edge.metadata} for edge in self.edges],
        }

    def export_json(self, path: str | Path):
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("w", encoding="utf-8") as fh:
            json.dump(self.to_dict(), fh, indent=2, sort_keys=True)
        return target


__all__ = ["GraphNode", "GraphEdge", "RuntimeRegistry"]
