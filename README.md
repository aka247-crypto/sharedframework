# Shared Framework

A reusable runtime framework for:
- observable state
- pathing and identity normalization
- event routing and bubbling
- metadata/tagging
- registry graph relationships
- layered config/default persistence
- regex pattern synthesis from examples
- JSON shape inspection and merge analysis
- project relationship dashboards
- new-project bootstrapping

This package is designed so future projects can start with these capabilities from day one.

---

## 1) Quick Start

From a Python session inside your workspace:

```python
from shared_framework import SharedFrameworkAPI

api = SharedFrameworkAPI(r"C:\development\my_project")
api.register_object("app", {"name": "my_project"}, kind="project", path="project", tags={"project", "runtime"})
api.emit("runtime_initialized", {"project": "my_project"}, path="project", source="quick_start")
```

You now have access to state/path/event/meta/registry/config features through one API object.

---

## 2) Core Capabilities

### Pathing
Use canonical path operations so nested state and route identities stay consistent.
```python
"""Normalize and update nested path values."""
api.normalize_path("config.theme")
api.set_state({"config": {}}, "config.theme", "dark")
```

### Events
Use path-scoped events to decouple producers from listeners.
```python
"""Subscribe and emit a config lifecycle event."""
api.subscribe("config", lambda event: print(event.name, event.payload), event_name="config_changed")
api.emit("config_changed", {"theme": "light"}, path="config", source="example")
```

### Tags / Metadata
Tag nodes for discovery and classification across runtime tooling.
```python
"""Attach semantic labels and classifications to a project node."""
api.tag("project:my_project", "project-root", source="example", purpose="root runtime node")
api.classify("project:my_project", domain="tooling", approach="runtime_graph")
```

### Registry Graph
Represent explicit runtime relationships as connected graph nodes.
```python
"""Register objects and connect them with relationship edges."""
api.register_object("project:my_project", {"name": "my_project"}, kind="project", path="projects/my_project", tags={"project"})
api.register_object("module:core", {"name": "core"}, kind="python_module", path="projects/my_project/modules/core.py", tags={"module"})
api.connect("project:my_project", "module:core", kind="contains")
```

### Config
Load defaults, apply overrides, and persist stable runtime settings.
```python
"""Load, update, and persist layered configuration."""
api.load_config({"runtime": {"environment": "development"}})
api.set_config("runtime.environment", "development")
api.save_config()
```

### Observable State (API + Mixins)
Use observable containers and listeners when you need reactive state transitions.

```python
from shared_framework import SharedFrameworkAPI

api = SharedFrameworkAPI(r"C:\development\my_project")

state = api.create_observable_dict({"status": "idle", "items": api.create_observable_list([1, 2])})

def on_change(event):
    print(event.type, event.path, event.value, event.txn_id)

listener = api.on_state(on_change, bubbles=True)

api.set_state_root("status", "running")
api["counter"] = 1

with api.pause_state_events(batch=True):
    api["counter"] = 2
    api["counter"] = 3

with api.state_transaction("boot-sequence"):
    api["ready"] = True

api.off_state(listener)
print(api.get_state_plain())
```

If you need custom reactive containers outside the framework root state, use mixin-backed types directly:

```python
from shared_framework import ObservableDict, ObservableList

payload = ObservableDict({"meta": {"name": "demo"}, "values": ObservableList([10, 20])})

@payload.on("set", bubbles=True)
def on_payload_change(event):
    print("payload change", event.path, event.value)

payload["meta"]["name"] = "demo-v2"
payload["values"].append(30)
```

Typical pattern using both together:

1. Use `SharedFrameworkAPI` observable helpers for framework-owned runtime state.
2. Use `ObservableDict`/`ObservableList` directly for domain-local reactive objects.
3. Bridge domain changes into framework events with `api.emit(...)` when other modules need to react.

---

## 3) Observable Quick Recipes

### UI Update Recipe

```python
from shared_framework import SharedFrameworkAPI

api = SharedFrameworkAPI(r"C:\development\my_project")

def refresh_ui(event):
    print("refresh", event.path, event.value)

listener = api.on_state(refresh_ui, event_type="set", bubbles=True)
api.set_state_root("view.mode", "details")
api.off_state(listener)
```

### Synchronized Write Recipe

```python
from shared_framework import SharedFrameworkAPI

api = SharedFrameworkAPI(r"C:\development\my_project")

with api.state_transaction("sync-settings"):
    with api.pause_state_events(batch=True):
        api["sync_status"] = "running"
        api["sync_progress"] = 10
        api["sync_progress"] = 100
        api["sync_status"] = "done"
```

### Audit Trail Bridge Recipe

```python
from shared_framework import SharedFrameworkAPI

api = SharedFrameworkAPI(r"C:\development\my_project")

def audit_listener(event):
    api.emit(
        "state_audit",
        {
            "event_type": event.type,
            "path": event.path,
            "value": event.value,
            "txn_id": event.txn_id,
        },
        path="audit/state",
        source="observable_bridge",
    )

listener = api.on_state(audit_listener, bubbles=True)
api.set_state_root("job.id", "JOB-123")
api.off_state(listener)
```

---

## 4) Bootstrap a New Project (Recommended)

Use this when creating new projects so framework features are pre-wired:

```python
from shared_framework import bootstrap_new_project

manifest = bootstrap_new_project(
    project_name="my_new_project",
    workspace_root=r"C:\development",
    overwrite=False,
    create_dashboard_runner=True,
)
print(manifest["project_root"])
```

This scaffolds:
- `defaults.json`
- `config.json`
- `bootstrap_manifest.json`
- `src/runtime.py`
- `src/main.py`
- `src/build_dashboard.py` (optional)
- `src/data_tools.py` (optional, enabled by default)
- `tests/__init__.py`

---

## 5) Regex + JSON Shape Tooling

Use the API directly:

```python
from shared_framework import SharedFrameworkAPI

api = SharedFrameworkAPI(r"C:\development\my_project")

pattern = api.synthesize_regex("ID-4457-XYZ")
general_pattern = api.regex_from_examples(["A12X", "B34Y", "C99Z"])

shape = api.build_json_shape_from_file(r"C:\development\my_project\data\input.json")
merged = api.build_merged_json_shape(r"C:\development\my_project\data", pattern="*.json")
```

If you bootstrap a project, you also get `src/data_tools.py` with helpers to run these operations quickly.

---

## 6) Logging System (Profiles, Decorators, Sinks)

The framework includes an event-driven logging system with profile-based defaults, filters, redaction, and pluggable sinks.

```python
from shared_framework import SharedFrameworkAPI

api = SharedFrameworkAPI(r"C:\development\my_project")

# Profile + baseline behavior
api.set_logging_profile("developer")
api.set_logging_level("DEBUG")

# Add global tags/categories and context
api.add_log_tags("project", "demo")
api.set_log_categories("runtime")
api.add_log_context(user="alice", request_id="REQ-42")

# Adjust redaction and omit rules
api.set_log_redaction_rules(keys=["password", "token", "secret"])
api.set_log_omit_rules(modules=["third_party.noisy_module"])

# Emit direct records
api.log_event("app.started", message="service booted", category="runtime")

# Decorator-based call logging
@api.log_call(
    event_name="service.compute",
    include_args=True,
    include_return=True,
    expected_types={"x": int, "y": int},
)
def add(x, y):
    return x + y

print(add(2, 3))

# Read in-memory bounded ring buffer (5 MB default)
recent = api.get_log_buffer(limit=20)
print(len(recent))
```

By default, normal and production profiles keep args/return capture off. Developer and kitchen_sink profiles enable richer call metadata.

---

## 7) Bootstrap + Register in Workspace Graph

If you also want immediate indexing in the runtime relationship model:

```python
from shared_framework.project_integration_example import WorkspaceProjectIntegrationExample

example = WorkspaceProjectIntegrationExample(workspace_root=r"C:\development")
result = example.bootstrap_and_register("my_new_project", overwrite=False)
print(result["bootstrap_manifest"]["project_root"])
print(result["project_summary"]["registered_modules"])
```

---

## 8) Generate Relationship Dashboard

Generate an interactive HTML dashboard:

```python
from shared_framework import generate_project_dashboard

path = generate_project_dashboard(
    workspace_root=r"C:\development",
    project_names=["my_new_project"],
    max_projects=1,
    max_modules_per_project=120,
    filename="project_dashboard.html",
)
print(path)
```

The dashboard includes:
- interactive relationship graph
- project/tag heatmaps
- Sankey-style relationship flow
- flow evidence panel
- scenario projection controls

---

## 9) Typical New-Project Workflow

1. Bootstrap the project with `bootstrap_new_project`.
2. Run `src/main.py` once to initialize runtime/config.
3. Add your domain modules under `src/`.
4. Register important runtime objects and tags via `SharedFrameworkAPI`.
5. Generate the dashboard to inspect structure and relationships.
6. Iterate as modules/tags/events evolve.

---

## 10) Notes and Caveats

- The bootstrap provides a strong baseline; it is not a full application architecture.
- Logging defaults are included in config, but advanced logging pipelines are left to project-specific setup.
- Re-running bootstrap with `overwrite=True` will replace generated files.
- Keep tag naming stable and high-signal to preserve search and dashboard clarity.

---

## 11) Main Entry Points

- `SharedFrameworkAPI` — unified runtime surface
- `bootstrap_new_project` — new project scaffolding
- `WorkspaceProjectIntegrationExample` — workspace/project registration model
- `generate_project_dashboard` — interactive HTML relationship dashboard
- `synthesize_regex` / `regex_from_examples` — regex generation helpers
- `build_shape` / `build_merged_shape` — JSON shape analysis helpers
