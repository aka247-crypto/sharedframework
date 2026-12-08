from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any


DEFAULT_WORKSPACE_ROOT = r"C:\development"


def _parse_bool(raw: str, default: bool) -> bool:
    value = (raw or "").strip().lower()
    if not value:
        return default
    if value in {"y", "yes", "true", "1"}:
        return True
    if value in {"n", "no", "false", "0"}:
        return False
    raise ValueError(f"Invalid boolean value: {raw}")


def _prompt_text(label: str, default: str | None = None, required: bool = False) -> str:
    while True:
        suffix = f" [{default}]" if default else ""
        raw = input(f"{label}{suffix}: ").strip()
        if raw:
            return raw
        if default is not None:
            return default
        if not required:
            return ""
        print("Value is required.")


def _prompt_bool(label: str, default: bool) -> bool:
    default_hint = "Y/n" if default else "y/N"
    while True:
        raw = input(f"{label} ({default_hint}): ").strip()
        try:
            return _parse_bool(raw, default)
        except ValueError:
            print("Please enter one of: y, n, yes, no, true, false, 1, 0")


def _import_bootstrap_fn():
    try:
        from shared_framework import bootstrap_new_project  # type: ignore

        return bootstrap_new_project
    except ModuleNotFoundError:
        from bootstrap import bootstrap_new_project  # type: ignore

        return bootstrap_new_project


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Interactive bootstrap wizard for shared_framework projects."
    )
    parser.add_argument("--project-name", default=None, help="New project name.")
    parser.add_argument(
        "--workspace-root",
        default=DEFAULT_WORKSPACE_ROOT,
        help=f"Workspace root where the project folder will be created (default: {DEFAULT_WORKSPACE_ROOT}).",
    )
    parser.add_argument("--overwrite", default=None, help="Overwrite generated files if they already exist (y/n).")
    parser.add_argument(
        "--create-dashboard-runner",
        default=None,
        help="Generate src/build_dashboard.py (y/n).",
    )
    parser.add_argument(
        "--create-data-tools-runner",
        default=None,
        help="Generate src/data_tools.py (y/n).",
    )
    parser.add_argument(
        "--enable-full-logging",
        default=None,
        help="Enable full logging by default and write logs to logs/runtime.log (y/n).",
    )
    parser.add_argument(
        "--non-interactive",
        action="store_true",
        help="Do not prompt for missing values; fail if required fields are missing.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print bootstrap result as JSON.",
    )
    parser.add_argument(
        "--open-vscode",
        default=None,
        help="Open VS Code on the new project folder after bootstrap (y/n).",
    )
    return parser


def _resolve_inputs(args: argparse.Namespace) -> dict[str, Any]:
    non_interactive = bool(args.non_interactive)

    project_name = args.project_name
    if not project_name and non_interactive:
        raise ValueError("--project-name is required in --non-interactive mode")
    if not project_name:
        project_name = _prompt_text("Project name", required=True)

    workspace_root = args.workspace_root or DEFAULT_WORKSPACE_ROOT
    if not non_interactive:
        workspace_root = _prompt_text("Workspace root", default=workspace_root, required=True)

    overwrite = False
    if args.overwrite is not None:
        overwrite = _parse_bool(args.overwrite, False)
    elif not non_interactive:
        overwrite = _prompt_bool("Overwrite generated files if they already exist?", default=False)

    create_dashboard_runner = True
    if args.create_dashboard_runner is not None:
        create_dashboard_runner = _parse_bool(args.create_dashboard_runner, True)
    elif not non_interactive:
        create_dashboard_runner = _prompt_bool("Create dashboard runner (src/build_dashboard.py)?", default=True)

    create_data_tools_runner = True
    if args.create_data_tools_runner is not None:
        create_data_tools_runner = _parse_bool(args.create_data_tools_runner, True)
    elif not non_interactive:
        create_data_tools_runner = _prompt_bool("Create data tools runner (src/data_tools.py)?", default=True)

    enable_full_logging = True
    if args.enable_full_logging is not None:
        enable_full_logging = _parse_bool(args.enable_full_logging, True)
    elif not non_interactive:
        enable_full_logging = _prompt_bool(
            "Enable full logging by default and save logs to logs/runtime.log?",
            default=True,
        )

    open_vscode = False
    if args.open_vscode is not None:
        open_vscode = _parse_bool(args.open_vscode, False)
    elif not non_interactive:
        open_vscode = _prompt_bool("Open VS Code on the new project now?", default=False)

    return {
        "project_name": project_name,
        "workspace_root": workspace_root,
        "overwrite": overwrite,
        "create_dashboard_runner": create_dashboard_runner,
        "create_data_tools_runner": create_data_tools_runner,
        "enable_full_logging": enable_full_logging,
        "open_vscode": open_vscode,
    }


def _open_vscode(project_root: str | Path) -> tuple[bool, str]:
    target = str(project_root)
    code_command = shutil.which("code")
    if not code_command:
        return False, "VS Code CLI command 'code' was not found on PATH."

    try:
        subprocess.run([code_command, target], check=False)
        return True, f"Opened VS Code workspace: {target}"
    except OSError as exc:
        return False, f"Failed to launch VS Code: {exc}"


def main() -> int:
    parser = _build_parser()
    args = parser.parse_args()

    try:
        options = _resolve_inputs(args)
        open_vscode = bool(options.pop("open_vscode", False))
        bootstrap_new_project = _import_bootstrap_fn()
        manifest = bootstrap_new_project(**options)
    except Exception as exc:
        print(f"Error: {exc}")
        return 1

    vscode_opened = False
    vscode_message = ""
    if open_vscode:
        vscode_opened, vscode_message = _open_vscode(manifest["project_root"])

    if args.json:
        print(json.dumps(manifest, indent=2, ensure_ascii=False))
        if open_vscode and not vscode_opened:
            print(vscode_message)
        return 0

    print("\nProject bootstrapped successfully.")
    print(f"Project root: {manifest['project_root']}")
    print("\nWritten files:")
    for item in manifest.get("written_files", []):
        print(f"- {item}")

    if manifest.get("bootstrap_log_file"):
        print(f"\nBootstrap log: {manifest['bootstrap_log_file']}")

    if open_vscode:
        if vscode_opened:
            print(f"\n{vscode_message}")
        else:
            print(f"\nCould not open VS Code automatically: {vscode_message}")
            print("Tip: install/enable the 'code' shell command from VS Code.")

    print("\nNext steps:")
    print("1. Open the project folder in VS Code.")
    print("2. Run src/main.py once to initialize runtime/config.")
    print("3. Optionally run src/data_tools.py and src/build_dashboard.py.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
