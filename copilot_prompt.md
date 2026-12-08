# Shared Framework Project Brief

## Project Purpose

This project provides a reusable, lightweight Python framework for building and bootstrapping structured applications. It unifies state management, filesystem paths, metadata, events, configuration, runtime object relationships, project scaffolding, dashboard generation, regex synthesis, and JSON structural analysis.

The framework is intended to be:

- reusable across multiple Python projects
- suitable for workspace-level tooling
- observable and event-driven
- configurable with layered defaults and overrides
- extensible through graph-based runtime relationships
- capable of generating new project skeletons
- useful for introspecting large JSON datasets and code projects

## Core Features

- Observable nested state through dictionaries and lists
- Path normalization and state traversal
- User and project configuration persistence
- Default and override configuration merging
- Metadata tagging and classification
- Search indexing
- Path-aware event routing and bubbling
- Runtime object registry with relationship graphs
- JSON graph snapshots and JSON export
- Interactive project dashboard generation
- New-project scaffolding
- Workspace project discovery and module registration
- Regex pattern synthesis from representative strings
- Generalized regex synthesis from multiple examples
- Compact structural inspection of large JSON documents
- Merged JSON schema inspection across a collection of files
- Schema drift and missing-key detection
- Human-readable implementation guides and tutorials

## Public Usage Model

The primary user-facing entry point is `SharedFrameworkAPI`.

```python
from shared_framework import SharedFrameworkAPI

api = SharedFrameworkAPI(r"C:\development\my_project")
```

The API provides operations for:

- state management
- path resolution
- object registration
- relationship creation
- tagging and classification
- event subscriptions and emission
- configuration access
- text indexing and searching
- runtime graph snapshots
- regex synthesis
- JSON shape inspection
- merged JSON schema analysis

Direct utility functions are also exported from the package:

- `synthesize_regex`
- `regex_from_examples`
- `build_shape`
- `build_merged_shape`
- `bootstrap_new_project`
- `generate_project_dashboard`

## Workspace Structure

```text
shared_framework/
    __init__.py
    api.py
    bootstrap.py
    config_manager.py
    dashboard_generator.py
    events.py
    framework.py
    implementation_guide.py
    json_shape.py
    json_shape_usage.md
    meta.py
    metadata.py
    observable.py
    pathing.py
    project_integration_example.py
    README.md
    regex_builder.py
    registry.py
    usage_tutorial.py
```

Additional workspace directories include:

```text
generated/
    Project-specific generated demo applications
    Generated runtime, main, dashboard, data-tool, and test files

txtver/
    Text or backup versions of implementation modules
```

## Module Responsibilities

### __init__.py

Defines the package's public API and exports the main framework components.

It should remain the primary package-level integration surface and expose stable classes and functions through `__all__`.

### api.py

Contains `SharedFrameworkAPI`, the recommended high-level interface for consumers.

Responsibilities include:

- composing access to framework services
- exposing path operations
- exposing registry operations
- exposing tagging and metadata operations
- exposing event operations
- exposing configuration operations
- exposing search operations
- exposing regex synthesis
- exposing JSON shape operations
- exporting runtime graph snapshots and JSON

### framework.py

Contains `SharedFramework`, the central runtime composition root.

It creates and owns the shared instances of:

- `ConfigManager`
- `PathRegistry`
- `PathEngine`
- `SearchIndex`
- `TagRegistry`
- `MetaTagEngine`
- `EventBus`
- `RuntimeRegistry`
- `ObservableDict`

It initializes the framework and provides framework-level convenience operations.

The framework implementation should remain cohesive and avoid duplicating API-level behavior. It is the runtime orchestration layer between subsystems.

### config_manager.py

Contains `ConfigManager` and `ConfigDefaults`.

Responsibilities include:

- reading JSON configuration files
- reading JSON defaults files
- recursively merging defaults and overrides
- preserving configuration across sessions
- retrieving and setting nested or flat configuration values
- registering and resolving configuration paths
- maintaining logging, metadata, and path defaults
- persisting configuration to disk

Precedence should remain explicit:

1. Runtime values
2. User configuration
3. Defaults

### observable.py

Provides observable state containers and change event infrastructure.

It includes:

- `ObservableStateMixin`
- `ObservableDict`
- `ObservableList`
- `Transaction`
- `StateEvent`

Its purpose is to notify listeners about nested state mutations, support reactive behavior, batch related updates, and preserve structured event information.

### events.py

Contains the path-aware event bus.

Responsibilities include:

- subscribing to event paths
- filtering events by name or predicate
- emitting structured events
- supporting path bubbling
- avoiding tight coupling between producers and consumers
- associating events with metadata and source objects

Event names should be semantic and stable, such as `config_saved` or `runtime_initialized`.

### pathing.py

Contains path normalization and state traversal utilities.

Its purpose is to provide consistent handling for:

- dotted state paths
- tuple-based normalized paths
- nested dictionary traversal
- nested value assignment
- path joining
- file aliases
- filesystem lookup
- path identity

It distinguishes state paths from filesystem paths when context requires it.

### meta.py

Contains registries and search infrastructure.

It includes:

- `PathRegistry`
- `SearchIndex`
- `TagRegistry`

Responsibilities include:

- mapping names to resolved paths
- storing and retrieving tags
- indexing arbitrary text
- querying indexed content
- preserving attached metadata

### metadata.py

Contains `MetaTagEngine`.

Responsibilities include:

- applying tags to objects or paths
- attaching classifications and metadata
- resolving tags for objects
- finding objects by tag
- associating semantic labels with runtime entities

Tags should represent broad, stable categories, while metadata carries detailed context.

### registry.py

Contains `RuntimeRegistry`.

Its purpose is to maintain an operational relationship graph consisting of:

- runtime nodes
- relationship edges
- object metadata
- node kinds
- tags
- paths
- source information

Responsibilities include:

- registering objects
- connecting graph nodes
- searching by tag or path
- locating neighboring nodes
- generating graph snapshots
- exporting graph state

The registry is a relationship index and diagnostic aid, not the source of truth for domain state.

### bootstrap.py

Contains project bootstrapping infrastructure.

Its main types are:

- `ProjectBootstrapConfig`
- `SharedFrameworkBootstrapper`
- `bootstrap_new_project`

Responsibilities include:

- scaffolding project directories
- creating configuration and defaults files
- creating a runtime module
- creating a main entrypoint
- optionally creating a dashboard runner
- optionally creating a regex and JSON data-tools runner
- writing a bootstrap manifest
- registering framework tooling nodes in generated runtimes
- preserving existing files unless overwrite is explicitly enabled

Generated projects should receive pre-wired framework runtime support rather than duplicating setup logic.

### project_integration_example.py

Contains `WorkspaceProjectIntegrationExample`.

It demonstrates how a multi-project workspace can be modeled in the framework.

Responsibilities include:

- scanning workspace projects
- selecting project directories
- registering projects as runtime nodes
- discovering Python modules
- registering modules as runtime nodes
- inferring tags from module names and locations
- linking projects to modules
- indexing project summaries
- bootstrapping and registering a project
- producing a workspace integration snapshot

This module is an integration example and reference implementation for real workspace tooling.

### dashboard_generator.py

Contains project relationship dashboard generation.

Responsibilities include:

- collecting project and module data
- creating graph and relationship visualizations
- generating project/tag heatmaps
- generating Sankey-style relationship views
- adding scenario and projection controls
- producing an HTML dashboard
- exporting a usable dashboard file

The generated dashboard should be a diagnostic and exploration tool for runtime and project relationships.

### implementation_guide.py

Contains lightweight framework documentation data structures:

- `ImplementationGuide`
- `ComponentGuide`
- `UsageExample`
- `Caveat`

Responsibilities include:

- explaining framework components
- recording use cases
- documenting caveats
- providing mitigations
- presenting practical code examples
- producing structured implementation guidance

### usage_tutorial.py

Contains `SharedFrameworkTutorial`.

Responsibilities include:

- providing a quick-start example
- listing common workflows
- defining framework use cases
- documenting command names
- providing a development checklist
- assembling a tutorial summary

It should remain practical and concise rather than duplicating implementation details.

### regex_builder.py

Provides regex synthesis utilities.

Main functions:

- `synthesize_regex(example)`
- `regex_from_examples(examples)`

`Synthesize_regex` converts sequences of:

- digits
- letters
- non-word characters

into a generalized regex pattern.

Examples:

- `ID-4457-XYZ` becomes `[A-Za-z]+\-\d+\-[A-Za-z]+`
- `A12X`, `B34Y`, and `C99Z` become a shared generalized pattern

The module currently uses lightweight character and column-based inference. It is intended for simple pattern assistance, not for fully general regex induction.

### json_shape.py

Provides compact JSON structural analysis.

Capabilities include:

- type summaries
- object key counts
- sampled keys
- array lengths
- array element shape
- scalar sample values
- depth limiting
- key-count limiting
- path-specific limits
- wildcard path limits
- exact path inclusion
- merged folder scans
- parse-error reporting
- schema consistency checks
- missing-path detection
- union of distinct values
- enum-like field discovery
- numeric-ID key collapsing
- command-line execution
- JSON output files

Use cases include:

- inspecting large datasets
- detecting schema drift
- validating newly generated JSON
- understanding team or season datasets
- identifying missing fields
- discovering enum-like values
- inspecting JSON before building database loaders or transforms

### json_shape_usage.md

Contains detailed usage documentation for json_shape.py.

It should describe:

- command-line usage
- depth and sample controls
- merge mode
- schema drift detection
- recursive and non-recursive scans
- output-file generation
- practical real-world workflows

### README.md

Is the main human-facing documentation for the package.

It should explain:

- project purpose
- quick start
- core capabilities
- bootstrap usage
- regex and JSON tooling
- workspace integration
- dashboard generation
- typical project workflow
- caveats
- primary entry points

## Generated Project Structure

A bootstrapped project normally receives:

```text
project_name/
    defaults.json
    config.json
    bootstrap_manifest.json
    src/
        __init__.py
        runtime.py
        main.py
        build_dashboard.py
        data_tools.py
    tests/
        __init__.py
    dashboards/
```

### Generated runtime.py

Creates the framework API instance and registers:

- the project node
- regex tooling node
- JSON-shape tooling node
- runtime initialization event

It also contains fallback import logic to locate the shared framework package from its surrounding workspace.

### Generated main.py

Initializes the runtime and persists a runtime-started configuration value.

### Generated `build_dashboard.py`

Imports the dashboard generator and creates a dashboard for the bootstrapped project.

### Generated `data_tools.py`

Provides helper functions for:

- synthesizing a regex from one example
- synthesizing a regex from multiple examples
- inspecting a JSON file
- merging JSON schema details across a folder

## Architectural Flow

```text
SharedFrameworkAPI
        |
        v
SharedFramework
        |
        +-- ConfigManager
        +-- PathEngine
        +-- PathRegistry
        +-- MetaTagEngine
        +-- TagRegistry
        +-- SearchIndex
        +-- EventBus
        +-- RuntimeRegistry
        +-- ObservableDict
        +-- Regex utilities
        +-- JSON shape utilities
```

The request flow should normally be:

```text
Caller
  -> SharedFrameworkAPI
  -> SharedFramework
  -> Specialized subsystem
  -> EventBus / Registry updates
  -> Result or persisted state
```

## Engineering Preferences

When modifying this project:

- preserve backward compatibility
- keep modules small and cohesive
- expose high-level operations through `SharedFrameworkAPI`
- place reusable runtime logic in `SharedFramework`
- keep standalone utility functions importable
- use path-aware event routing
- use stable, high-signal tags
- keep graph relationships explicit
- avoid storing business state only in the registry
- preserve the distinction between defaults, runtime state, and user configuration
- avoid overwriting generated project files unless explicitly requested
- add validation and meaningful errors to utility inputs
- document newly added public APIs
- emit events for significant framework operations
- update implementation guides and README documentation when architecture changes

## Known Design Caveats

- Regex synthesis is heuristic and not guaranteed to infer intended validation constraints.
- JSON shape analysis may truncate keys and arrays intentionally.
- Numeric object keys are collapsed by merge logic to avoid path explosion.
- Merge mode limits collected scalar values to prevent unbounded memory growth.
- Generated project import logic assumes the shared framework remains reachable from the workspace.
- Re-running bootstrap with overwrite enabled can replace generated customizations.
- The runtime registry is a diagnostic and relationship map, not a replacement for domain state storage.
- Excessive tag use can make searching and classification noisy.
- Excessive graph relationships can obscure meaningful architecture.
- Large JSON trees require depth, key, and path limits to remain compact.