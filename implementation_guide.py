from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional


@dataclass
class UsageExample:
    title: str
    snippet: str
    explanation: str


@dataclass
class Caveat:
    title: str
    description: str
    mitigation: str


@dataclass
class ComponentGuide:
    name: str
    summary: str
    purpose: str
    use_cases: List[str] = field(default_factory=list)
    caveats: List[Caveat] = field(default_factory=list)
    examples: List[UsageExample] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "summary": self.summary,
            "purpose": self.purpose,
            "use_cases": self.use_cases,
            "caveats": [
                {"title": c.title, "description": c.description, "mitigation": c.mitigation}
                for c in self.caveats
            ],
            "examples": [
                {"title": e.title, "snippet": e.snippet, "explanation": e.explanation}
                for e in self.examples
            ],
            "notes": self.notes,
        }


class ImplementationGuide:
    """Utility layer for practical explanations, examples, and caveats.

    This module is intentionally lightweight and explicit. It is meant to help a developer
    understand not just what a component does, but when to use it, how to avoid common
    mistakes, and which real-world workflows it supports.
    """

    @staticmethod
    def explain_component(name: str, summary: str, purpose: str, *, use_cases: Optional[Iterable[str]] = None, caveats: Optional[Iterable[Caveat]] = None, examples: Optional[Iterable[UsageExample]] = None, notes: Optional[Iterable[str]] = None) -> ComponentGuide:
        """Create a human-readable guide for a reusable framework component.

        This helper is designed to sit close to the implementation so developers do not
        have to guess what a piece of infrastructure is for, how it behaves, or when it
        is not appropriate.
        """
        return ComponentGuide(
            name=name,
            summary=summary,
            purpose=purpose,
            use_cases=list(use_cases or []),
            caveats=list(caveats or []),
            examples=list(examples or []),
            notes=list(notes or []),
        )

    @staticmethod
    def shared_framework_guide() -> Dict[str, ComponentGuide]:
        """Return a complete guide for the shared framework built in this workspace."""

        return {
            "PathEngine": ImplementationGuide.explain_component(
                "PathEngine",
                "Normalizes and resolves nested object and filesystem paths into a consistent token form.",
                "Path identity is the foundation for nested state inspection, routing, filtering, and file lookup.",
                use_cases=[
                    "Resolve nested object paths like 'config.paths.root' or 'project.settings.theme'.",
                    "Build event routes for state changes, such as 'state/widget' or 'project/settings/default'.",
                    "Map real file paths to a workspace-relative identifier for indexing and lookup.",
                ],
                caveats=[
                    Caveat(
                        "Dot-notation ambiguity",
                        "A path like 'a.b.c' may mean a nested object path or a literal filename segment depending on the context.",
                        "Normalize using a clear canonical form and keep a consistent delimiter strategy for all path consumers.",
                    ),
                    Caveat(
                        "Mixed object and filesystem semantics",
                        "A path string can represent a state path or a real file path; do not assume one without context.",
                        "Keep separate registries or strongly typed wrappers when an object path and a filesystem path share the same shape.",
                    ),
                ],
                examples=[
                    UsageExample(
                        "Nested state access",
                        "engine.resolve_state({'meta': {'theme': 'dark'}}, 'meta.theme')",
                        "Returns 'dark' and makes nested object navigation predictable.",
                    ),
                    UsageExample(
                        "Filesystem lookup",
                        "engine.register_file('docs', 'C:/development/project/docs'); engine.resolve_file('docs')",
                        "Builds a consistent alias-to-file resolution layer for workspace resources.",
                    ),
                ],
                notes=[
                    "Use a single path delimiter convention across the framework to reduce confusion.",
                    "Prefer tuple-based normalized paths internally and string-based paths only at external boundaries.",
                ],
            ),
            "PathAwareEventBus": ImplementationGuide.explain_component(
                "EventBus",
                "Routes events to subscribers by path and event name while supporting bubbling and filtering.",
                "Event-driven systems need a consistent route to notify observers without tightly coupling producers and consumers.",
                use_cases=[
                    "Notify UI widgets when a state object changes under a specific nested key.",
                    "Broadcast config updates to all subscribers watching 'config' and its descendants.",
                    "Send lifecycle events for object creation, deletion, and mutation.",
                ],
                caveats=[
                    Caveat(
                        "Over-broadcasting",
                        "A broad route such as 'config' can trigger too many listeners if the subscription model is too coarse.",
                        "Use path-specific filters and event-name predicates when a system grows beyond a few listeners.",
                    ),
                    Caveat(
                        "Unbounded recursion in bubbling",
                        "If every nested child pushes events upward without filtering, you can create repeated notifications.",
                        "Keep bubbling toggles explicit and use predicate guards for expensive handlers.",
                    ),
                ],
                examples=[
                    UsageExample(
                        "Config update notifications",
                        "bus.subscribe('config', callback); bus.emit('config_changed', {'value': 42}, path='config')",
                        "Sends a structured event to all watchers for the config subtree.",
                    ),
                ],
                notes=[
                    "Prefer clear, semantic event names such as 'config_changed' instead of generic 'update'.",
                    "When the event payload is large, keep it compact and attach the primary data to the payload rather than the path.",
                ],
            ),
            "MetaTagEngine": ImplementationGuide.explain_component(
                "MetaTagEngine",
                "Applies tags and metadata to objects, files, and state paths for classification and search.",
                "Tags make runtime concepts discoverable without hard-coding every relationship into business logic.",
                use_cases=[
                    "Mark paths as 'workspace_root', 'config', 'search_index', or 'observable_state'.",
                    "Classify modules and concepts by purpose, construct, approach, and workflow.",
                    "Build an index of searchable runtime concepts for debugging, exploration, or user tooling.",
                ],
                caveats=[
                    Caveat(
                        "Tag bloat",
                        "Over-tagging everything with many small labels creates noisy metadata and weakens searches.",
                        "Keep tag names stable and rely on a small set of high-signal categories.",
                    ),
                    Caveat(
                        "Ambiguous classification",
                        "A tag like 'config' may mean user config, default config, or runtime config.",
                        "Use structured metadata or scoped tag names when the same term is used in multiple contexts.",
                    ),
                ],
                examples=[
                    UsageExample(
                        "Classifying a path",
                        "meta_engine.tag_path('config', 'config_runtime', purpose='persistence')",
                        "Adds metadata so a query can find all runtime config-related nodes.",
                    ),
                ],
                notes=[
                    "Tag names should be coarse-grained and stable; metadata should carry the detailed nuance.",
                    "Use tags as a discovery mechanism, not as the only place where business meaning lives.",
                ],
            ),
            "RuntimeRegistry": ImplementationGuide.explain_component(
                "RuntimeRegistry",
                "Connects nodes, edges, paths, tags, and events into a single navigable runtime graph.",
                "The registry is the framework's operational map: it explains how state, config, paths, and concepts relate to one another.",
                use_cases=[
                    "Link a config object to the path it lives under and the tag set describing it.",
                    "Attach runtime state nodes to event routes and metadata classifications.",
                    "Build a graph view of your toolchain for debugging, introspection, or runtime visualization.",
                ],
                caveats=[
                    Caveat(
                        "Graph drift",
                        "If edge metadata is inconsistent, the graph can become misleading even when the objects still work.",
                        "Use consistent edge kinds and keep graph updates tied to real object lifecycle events.",
                    ),
                    Caveat(
                        "Over-graphing",
                        "A graph makes sense when relationships are meaningful, not when every object is linked to everything.",
                        "Only connect the edges that clarify the runtime model or support debugging.",
                    ),
                ],
                examples=[
                    UsageExample(
                        "Linking a config node",
                        "registry.register_object('config', config_data, kind='config', path='config'); registry.connect('config', 'workspace_root', kind='located_under')",
                        "Creates an explicit runtime relationship between a config node and the workspace root.",
                    ),
                ],
                notes=[
                    "Treat the graph as a higher-level diagnostic aid, not as the state of record for business logic.",
                    "Store raw state in object graphs or config managers; keep the registry mostly as a relationship index.",
                ],
            ),
            "ConfigManager": ImplementationGuide.explain_component(
                "ConfigManager",
                "Loads defaults, merges user overrides, persists data, and gives a shared config contract across projects.",
                "Config should load predictably and fail safely, with defaults replacing missing details instead of crashing.",
                use_cases=[
                    "Initialize workspace-level settings for a project with defaults and persisted user overrides.",
                    "Store searchable metadata such as tags, annotations, and path aliases in a consistent config document.",
                    "Provide project-specific runtime defaults without forcing every caller to reinvent the merge strategy.",
                ],
                caveats=[
                    Caveat(
                        "Silent fallback",
                        "Ignoring malformed config files can mask serious runtime problems if not logged.",
                        "Log the failure and keep the fallback explicit and visible to developers.",
                    ),
                    Caveat(
                        "Deep merge assumptions",
                        "A naive deep merge can overwrite user intent when both defaults and user config contain nested dictionaries.",
                        "Always merge recursively and keep a clear precedence rule: user overrides > runtime config > defaults.",
                    ),
                ],
                examples=[
                    UsageExample(
                        "Loading a merged config",
                        "cfg = ConfigManager(workspace_root); cfg.load({'logging': {'level': 'INFO'}})",
                        "Returns the merged runtime configuration, preserving user file values while filling missing keys from defaults.",
                    ),
                ],
                notes=[
                    "Keep the config contract explicit with stable keys and minimal nesting.",
                    "Persist only the values that are expected to survive across sessions and user customization.",
                ],
            ),
            "SharedFrameworkBootstrapper": ImplementationGuide.explain_component(
                "SharedFrameworkBootstrapper",
                "Scaffolds new projects with shared-framework runtime wiring, defaults/config files, and starter entrypoints.",
                "Ensures future projects start with state, pathing, tags, events, registry, and dashboard integration already available.",
                use_cases=[
                    "Create a new project skeleton where shared framework capabilities are available at first run.",
                    "Standardize new project layout with generated runtime.py, main.py, and dashboard runner scripts.",
                    "Bootstrap projects into a multi-project workspace and immediately register them in runtime graphs.",
                ],
                caveats=[
                    Caveat(
                        "Import-path assumptions",
                        "Scaffolded files can fail if shared_framework is not importable from the project runtime context.",
                        "Use the generated import fallback logic or install/package shared_framework into the target environment.",
                    ),
                    Caveat(
                        "Overwriting generated files",
                        "Re-running scaffolding with overwrite enabled can replace project-specific customizations.",
                        "Keep overwrite off by default and track custom edits separately from generated starter files.",
                    ),
                ],
                examples=[
                    UsageExample(
                        "Bootstrapping a new project",
                        "bootstrap_new_project('my_project', workspace_root='C:/development')",
                        "Creates config/defaults plus runtime entrypoints so the shared framework is ready immediately.",
                    ),
                    UsageExample(
                        "Bootstrap + graph registration",
                        "WorkspaceProjectIntegrationExample().bootstrap_and_register('my_project')",
                        "Scaffolds a project and then indexes its modules and relationships into the workspace runtime graph.",
                    ),
                ],
                notes=[
                    "Treat generated files as a baseline starter contract; extend them with project-specific domain logic.",
                    "Use bootstrap manifests to audit which files were generated and included by default.",
                ],
            ),
            "ObservableStateMixin": ImplementationGuide.explain_component(
                "ObservableStateMixin",
                "Provides listener registration, event batching, and bubbling for nested object and collection state.",
                "Observable state lets code react to mutation without tightly coupling reader and writer logic.",
                use_cases=[
                    "Update a UI when an underlying data object changes.",
                    "Track nested tree changes in a config or workspace model.",
                    "Emit application state transitions for logging, debugging, or dashboards.",
                ],
                caveats=[
                    Caveat(
                        "Too many listeners",
                        "A deeply nested state tree with many listeners can create a large event fanout.",
                        "Use selective subscriptions or event filtering to keep performance predictable.",
                    ),
                    Caveat(
                        "Mutation loops",
                        "If a listener mutates the same object it is listening to, it can trigger recursive notifications.",
                        "Use batching or guard conditions to avoid reentrant update loops.",
                    ),
                ],
                examples=[
                    UsageExample(
                        "Watching a nested dictionary",
                        "state = ObservableDict({'meta': {'theme': 'dark'}}); state.on('set')(lambda event: print(event.value))",
                        "Emits a structured event whenever a nested key changes.",
                    ),
                    UsageExample(
                        "API-managed observable state",
                        "api.on_state(listener, event_type='set', bubbles=True); api.set_state_root('status', 'ready')",
                        "Uses SharedFrameworkAPI wrappers so callers can observe and mutate runtime state without touching internals.",
                    ),
                    UsageExample(
                        "Batch + transaction coordination",
                        "with api.state_transaction('sync-1'):\n    with api.pause_state_events(batch=True):\n        api['count'] = 1\n        api['count'] = 2",
                        "Produces correlated state events while reducing high-frequency listener fanout.",
                    ),
                ],
                notes=[
                    "Use event batching for large coordinated updates such as bulk loads or large configuration imports.",
                    "Treat event emission as a low-level mechanism; keep business logic in higher-level handlers.",
                    "Use API-level helpers for framework state and direct ObservableDict/ObservableList for domain-local reactive containers.",
                ],
            ),
        }

    @staticmethod
    def generic_usage_guide() -> Dict[str, List[str]]:
        """Return a brief practical guide for when to use the framework pieces together."""
        return {
            "when_to_use_path_engine": [
                "When nested state or filesystem paths need normalization and consistent lookup.",
                "When events or messages need a route identity that is stable and filterable.",
            ],
            "when_to_use_meta_tags": [
                "When runtime objects should be discoverable by purpose or conceptual grouping.",
                "When building search, diagnostics, or classification features without hard-coded indexes.",
            ],
            "when_to_use_event_bus": [
                "When multiple consumers need to react to state changes without direct object coupling.",
                "When a system needs bubbling, filtering, or route-aware subscriptions.",
            ],
            "when_to_use_registry": [
                "When you want a graph of relationships between runtime objects, configs, and paths.",
                "When debugging or introspection needs a structured network of runtime references.",
            ],
            "when_to_use_config_manager": [
                "When project defaults must be split from user configuration and saved predictably.",
                "When runtime settings should be layered and merged safely across environments.",
            ],
            "when_to_use_bootstrapper": [
                "When new projects should include shared-framework runtime capabilities at the outset.",
                "When you want standardized project scaffolding with generated runtime, config, and dashboard scripts.",
            ],
        }

    @staticmethod
    def framework_summary() -> Dict[str, Any]:
        """A concise overview of how the framework pieces fit together."""
        return {
            "core_construction": [
                "PathEngine canonicalizes and resolves identity for nested data and files.",
                "MetaTagEngine classifies those identities with tags and metadata.",
                "EventBus routes change and lifecycle events along those same paths.",
                "RuntimeRegistry connects everything into a navigable graph.",
                "ConfigManager provides the persistent runtime defaults layer.",
                "ObservableStateMixin adds mutation awareness to the state graph.",
                "SharedFrameworkBootstrapper exposes these capabilities as a reusable new-project scaffold.",
            ],
            "design_rationale": [
                "The framework favors path identity as the common denominator.",
                "Tags and metadata provide discoverability without overcoupling logic.",
                "Events make the runtime reactive without direct method calls everywhere.",
                "The graph gives engineers a debugging and design view of the whole system.",
            ],
        }


__all__ = [
    "UsageExample",
    "Caveat",
    "ComponentGuide",
    "ImplementationGuide",
]
