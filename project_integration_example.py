from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence

from .api import SharedFrameworkAPI
from .bootstrap import bootstrap_new_project


class WorkspaceProjectIntegrationExample:
    """Concrete integration example for a multi-project workspace.

    This model treats each project folder as a runtime "project" node and each
    Python file as a "module" node. The shared framework then links these nodes
    using path identity, metadata tags, and the runtime registry graph.

    The example is intentionally lightweight and practical. It is designed to
    illustrate how to model a workspace of many independent Python projects with a
    shared configuration, tag taxonomy, and event-driven runtime model.
    """

    DEFAULT_PROJECTS = [
        "pyEye",
        "ai_conversation_and_vocablular_custom",
        "browser_draw",
        "shared_framework",
        "workspace_mcp",
    ]

    def __init__(
        self,
        workspace_root: str | Path = r"C:\development",
        project_names: Optional[Sequence[str]] = None,
        max_projects: int = 5,
        max_modules_per_project: int = 40,
    ):
        self.workspace_root = Path(workspace_root).resolve()
        self.api = SharedFrameworkAPI(self.workspace_root)
        self.project_names = list(project_names or self.DEFAULT_PROJECTS)
        self.max_projects = max_projects
        self.max_modules_per_project = max_modules_per_project

    def _select_projects(self) -> List[str]:
        if self.project_names:
            selected = []
            seen = set()
            for name in self.project_names:
                if name in seen:
                    continue
                candidate = self.workspace_root / name
                if candidate.exists() and candidate.is_dir():
                    selected.append(name)
                    seen.add(name)
            if selected:
                return selected[: self.max_projects]

        candidates: List[tuple[int, str, Path]] = []
        for child in sorted(self.workspace_root.iterdir()):
            if not child.is_dir():
                continue
            py_files = list(child.rglob("*.py"))
            if py_files:
                candidates.append((len(py_files), child.name, child))

        candidates.sort(key=lambda item: (-item[0], item[1]))
        return [name for _, name, _ in candidates[: self.max_projects]]

    def _infer_tags(self, relative_path: Path) -> set[str]:
        lower_name = relative_path.as_posix().lower()
        tags = {"python_module", "workspace_member"}

        if "config" in lower_name or "settings" in lower_name:
            tags.add("config")
        if "state" in lower_name or "observer" in lower_name or "event" in lower_name:
            tags.add("state")
            tags.add("event")
        if "path" in lower_name or "route" in lower_name or "router" in lower_name:
            tags.add("pathing")
        if "meta" in lower_name or "tag" in lower_name or "registry" in lower_name:
            tags.add("metadata")
        if "model" in lower_name or "schema" in lower_name:
            tags.add("model")
        if "ui" in lower_name or "view" in lower_name or "widget" in lower_name:
            tags.add("ui")
        if "test" in lower_name:
            tags.add("test")
        if "server" in lower_name or "api" in lower_name:
            tags.add("service")
        if "sql" in lower_name or "db" in lower_name:
            tags.add("persistence")

        return tags

    def register_project(self, project_name: str) -> Dict[str, Any]:
        project_dir = self.workspace_root / project_name
        if not project_dir.exists():
            raise FileNotFoundError(f"Project directory not found: {project_dir}")

        py_files = sorted(project_dir.rglob("*.py"))
        file_count = len(py_files)
        sample_files = [p.relative_to(project_dir).as_posix() for p in py_files[:5]]

        project_path = f"projects/{project_name}"
        project_key = f"project:{project_name}"

        self.api.register_object(
            project_key,
            {
                "name": project_name,
                "root": str(project_dir),
                "module_count": file_count,
                "sample_files": sample_files,
            },
            kind="project",
            path=project_path,
            tags={"project", "workspace", project_name},
            source="workspace_integration_example",
        )

        self.api.tag(
            project_key,
            "project-root",
            value={"path": project_path, "module_count": file_count},
            source="workspace_integration_example",
            purpose="root container for a project",
            project_name=project_name,
        )

        self.api.emit(
            "project_registered",
            {"project": project_name, "module_count": file_count},
            path=project_path,
            source="workspace_integration_example",
            meta={"kind": "project"},
        )

        modules: List[Dict[str, Any]] = []
        module_count = 0

        for file_path in py_files[: self.max_modules_per_project]:
            relative_path = file_path.relative_to(project_dir)
            module_name = relative_path.with_suffix("").as_posix().replace("/", ".")
            module_key = f"project:{project_name}:module:{module_name}"
            tags = self._infer_tags(relative_path)
            tags.add(project_name)
            tags.add("project_module")

            module_payload = {
                "project": project_name,
                "module_name": module_name,
                "relative_path": relative_path.as_posix(),
                "file_size": file_path.stat().st_size,
            }

            self.api.register_object(
                module_key,
                module_payload,
                kind="python_module",
                path=f"{project_path}/modules/{relative_path.as_posix()}",
                tags=tags,
                project=project_name,
                relative_path=relative_path.as_posix(),
                source="workspace_integration_example",
            )

            self.api.connect(project_key, module_key, kind="contains", project=project_name)
            modules.append({
                "key": module_key,
                "module_name": module_name,
                "relative_path": relative_path.as_posix(),
                "tags": sorted(tags),
            })
            module_count += 1

        summary = {
            "project_name": project_name,
            "project_path": project_path,
            "module_count": file_count,
            "registered_modules": module_count,
            "sample_files": sample_files,
            "modules": modules,
        }
        self.api.index_search_text(
            f"project_summary:{project_name}",
            json.dumps(summary, sort_keys=True),
            project=project_name,
            kind="project_summary",
        )
        return summary

    def bootstrap_project(self, project_name: str, *, overwrite: bool = False, create_dashboard_runner: bool = True) -> Dict[str, Any]:
        """Bootstrap a new project so framework runtime capabilities are available from day one."""
        manifest = bootstrap_new_project(
            project_name=project_name,
            workspace_root=self.workspace_root,
            overwrite=overwrite,
            create_dashboard_runner=create_dashboard_runner,
        )
        self.api.emit(
            "project_bootstrapped",
            {"project": project_name, "project_root": manifest["project_root"]},
            path=f"projects/{project_name}",
            source="workspace_integration_example",
            meta={"kind": "bootstrap"},
        )
        self.api.register_object(
            f"bootstrap:{project_name}",
            manifest,
            kind="bootstrap_manifest",
            path=f"projects/{project_name}/bootstrap",
            tags={"bootstrap", "project", project_name},
            source="workspace_integration_example",
        )
        return manifest

    def bootstrap_and_register(self, project_name: str, *, overwrite: bool = False, create_dashboard_runner: bool = True) -> Dict[str, Any]:
        """Bootstrap a project and immediately register its modules in the runtime graph."""
        manifest = self.bootstrap_project(
            project_name=project_name,
            overwrite=overwrite,
            create_dashboard_runner=create_dashboard_runner,
        )
        project_summary = self.register_project(project_name)
        return {"bootstrap_manifest": manifest, "project_summary": project_summary}

    def build_integration(self) -> Dict[str, Any]:
        selected = self._select_projects()
        project_summaries = []
        pattern_counts: Dict[str, int] = {}

        for project_name in selected:
            summary = self.register_project(project_name)
            project_summaries.append(summary)

            for module in summary["modules"]:
                for tag in module["tags"]:
                    pattern_counts[tag] = pattern_counts.get(tag, 0) + 1

        self.api.emit(
            "workspace_integrated",
            {
                "project_count": len(project_summaries),
                "projects": [item["project_name"] for item in project_summaries],
                "pattern_counts": pattern_counts,
            },
            path="projects",
            source="workspace_integration_example",
            meta={"kind": "workspace_summary"},
        )

        return {
            "workspace_root": str(self.workspace_root),
            "projects": project_summaries,
            "pattern_counts": dict(sorted(pattern_counts.items())),
            "registry_snapshot": self.api.graph_snapshot(),
            "example_queries": {
                "by_project_tag": ["project:pyEye", "project:ai_conversation_and_vocablular_custom"],
                "by_pattern": ["state", "config", "metadata", "pathing", "ui"],
                "by_registry_relation": ["contains", "project"],
            },
        }

    def run(self) -> Dict[str, Any]:
        return self.build_integration()


if __name__ == "__main__":
    example = WorkspaceProjectIntegrationExample()
    result = example.run()
    print(json.dumps({
        "workspace_root": result["workspace_root"],
        "projects": [project["project_name"] for project in result["projects"]],
        "pattern_counts": result["pattern_counts"],
    }, indent=2, sort_keys=True))
