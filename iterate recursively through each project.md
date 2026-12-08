iterate recursively through each project the entire development workspace and inspect python modules and all data/config files associated with their usage. perform the following steps on each file.

read  each module, and other specified files content. 

if it's code, evaluate all of their classes, methods, functions, objects etc and try to determine what each callable does, what arguments it accepts, and what is returned, etc. make a note of what other calls it makes to determine if they are intrinsically connected and don't work or make sense without the other. 

categorize each by assigning logical tags/meta information and weights to its meachanics and workflows and processes, store these values and weights in a relational manner for comparison, inference, and similarity to every other stored evaluations. 

identify similar, conceptually related workflows, patterns, and purpose. use those identified as alike to comprise/create a list of resuable utility definitions and we'll discuss creating a reusable set of mixins, decorators, and utilities to make the development process better/easier/more rewarding

---
name: lexical_evaluation
description: "Use when you need to inspect a workspace recursively, read Python modules and config/data files, trace callable contracts, classify workflow mechanics, compare patterns across projects, and identify reusable utilities and abstractions."
---

# Lexical Evaluation

Use this skill when the goal is to understand how a workspace or set of projects functions by reading code and associated data/config files, then extracting architecture, relationships, and reusable patterns.

## Objective

Produce a structured workspace analysis that answers:

- What modules, classes, functions, methods, and data/config artifacts exist?
- What each callable does, what arguments it accepts, what it returns, and what dependencies it relies on?
- Which code paths are intrinsically connected and which pieces are orphaned or incomplete?
- Which workflows, processes, and mechanics are conceptually similar across the workspace?
- Which reusable utilities, decorators, mixins, or helper patterns can be extracted for better maintainability and reuse?

## Workflow

1. Define the evaluation scope.
   - Enumerate the workspace and identify all project roots, source folders, and key config/data files.
   - Include Python modules, scripts, package files, JSON/YAML/TOML/env files, schemas, models, and any artifact that influences runtime behavior.
   - Record the boundaries of the analysis so the review remains scoped and comparable across projects.

2. Read and inventory every relevant file.
   - Read each Python module and data/config file in context.
   - Identify classes, functions, methods, constants, objects, configuration blocks, schema definitions, and runtime settings.
   - Note file purpose, module roles, and how the file participates in the broader system.

3. Evaluate each callable in depth.
   - For every function, method, class method, or callable object, determine the purpose and behavior.
   - Infer or document the accepted arguments, parameter shape, keyword usage, and optionality where possible.
   - Identify the return value, output shape, side effects, and likely failure modes.
   - Trace calls to other functions, methods, helpers, data readers, or services to establish dependency chains.
   - Flag intrinsic relationships: functions that logically depend on each other and do not make sense in isolation.

4. Map workflows and mechanics to metadata tags.
   - Assign tags such as orchestration, persistence, parsing, validation, transformation, UI, API, configuration, scheduling, scraping, automation, analysis, or modeling.
   - Identify process-level categories such as workflow, utility, bridge, adapter, state machine, pipeline, or lifecycle manager.
   - Assign relative weights to complexity, coupling, frequency of use, and importance to the overall system.
   - Store relationships in a relational manner so different modules can be compared and clustered by similarity and purpose.

5. Compare project patterns and identify conceptual similarity.
   - Group related modules based on purpose, mechanics, data flow, and behavior.
   - Identify repeated design patterns, helper shapes, orchestration styles, and lifecycle conventions.
   - Compare implementation similarities to find conceptual duplicates, overlap, and near-miss abstractions.
   - Distinguish real reuse opportunities from incidental similarity.

6. Extract reusable utilities and abstraction opportunities.
   - List likely candidate helpers, decorators, mixins, base classes, adapters, and utility functions.
   - Prioritize candidates that are used repeatedly across modules or solve recurring implementation problems.
   - Describe the expected abstraction boundary, common inputs/outputs, and why the pattern is reusable.
   - Frame suggestions in terms of maintainability, reliability, readability, and workflow acceleration.

7. Produce the final evaluation summary.
   - Summarize the major modules, workflows, and architecture of the workspace.
   - Highlight dependencies, pairing functions, broken assumptions, and areas of conceptual overlap.
   - Include a reusable-utility section with concrete proposals and suggested implementation directions.
   - Explain evidence-backed similarities, not just speculative analogies.

## Quality checks

- Ground every finding in direct evidence from code and config/data files.
- Distinguish observed behavior from inferred design intent.
- Treat call relationships as dependencies, not just references.
- Make intrinsic connections explicit when a callable only works in coordination with another.
- Use consistent tags and weighting so modules can be compared across projects.
- Separate utility candidates from unrelated patterns or accidental similarity.
- Prefer actionable recommendations over vague architectural commentary.

## Required output format

Respond with:

1. A structured narrative summary organized by project, module, or workflow.
2. A “callable inventory” section covering purpose, arguments, returns, dependencies, and intrinsic relationships.
3. A “tagging and similarity” section with patterns, weights, and conceptual clusters.
4. A “reusable utility definitions” section proposing mixins, decorators, and helper abstractions.
5. A concise “next steps” section for implementation or follow-up design work.

This skill is meant for analysis and reuse design, not for writing new production code without first establishing the pattern clearly.