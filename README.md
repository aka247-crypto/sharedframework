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

### Simple call logging to a file

```python
from pathlib import Path
from sharedframework import LoggingManager

with LoggingManager(
    workspace_root=Path.cwd(),
    event_bus=None,
    config={"sinks": {
        "console": {"enabled": False},
        "file": {"enabled": True, "path": "logs/app.log"},
    }},
) as logs:
    @logs.log_call
    def double(value):
        return value * 2

    @logs.log_call
    class Service:
        def __init__(self, value):
            self.value = value

        @logs.log_call
        def compute(self):
            return double(self.value)

    Service(3).compute()
```

`@logs.log_call`, `@hooks.call`, and `@api.log_call` also accept parentheses
and options, as in the examples below. They log successful calls and exceptions
(which are re-raised), including calls to async functions. Decorating a class
wraps its `__init__` in place, preserving the class; decorate methods separately.
It logs initialization, not failures in `__new__` or a custom metaclass
`__call__`. Generator bodies execute after the decorator logs the call.

The file sink is disabled by default; enable it as shown. Records are subject
to configured levels and filters. File writes are asynchronous, so call
`logs.flush()` to wait for them or `logs.close()` at shutdown (the context
manager above closes automatically). Arguments and return values are excluded
by default; enable them only when their contents are safe to log.

### FastAPI, Python, and browser logging

The file sink queues writes on a background thread. Files rotate by the record's
local date: `logs/app.log` becomes `logs/YYYY_MM_DD_app.log`, with one JSON
record per line by default. Independent processes writing the same file use an
advisory lock; all writers must use this sink and a filesystem that supports
the platform's file locks. Old files are not automatically removed. The console,
in-memory buffer, custom sinks, and event callbacks still run synchronously.

For example, install FastAPI and Uvicorn in your application and create the
manager inside each worker (do not create it before forking or use Gunicorn
preloading):

```python
# main.py -- replace my_app.auth with your application's authentication
import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from my_app.auth import require_authenticated_user
from sharedframework import LoggingManager
from sharedframework.events import EventBus
from sharedframework.fastapi_logging import create_browser_log_router


def create_app():
    logs = LoggingManager(
        workspace_root=Path(__file__).resolve().parent,
        event_bus=EventBus(),
        config={
            "level": "DEBUG",
            "sinks": {
                "console": {"enabled": False},
                "file": {"enabled": True, "level": "DEBUG", "path": "logs/app.log"},
            },
        },
    )

    @asynccontextmanager
    async def lifespan(app):
        # Capture root Python logging and Uvicorn, including access logs.
        # Replace existing handlers to avoid duplicate stream capture.
        logs.capture_python_logging(replace_handlers=True)
        # Capture uncaught exceptions written to stderr. Enable stdout only
        # if you also want every print() written by this process.
        logs.capture_standard_streams(stdout=False, stderr=True)
        try:
            yield
        finally:
            await asyncio.to_thread(logs.close)

    app = FastAPI(lifespan=lifespan)
    app.include_router(create_browser_log_router(
        logs, dependencies=[require_authenticated_user]
    ))
    app.state.logs = logs
    return app
```

Run `uvicorn main:create_app --factory`. Logs emitted before the lifespan starts
or after it finishes are not captured. To capture only named Python loggers, pass for example
`logger_names=("my_app", "uvicorn", "uvicorn.access")` to
`capture_python_logging`. Uvicorn's normal logging configuration must be in
place before attaching the hooks. `replace_handlers=True` temporarily removes
the selected loggers' existing handlers, including file handlers; `close()`
restores them and the original levels and propagation. Without replacement,
output written through captured streams can be recorded twice.
Stream capture intercepts Python text writes, not subprocess output or direct
file-descriptor/binary writes. Handled exceptions must be explicitly logged.

Copy `browser_logging.js` into the Vue frontend (or import it from a shared
monorepo path) and install it before mounting:

```js
import { createApp } from "vue"
import App from "./App.vue"
import { installBrowserLogging } from "./browser_logging.js"

const app = createApp(App)
const stopLogging = installBrowserLogging({ app, endpoint: "/api/client-logs" })
app.mount("#app")
// Call stopLogging() when disposing the app or replacing it during hot reload.
```

This captures `console.debug/log/info/warn/error`, Vue errors, window errors,
and unhandled promise rejections. Requests use same-origin credentials; proxy
`/api` to FastAPI or explicitly adapt transport and CORS for another origin.
Delivery is best-effort, including during page unload. Failures are reported to
the original browser console without recursively generating log requests.

For a complete local demonstration, see `examples/logging_example.py`,
`examples/vue_logging_example.js`, and `examples/vite.config.js`. Run the
backend command in the Python example's docstring; copy the Vue example and
`browser_logging.js` into an existing Vue 3/Vite project's `src/`, merge the
example proxy into its Vite configuration, and start Vite. Its local-only
authorization check is for demonstration, not production authentication.

**Secure the ingestion route** with application-provided authorization
dependencies, CSRF protection when using cookies, rate limits, and a request
body-size limit at the proxy/server. Browser events are untrusted; never expose
the endpoint without appropriate controls. The optional `transform` callback
can redact or discard browser entries before sending. Structured key redaction
does not sanitize free-form console messages, tracebacks, state previews, or
event payloads: avoid secrets and personal data in all of them.

`flush()` waits for queued file writes and raises if any failed; `close()`
restores capture hooks and drains the writer. Use `await asyncio.to_thread(...)`
for these blocking lifecycle operations in an async application. Write failures
also appear on the original stderr. A successful `emit()` or HTTP 204 means the
record was accepted, not that it was persisted. The queue is in memory and
unbounded; crashes can lose pending records and sustained overload can exhaust
memory. Shutdown should stop producers before closing the manager.

### State and event hooks

`LoggingHooks` provides opt-in, removable subscriptions to observable state and
the event bus. This complete example writes both types of record to a file:

```python
from pathlib import Path
from sharedframework import LoggingHooks, LoggingManager, ObservableDict
from sharedframework.events import EventBus

state = ObservableDict()
bus = EventBus()
with LoggingManager(
    workspace_root=Path.cwd(),
    event_bus=bus,
    config={
        "level": "DEBUG",
        "sinks": {
            "console": {"enabled": False},
            "file": {"enabled": True, "level": "DEBUG", "path": "logs/app.log"},
        },
    },
) as logs, LoggingHooks(logs) as hooks:
    unwatch_state = hooks.watch_state(state, key="status")
    hooks.watch_events(bus, "orders")  # payloads are excluded by default

    state["status"] = "ready"
    bus.emit("created", path="orders")

    unwatch_state()  # optional; stop watching just this state
# hooks detach before logs closes and drains the file writer
```

The records are written to `logs/YYYY_MM_DD_app.log`. State changes use DEBUG
level and only include value previews if `context.include_state_values` is
enabled. Omit `key` to watch all state changes; use `event_type` or
`event_name` to filter subscriptions.

Set `include_payload=True` on `watch_events` only when payloads are safe to
log. `SharedFramework` already attaches
its own state-change listener, so adding another for the same state will produce
duplicate records.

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
