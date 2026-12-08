"""json_shape.py — inspect a large JSON file and emit a compact structural
"shape" summary: key names, value types, array lengths, and a few sample
values, without dumping the full data.

Usage:
    python json_shape.py path/to/big_file.json
    python json_shape.py path/to/big_file.json --max-depth 5 --samples 2
    python json_shape.py path/to/big_file.json --depth-limits "0=1,1=1,2=60" --out shape_out.json
    python json_shape.py path/to/big_file.json --path-limits "root=1,*=1,*.*=60" --out shape_out.json
    python json_shape.py path/to/big_file.json --include-paths "ATL.0022401186,CLE"

    # Merge mode: scan every JSON file in a folder, verify schema
    # consistency, and collect the union of distinct scalar values.
    python json_shape.py data\teams --merge --out teams_merged_shape.json
    python json_shape.py data\teams --merge --pattern "*_data.json"
"""
import argparse
import fnmatch
import json
import sys
from pathlib import Path
from typing import Any


def _type_name(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int):
        return "int"
    if isinstance(value, float):
        return "float"
    if isinstance(value, str):
        return "str"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    return type(value).__name__


def _sample_value(value: Any, max_len: int = 60) -> Any:
    """Return a short, JSON-safe preview of a scalar value."""
    if isinstance(value, str):
        return value if len(value) <= max_len else value[: max_len - 3] + "..."
    return value


def _match_key_limit(
    path: str,
    depth: int,
    depth_limits: dict[int, int],
    path_limits: dict[str, int],
    default_limit: int,
) -> int:
    """Resolve key sample limit using specific path patterns first, then depth limits."""
    lookup = path if path else "root"

    # 1. Exact path match (e.g., "ATL.0022401186=60" or "root=1")
    if lookup in path_limits:
        return path_limits[lookup]

    # 2. Segment-aware wildcard path match (e.g., "ATL.*=5" or "*.*=60")
    lookup_parts = lookup.split(".")
    sorted_patterns = sorted(
        path_limits.items(),
        key=lambda item: (len(item[0].split(".")), item[0] != "*"),
        reverse=True,
    )
    for pattern, limit in sorted_patterns:
        pat_parts = pattern.split(".")
        if len(pat_parts) == len(lookup_parts) and all(
            fnmatch.fnmatch(seg, pat) for seg, pat in zip(lookup_parts, pat_parts)
        ):
            return limit

    # 3. Depth-level fallback (e.g., 0=1, 1=1, 2=60)
    if depth in depth_limits:
        return depth_limits[depth]

    return default_limit


def _select_keys(
    keys: list[str],
    current_path: str,
    limit: int,
    include_paths: list[str],
) -> list[str]:
    """Pick exact keys matching include_paths first, then fill up to `limit`."""
    if not include_paths:
        return keys[:limit]

    forced: list[str] = []
    for k in keys:
        child_path = f"{current_path}.{k}" if current_path else k
        for inc in include_paths:
            if (
                fnmatch.fnmatch(child_path, inc)
                or inc.startswith(child_path + ".")
                or fnmatch.fnmatch(child_path, inc + ".*")
            ):
                if k not in forced:
                    forced.append(k)

    if forced:
        remaining = max(0, limit - len(forced))
        extras = [k for k in keys if k not in forced][:remaining]
        return forced + extras
    return keys[:limit]


def _shape_of(
    value: Any,
    depth: int,
    max_depth: int,
    samples: int,
    key_sample_limit: int,
    current_path: str = "",
    depth_limits: dict[int, int] | None = None,
    path_limits: dict[str, int] | None = None,
    include_paths: list[str] | None = None,
) -> Any:
    """Recursively build a shape description for `value` with depth and path controls."""
    if depth > max_depth:
        return f"<{_type_name(value)}: max-depth reached>"

    depth_limits = depth_limits or {}
    path_limits = path_limits or {}
    include_paths = include_paths or []

    if isinstance(value, dict):
        keys = list(value.keys())
        effective_limit = _match_key_limit(
            current_path, depth, depth_limits, path_limits, key_sample_limit
        )
        sample_keys = _select_keys(keys, current_path, effective_limit, include_paths)

        result: dict = {
            "_type": "object",
            "_key_count": len(keys),
            "_sample_keys": sample_keys,
        }
        if len(keys) > len(sample_keys):
            result["_keys_truncated"] = True

        children = {}
        for k in sample_keys:
            child_path = f"{current_path}.{k}" if current_path else k
            children[k] = _shape_of(
                value[k],
                depth + 1,
                max_depth,
                samples,
                key_sample_limit,
                current_path=child_path,
                depth_limits=depth_limits,
                path_limits=path_limits,
                include_paths=include_paths,
            )
        result["_children"] = children
        return result

    if isinstance(value, list):
        result: dict = {
            "_type": "array",
            "_length": len(value),
        }
        if value:
            child_path = f"{current_path}[]" if current_path else "[]"
            result["_element_shape"] = _shape_of(
                value[0],
                depth + 1,
                max_depth,
                samples,
                key_sample_limit,
                current_path=child_path,
                depth_limits=depth_limits,
                path_limits=path_limits,
                include_paths=include_paths,
            )
            if all(not isinstance(v, (dict, list)) for v in value[:samples]):
                result["_samples"] = [_sample_value(v) for v in value[:samples]]
        return result

    return {"_type": _type_name(value), "_sample": _sample_value(value)}


def build_shape(
    data: Any,
    max_depth: int = 6,
    samples: int = 3,
    key_sample_limit: int = 3,
    depth_limits: dict[int, int] | None = None,
    path_limits: dict[str, int] | None = None,
    include_paths: list[str] | None = None,
) -> Any:
    return _shape_of(
        data,
        depth=0,
        max_depth=max_depth,
        samples=samples,
        key_sample_limit=key_sample_limit,
        current_path="",
        depth_limits=depth_limits,
        path_limits=path_limits,
        include_paths=include_paths,
    )


# ---------------------------------------------------------------------------
# Merge mode: scan a folder, verify schema consistency across files, and
# collect the union of distinct scalar values for "enum-like" fields.
# ---------------------------------------------------------------------------
def _walk_key_paths(
    value: Any,
    path: str,
    key_types: dict,
    key_values: dict,
    max_depth: int,
    depth: int = 0,
) -> None:
    """Recursively record, per dotted key-path, the set of value types seen
    and (for scalars) the set of distinct values seen — across many files.

    Dict keys that look like numeric ids (player_ids, game_ids) are collapsed
    to a wildcard "*" segment so thousands of distinct pids don't explode
    into thousands of distinct paths.
    """
    if depth > max_depth:
        return

    if isinstance(value, dict):
        for k, v in value.items():
            segment = "*" if k.isdigit() else k
            child_path = f"{path}.{segment}" if path else segment
            _walk_key_paths(v, child_path, key_types, key_values, max_depth, depth + 1)
        return

    if isinstance(value, list):
        child_path = f"{path}[]"
        for item in value[:5]:
            _walk_key_paths(item, child_path, key_types, key_values, max_depth, depth + 1)
        return

    key_types.setdefault(path, set()).add(_type_name(value))
    if isinstance(value, (str, int, float, bool)) or value is None:
        vals = key_values.setdefault(path, set())
        if len(vals) < 100:
            vals.add(value)


def _scan_json_files(folder: Path, pattern: str, recursive: bool = True) -> list[Path]:
    """Return matching JSON files under the folder, optionally scanning recursively."""
    if recursive:
        return sorted(folder.rglob(pattern))
    return sorted(folder.glob(pattern))


def build_merged_shape(
    folder: Path,
    pattern: str,
    max_depth: int = 8,
    samples: int = 3,
    key_sample_limit: int = 3,
    depth_limits: dict[int, int] | None = None,
    path_limits: dict[str, int] | None = None,
    include_paths: list[str] | None = None,
    recursive: bool = True,
) -> dict:
    files = _scan_json_files(folder, pattern, recursive=recursive)
    if not files:
        return {
            "error": f"No files matching '{pattern}' found in {folder}",
            "_folder": str(folder),
            "_pattern": pattern,
            "_files_scanned": 0,
            "_schema_consistent": False,
        }

    per_file_key_paths: dict = {}
    key_types: dict = {}
    key_values: dict = {}
    errors: dict = {}

    for f in files:
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except Exception as exc:
            errors[f.name] = str(exc)
            continue

        local_types: dict = {}
        local_values: dict = {}
        _walk_key_paths(data, "", local_types, local_values, max_depth)
        per_file_key_paths[f.name] = set(local_types.keys())

        for path, types in local_types.items():
            key_types.setdefault(path, set()).update(types)
        for path, vals in local_values.items():
            dest = key_values.setdefault(path, set())
            if len(dest) < 100:
                dest.update(list(vals)[: 100 - len(dest)])

    all_paths = set(key_types.keys())
    parsed_files = list(per_file_key_paths.keys())
    if not parsed_files:
        return {
            "_folder": str(folder),
            "_pattern": pattern,
            "_files_scanned": len(files),
            "_files_parsed_ok": 0,
            "_parse_errors": errors,
            "_schema_consistent": False,
            "_error": "No valid JSON files were parsed successfully.",
        }

    inconsistent_paths = {}
    for path in all_paths:
        present_in = [fname for fname, paths in per_file_key_paths.items() if path in paths]
        if len(present_in) != len(parsed_files):
            missing_from = sorted(set(parsed_files) - set(present_in))
            inconsistent_paths[path] = {
                "present_in_count": len(present_in),
                "total_files": len(parsed_files),
                "missing_from_sample": missing_from[:5],
            }

    representative_file = parsed_files[0]
    rep_data = json.loads(open(f"""{folder}/{representative_file}""", encoding="utf-8").read())
    representative_shape = build_shape(
        rep_data,
        max_depth=max_depth,
        samples=samples,
        key_sample_limit=key_sample_limit,
        depth_limits=depth_limits,
        path_limits=path_limits,
        include_paths=include_paths,
    )

    field_summary = {}
    for path in sorted(all_paths):
        types = sorted(key_types[path])
        entry: dict[str, Any] = {"types": types}
        if path in key_values:
            vals = list(key_values[path])
            sorted_vals = sorted(vals, key=lambda v: (v is None, type(v).__name__, str(v)))
            entry["distinct_value_count"] = len(sorted_vals)
            if len(sorted_vals) <= 30:
                entry["distinct_values"] = sorted_vals
            else:
                entry["sample_values"] = sorted_vals[:10]

        field_summary[path] = entry

    return {
        "_folder": str(folder),
        "_pattern": pattern,
        "_files_scanned": len(files),
        "_files_parsed_ok": len(parsed_files),
        "_parse_errors": errors,
        "_schema_consistent": len(inconsistent_paths) == 0,
        "_inconsistent_key_paths": inconsistent_paths,
        "_representative_file": representative_file,
        "_representative_shape": representative_shape,
        "_field_summary": field_summary,
    }


def _parse_depth_limits(raw: str) -> dict[int, int]:
    limits: dict[int, int] = {}
    if not raw:
        return limits
    for pair in raw.split(","):
        if "=" in pair:
            d_key, d_val = pair.strip().split("=", 1)
            limits[int(d_key.strip())] = int(d_val.strip())
    return limits


def _parse_path_limits(raw: str) -> dict[str, int]:
    limits: dict[str, int] = {}
    if not raw:
        return limits
    for pair in raw.split(","):
        if "=" in pair:
            p_key, p_val = pair.strip().split("=", 1)
            limits[p_key.strip()] = int(p_val.strip())
    return limits


def _parse_include_paths(raw: str) -> list[str]:
    if not raw:
        return []
    return [p.strip() for p in raw.split(",") if p.strip()]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Emit a compact structural shape of a large JSON file, or merge shapes across a folder."
    )
    parser.add_argument("json_path", help="Path to a JSON file, or a folder when using --merge.")
    parser.add_argument("--max-depth", type=int, default=6, help="Max recursion depth (default: 6).")
    parser.add_argument(
        "--samples",
        type=int,
        default=3,
        help="Number of sample scalar values to show per array (default: 3).",
    )
    parser.add_argument(
        "--key-sample-limit",
        type=int,
        default=3,
        help="Default number of dict keys to expand per object (default: 3).",
    )
    parser.add_argument(
        "--depth-limits",
        default="",
        help="Comma-separated depth=limit overrides where 0 is root (e.g. '0=1,1=1,2=60').",
    )
    parser.add_argument(
        "--path-limits",
        default="",
        help="Comma-separated path=limit overrides (e.g. 'root=1,*=1,*.*=60').",
    )
    parser.add_argument(
        "--include-paths",
        default="",
        help="Comma-separated exact or wildcard dotted paths to force-expand (e.g. 'ATL.0022401186,BOS').",
    )
    parser.add_argument("--out", default=None, help="Write shape JSON to this file instead of stdout.")
    parser.add_argument(
        "--merge",
        action="store_true",
        help="Treat json_path as a folder; scan all matching files, verify schema "
             "consistency, and collect the union of distinct enum-like values.",
    )
    parser.add_argument(
        "--pattern",
        default="*.json",
        help="Glob pattern for --merge mode (default: *.json). E.g. '*_data.json'.",
    )
    parser.add_argument(
        "--recursive",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Scan subdirectories recursively in --merge mode (default: enabled).",
    )
    args = parser.parse_args()

    path = Path(args.json_path)
    if not path.exists():
        print(f"Path not found: {path}", file=sys.stderr)
        sys.exit(1)

    try:
        parsed_depth_limits = _parse_depth_limits(args.depth_limits)
    except ValueError as exc:
        print(f"Invalid --depth-limits format '{args.depth_limits}': {exc}", file=sys.stderr)
        sys.exit(1)

    try:
        parsed_path_limits = _parse_path_limits(args.path_limits)
    except ValueError as exc:
        print(f"Invalid --path-limits format '{args.path_limits}': {exc}", file=sys.stderr)
        sys.exit(1)

    parsed_includes = _parse_include_paths(args.include_paths)

    if args.merge:
        if not path.is_dir():
            print(f"--merge requires a folder path, got a file: {path}", file=sys.stderr)
            sys.exit(1)
        shape = build_merged_shape(
            path,
            pattern=args.pattern,
            max_depth=args.max_depth,
            samples=args.samples,
            key_sample_limit=args.key_sample_limit,
            depth_limits=parsed_depth_limits,
            path_limits=parsed_path_limits,
            include_paths=parsed_includes,
            recursive=args.recursive,
        )
    else:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            print(f"Invalid JSON in {path}: {exc}", file=sys.stderr)
            sys.exit(1)
        shape = build_shape(
            data,
            max_depth=args.max_depth,
            samples=args.samples,
            key_sample_limit=args.key_sample_limit,
            depth_limits=parsed_depth_limits,
            path_limits=parsed_path_limits,
            include_paths=parsed_includes,
        )

    output = json.dumps(shape, indent=2, ensure_ascii=False, default=str)

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(output, encoding="utf-8")
        print(f"Shape written to {args.out}")
    else:
        print(output)


if __name__ == "__main__":
    main()
