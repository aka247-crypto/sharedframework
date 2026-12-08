from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List

try:
    from .logging_system import default_logging_config
except ImportError:
    from logging_system import default_logging_config


@dataclass
class ProjectBootstrapConfig:
    project_name: str
    workspace_root: str | Path = r"C:\development"
    overwrite: bool = False
    create_dashboard_runner: bool = True
    create_data_tools_runner: bool = True
    enable_full_logging: bool = True
    base_tags: List[str] = field(default_factory=lambda: ["project", "runtime", "shared-framework"])


class SharedFrameworkBootstrapper:
    """Create a new project skeleton pre-wired to shared framework capabilities."""

    def __init__(self, config: ProjectBootstrapConfig):
        self.config = config
        self.workspace_root = Path(config.workspace_root).resolve()
        self.project_root = self.workspace_root / config.project_name
        self.bootstrap_log_path = self.project_root / "logs" / "bootstrap.log"
        self._log_bootstrap_event(
            "bootstrapper_initialized",
            "SharedFrameworkBootstrapper initialized.",
            workspace_root=str(self.workspace_root),
            project_root=str(self.project_root),
            enable_full_logging=self.config.enable_full_logging,
        )

    def scaffold(self) -> Dict[str, Any]:
        self._log_bootstrap_event("scaffold_started", "Project scaffolding started.")
        self.project_root.mkdir(parents=True, exist_ok=True)
        src_dir = self.project_root / "src"
        tests_dir = self.project_root / "tests"
        dashboards_dir = self.project_root / "dashboards"
        for folder in (src_dir, tests_dir, dashboards_dir):
            folder.mkdir(parents=True, exist_ok=True)
            self._log_bootstrap_event("directory_ensured", "Ensured scaffold directory exists.", directory=str(folder))

        defaults = {
            "project": {
                "name": self.config.project_name,
                "workspace_root": str(self.project_root),
                "tags": self.config.base_tags,
                "features": {
                    "pathing": True,
                    "metadata": True,
                    "events": True,
                    "registry": True,
                    "dashboard": True,
                    "regex_builder": True,
                    "json_shape": True,
                },
            },
            "runtime": {
                "environment": "development",
                "log_level": "DEBUG" if self.config.enable_full_logging else "INFO",
            },
            "logging": self._bootstrap_logging_defaults(),
        }
        config = {
            "runtime": {
                "environment": "development",
            },
            "dashboard": {
                "output_file": "project_dashboard.html",
                "max_projects": 8,
                "max_modules_per_project": 40,
            },
            "tooling": {
                "json_shape": {
                    "max_depth": 6,
                    "samples": 3,
                    "key_sample_limit": 3,
                }
            },
        }

        written_files: List[str] = []
        written_files.append(self._write_json(self.project_root / "defaults.json", defaults))
        written_files.append(self._write_json(self.project_root / "config.json", config))
        written_files.append(self._write_text(self.project_root / "src" / "__init__.py", ""))
        written_files.append(self._write_text(self.project_root / "tests" / "__init__.py", ""))
        written_files.append(self._write_text(self.project_root / "src" / "runtime.py", self._runtime_module_text()))
        written_files.append(self._write_text(self.project_root / "src" / "main.py", self._main_module_text()))
        if self.config.create_dashboard_runner:
            written_files.append(
                self._write_text(self.project_root / "src" / "build_dashboard.py", self._dashboard_runner_text())
            )
        if self.config.create_data_tools_runner:
            written_files.append(
                self._write_text(self.project_root / "src" / "data_tools.py", self._data_tools_module_text())
            )

        manifest = {
            "project_name": self.config.project_name,
            "project_root": str(self.project_root),
            "enable_full_logging": self.config.enable_full_logging,
            "bootstrap_log_file": str(self.bootstrap_log_path),
            "written_files": written_files,
            "defaults_file": "defaults.json",
            "config_file": "config.json",
        }
        written_files.append(self._write_json(self.project_root / "bootstrap_manifest.json", manifest))
        self._log_bootstrap_event(
            "scaffold_completed",
            "Project scaffolding completed.",
            written_files_count=len(written_files),
            manifest_file=str(self.project_root / "bootstrap_manifest.json"),
        )
        return manifest

    def _write_json(self, path: Path, payload: Dict[str, Any]) -> str:
        return self._write_text(path, json.dumps(payload, indent=2, sort_keys=True) + "\n")

    def _write_text(self, path: Path, content: str) -> str:
        if path.exists() and not self.config.overwrite:
            self._log_bootstrap_event(
                "file_skipped",
                "File exists and overwrite disabled; skipping write.",
                path=str(path),
            )
            return str(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        self._log_bootstrap_event("file_written", "Wrote scaffold file.", path=str(path), size_bytes=len(content.encode("utf-8")))
        return str(path)

    def _log_bootstrap_event(self, event_name: str, message: str, **fields: Any) -> None:
        record = {
            "schema_version": "1.0",
            "log_id": uuid.uuid4().hex,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime()),
            "level": "INFO",
            "event_name": event_name,
            "message": message,
            "component": "bootstrap",
            "project_name": self.config.project_name,
            "workspace_root": str(self.workspace_root),
            "project_root": str(self.project_root),
            "details": fields,
        }
        self.bootstrap_log_path.parent.mkdir(parents=True, exist_ok=True)
        with self.bootstrap_log_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")

    def _bootstrap_logging_defaults(self) -> Dict[str, Any]:
        config = default_logging_config()
        if not self.config.enable_full_logging:
            return config

        config["enabled"] = True
        config["profile"] = "kitchen_sink"
        config["level"] = "DEBUG"
        config["context"] = {
            "include_args": True,
            "include_return": True,
            "include_call_path": True,
            "include_state_values": True,
        }
        config.setdefault("sinks", {})
        config["sinks"]["console"] = {
            "enabled": True,
            "level": "DEBUG",
            "json": False,
        }
        config["sinks"]["file"] = {
            "enabled": True,
            "level": "DEBUG",
            "path": "logs/runtime.log",
            "json": True,
            "retry": {
                "max_attempts": 3,
                "initial_backoff_ms": 25,
                "multiplier": 2.0,
                "max_backoff_ms": 250,
            },
        }
        return config

    def _runtime_module_text(self) -> str:
        return (
            "from __future__ import annotations\n\n"
            "import sys\n"
            "from pathlib import Path\n\n"
            "def _import_shared_framework():\n"
            "    try:\n"
            "        from shared_framework import SharedFrameworkAPI  # type: ignore\n"
            "        return SharedFrameworkAPI\n"
            "    except ModuleNotFoundError:\n"
            "        current = Path(__file__).resolve()\n"
            "        for parent in current.parents:\n"
            "            candidate = parent / 'shared_framework'\n"
            "            if candidate.exists() and candidate.is_dir():\n"
            "                if str(parent) not in sys.path:\n"
            "                    sys.path.insert(0, str(parent))\n"
            "                from shared_framework import SharedFrameworkAPI  # type: ignore\n"
            "                return SharedFrameworkAPI\n"
            "        raise\n\n\n"
            "def create_runtime(workspace_root: str | Path | None = None):\n"
            "    SharedFrameworkAPI = _import_shared_framework()\n"
            "    root = Path(workspace_root).resolve() if workspace_root else Path(__file__).resolve().parents[1]\n"
            "    api = SharedFrameworkAPI(root)\n"
            "    api.register_object(\n"
            f"        'project:{self.config.project_name}',\n"
            f"        {{'name': '{self.config.project_name}', 'root': str(root)}},\n"
            "        kind='project',\n"
            "        path='project',\n"
            "        tags={'project', 'runtime', 'shared-framework'},\n"
            "        source='bootstrap',\n"
            "    )\n"
            "    api.emit('runtime_initialized', {'project_root': str(root)}, path='project', source='bootstrap')\n"
            "    api.register_object(\n"
            "        'tooling:regex_builder',\n"
            "        {'name': 'regex_builder', 'enabled': True},\n"
            "        kind='tooling',\n"
            "        path='project/tooling/regex_builder',\n"
            "        tags={'tooling', 'regex_builder', 'project'},\n"
            "        source='bootstrap',\n"
            "    )\n"
            "    api.register_object(\n"
            "        'tooling:json_shape',\n"
            "        {'name': 'json_shape', 'enabled': True},\n"
            "        kind='tooling',\n"
            "        path='project/tooling/json_shape',\n"
            "        tags={'tooling', 'json_shape', 'project'},\n"
            "        source='bootstrap',\n"
            "    )\n"
            "    return api\n"
        )

    def _main_module_text(self) -> str:
        return (
            "from __future__ import annotations\n\n"
            "from runtime import create_runtime\n\n\n"
            "def _print_sink(record: dict) -> None:\n"
            "    print(f\"[custom-sink] {record['event_name']} level={record['level']}\")\n\n\n"
            "def main() -> None:\n"
            "    api = create_runtime()\n"
            "    api.set_config('runtime.started', True)\n"
            "    api.save_config()\n"
            "    # Logging quickstart: route selected events to your own sink callable.\n"
            "    api.register_log_sink('stdout_quickstart', _print_sink)\n"
            "    api.log_event(\n"
            "        'runtime.quickstart',\n"
            "        message='Custom sink quickstart event',\n"
            "        category='bootstrap',\n"
            "        tags=['quickstart', 'logging'],\n"
            "    )\n"
            "    snapshot = api.graph_snapshot()\n"
            "    print(f\"Runtime initialized with {len(snapshot['nodes'])} nodes and {len(snapshot['edges'])} edges\")\n\n\n"
            "if __name__ == '__main__':\n"
            "    main()\n"
        )

    def _dashboard_runner_text(self) -> str:
        return (
            "from __future__ import annotations\n\n"
            "import sys\n"
            "from pathlib import Path\n\n"
            "def _import_dashboard_generator():\n"
            "    try:\n"
            "        from shared_framework import generate_project_dashboard  # type: ignore\n"
            "        return generate_project_dashboard\n"
            "    except ModuleNotFoundError:\n"
            "        current = Path(__file__).resolve()\n"
            "        for parent in current.parents:\n"
            "            candidate = parent / 'shared_framework'\n"
            "            if candidate.exists() and candidate.is_dir():\n"
            "                if str(parent) not in sys.path:\n"
            "                    sys.path.insert(0, str(parent))\n"
            "                from shared_framework import generate_project_dashboard  # type: ignore\n"
            "                return generate_project_dashboard\n"
            "        raise\n\n\n"
            "def build_dashboard() -> Path:\n"
            "    generate_project_dashboard = _import_dashboard_generator()\n"
            "    project_root = Path(__file__).resolve().parents[1]\n"
            "    output_dir = project_root / 'dashboards'\n"
            "    path = generate_project_dashboard(\n"
            "        workspace_root=project_root.parent,\n"
            "        output_dir=output_dir,\n"
            f"        project_names=['{self.config.project_name}'],\n"
            "        max_projects=1,\n"
            "        max_modules_per_project=120,\n"
            "        filename='project_dashboard.html',\n"
            "    )\n"
            "    print(path)\n"
            "    return path\n\n\n"
            "if __name__ == '__main__':\n"
            "    build_dashboard()\n"
        )

    def _data_tools_module_text(self) -> str:
        return (
            "from __future__ import annotations\n\n"
            "import argparse\n"
            "import json\n"
            "from pathlib import Path\n\n"
            "from runtime import create_runtime\n\n\n"
            "def build_regex(example: str = 'ID-4457-XYZ') -> str:\n"
            "    api = create_runtime()\n"
            "    pattern = api.synthesize_regex(example)\n"
            "    print(pattern)\n"
            "    return pattern\n\n\n"
            "def build_regex_from_examples(examples: list[str] | None = None) -> str:\n"
            "    api = create_runtime()\n"
            "    items = examples or ['A12X', 'B34Y', 'C99Z']\n"
            "    pattern = api.regex_from_examples(items)\n"
            "    print(pattern)\n"
            "    return pattern\n\n\n"
            "def shape_json_file(json_path: str | Path) -> dict:\n"
            "    api = create_runtime()\n"
            "    config = api.get_config('tooling', {}).get('json_shape', {})\n"
            "    shape = api.build_json_shape_from_file(\n"
            "        json_path,\n"
            "        max_depth=config.get('max_depth', 6),\n"
            "        samples=config.get('samples', 3),\n"
            "        key_sample_limit=config.get('key_sample_limit', 3),\n"
            "    )\n"
            "    print(json.dumps(shape, indent=2, ensure_ascii=False, default=str))\n"
            "    return shape\n\n\n"
            "def shape_json_folder(folder: str | Path, pattern: str = '*.json') -> dict:\n"
            "    api = create_runtime()\n"
            "    shape = api.build_merged_json_shape(folder, pattern=pattern)\n"
            "    print(json.dumps(shape, indent=2, ensure_ascii=False, default=str))\n"
            "    return shape\n\n\n"
            "def _build_parser() -> argparse.ArgumentParser:\n"
            "    parser = argparse.ArgumentParser(description='Data tools for regex synthesis and JSON shape analysis.')\n"
            "    subparsers = parser.add_subparsers(dest='command')\n\n"
            "    regex_cmd = subparsers.add_parser('regex', help='Synthesize regex from one example string.')\n"
            "    regex_cmd.add_argument('example', nargs='?', default='ID-4457-XYZ')\n\n"
            "    regex_many_cmd = subparsers.add_parser('regex-many', help='Synthesize regex from multiple examples.')\n"
            "    regex_many_cmd.add_argument('examples', nargs='+')\n\n"
            "    shape_file_cmd = subparsers.add_parser('shape-file', help='Build shape for one JSON file.')\n"
            "    shape_file_cmd.add_argument('json_path')\n\n"
            "    shape_folder_cmd = subparsers.add_parser('shape-folder', help='Build merged shape for a folder of JSON files.')\n"
            "    shape_folder_cmd.add_argument('folder')\n"
            "    shape_folder_cmd.add_argument('--pattern', default='*.json')\n\n"
            "    return parser\n\n\n"
            "def main() -> int:\n"
            "    parser = _build_parser()\n"
            "    args = parser.parse_args()\n\n"
            "    if args.command == 'regex':\n"
            "        build_regex(args.example)\n"
            "        return 0\n"
            "    if args.command == 'regex-many':\n"
            "        build_regex_from_examples(args.examples)\n"
            "        return 0\n"
            "    if args.command == 'shape-file':\n"
            "        shape_json_file(args.json_path)\n"
            "        return 0\n"
            "    if args.command == 'shape-folder':\n"
            "        shape_json_folder(args.folder, pattern=args.pattern)\n"
            "        return 0\n\n"
            "    parser.print_help()\n"
            "    return 0\n\n\n"
            "if __name__ == '__main__':\n"
            "    raise SystemExit(main())\n"
        )


def bootstrap_new_project(
    project_name: str,
    workspace_root: str | Path = r"C:\development",
    overwrite: bool = False,
    create_dashboard_runner: bool = True,
    create_data_tools_runner: bool = True,
    enable_full_logging: bool = True,
) -> Dict[str, Any]:
    workspace = Path(workspace_root).resolve()
    project_root = workspace / project_name
    bootstrap_log_path = project_root / "logs" / "bootstrap.log"

    bootstrap_log_path.parent.mkdir(parents=True, exist_ok=True)

    def _log_prebootstrap(event_name: str, message: str, **details: Any) -> None:
        record = {
            "schema_version": "1.0",
            "log_id": uuid.uuid4().hex,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime()),
            "level": "INFO",
            "event_name": event_name,
            "message": message,
            "component": "bootstrap",
            "project_name": project_name,
            "workspace_root": str(workspace),
            "project_root": str(project_root),
            "details": details,
        }
        with bootstrap_log_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")

    _log_prebootstrap("bootstrap_request_received", "Bootstrap request received.")
    config = ProjectBootstrapConfig(
        project_name=project_name,
        workspace_root=workspace_root,
        overwrite=overwrite,
        create_dashboard_runner=create_dashboard_runner,
        create_data_tools_runner=create_data_tools_runner,
        enable_full_logging=enable_full_logging,
    )
    _log_prebootstrap(
        "project_bootstrap_config_initialized",
        "ProjectBootstrapConfig initiated.",
        overwrite=overwrite,
        create_dashboard_runner=create_dashboard_runner,
        create_data_tools_runner=create_data_tools_runner,
        enable_full_logging=enable_full_logging,
    )
    bootstrapper = SharedFrameworkBootstrapper(config)
    _log_prebootstrap("bootstrapper_init_completed", "SharedFrameworkBootstrapper init completed.")
    return bootstrapper.scaffold()


__all__ = ["ProjectBootstrapConfig", "SharedFrameworkBootstrapper", "bootstrap_new_project"]
