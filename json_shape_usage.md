# json_shape.py usage guide

This utility inspects JSON files and prints a compact structural summary instead of dumping the entire payload. It is especially useful for large datasets where you want to understand:

- top-level keys
- nested object structure
- array lengths
- representative sample values
- schema drift across many files

The script lives at `data/json_shape.py` and can be used from the repository root with `python.exe` on Windows.

---

## Quick start

### 1) Inspect one JSON file

```powershell
cd c:/development/mlb_refactor_final
python.exe data/json_shape.py data/teams/ATH_data.json
```

Example output (trimmed):

```json
{
  "_type": "object",
  "_key_count": 4,
  "_sample_keys": [
    "roster",
    "pitching",
    "hitting"
  ],
  "_keys_truncated": true,
  "_children": {
    "roster": {
      "_type": "object",
      "_key_count": 50,
      "_sample_keys": [
        "4066",
        "6183",
        "3564"
      ]
    }
  }
}
```

This gives a compact view of the structure without printing thousands of player entries.

### 2) Limit depth for a smaller summary

```powershell
python.exe data/json_shape.py data/teams/ATH_data.json --max-depth 2
```

Use a shallow depth when you only need the top-level and one nested layer.

### 3) Show more array samples

```powershell
python.exe data/json_shape.py data/teams/ATH_data.json --max-depth 3 --samples 5
```

This tells the script to include up to 5 scalar samples for array entries, which is useful when arrays contain short enums or IDs.

### 4) Reduce key expansion to avoid noisy object dumps

```powershell
python.exe data/json_shape.py data/teams/ATH_data.json --max-depth 4 --key-sample-limit 2
```

This is useful when the file contains many id-keyed objects such as `player_id` or `game_id` maps. The script will expand only the first few keys and mark the rest as truncated.

---

## Write structure to an output file

```powershell
python.exe data/json_shape.py data/teams/ATH_data.json --out data/ath_shape.json
```

If the parent folder does not exist, the script will create it automatically.

You can also produce a file for the merged schema view:

```powershell
python.exe data/json_shape.py data/teams --merge --pattern "*_data.json" --out c:/tmp/generated/teams_merged_shape.json
```

This writes a merged schema summary to the target file instead of printing to stdout.

---

## Merge mode: compare many files and detect schema drift

Merge mode is designed for folders of similar JSON files, such as the team data directory.

```powershell
python.exe data/json_shape.py data/teams --merge --pattern "*_data.json"
```

This scans all matching JSON files in the folder (recursively by default) and reports:

- total files inspected
- files that parsed successfully
- files that failed JSON decoding
- key paths present in some files but not others
- types seen at each path
- distinct values where the values are enum-like or low-cardinality

Example output fragment:

```json
{
  "_folder": "data/teams",
  "_pattern": "*_data.json",
  "_files_scanned": 30,
  "_files_parsed_ok": 30,
  "_schema_consistent": false,
  "_inconsistent_key_paths": {
    "roster.*.name": {
      "present_in_count": 29,
      "total_files": 30,
      "missing_from_sample": [
        "LAA_data.json"
      ]
    }
  },
  "_field_summary": {
    "roster.*.bat_side": {
      "types": ["str"],
      "distinct_values": ["L", "R"]
    }
  }
}
```

This is helpful for identifying missing fields, schema drift, and enum-like values across multiple files.

---

## Recursive scans

By default, merge mode scans subdirectories recursively.

```powershell
python.exe data/json_shape.py data --merge --pattern "*_data.json"
```

If you want to restrict the scan to the top level only, use:

```powershell
python.exe data/json_shape.py data --merge --pattern "*_data.json" --no-recursive
```

This is useful if a folder contains nested dumps or backup directories that you do not want included in the union schema.

---

## Typical real-world workflows

### A) Brainstorm a new dataset shape

```powershell
python.exe data/json_shape.py data/teams/SEA_data.json --max-depth 3 --samples 4
```

This quickly shows the expected fields and structure before writing transforms or database loaders.

### B) Compare season files across teams

```powershell
python.exe data/json_shape.py data/teams --merge --pattern "*_data.json" --out data/team_schema_summary.json
```

The output file helps answer questions such as:

- Are all teams using the same keys?
- Are any files missing a field?
- Do field types vary unexpectedly?

### C) Inspect a single large file before ETL work

```powershell
python.exe data/json_shape.py .\data\teams\ATH_data.json --max-depth 4 --samples 3 --key-sample-limit 5
```

This gives a low-noise view of the nested JSON structure before building loaders or schema validators.

### D) Validate a newly generated dataset against a benchmark

```powershell
python.exe data/json_shape.py data/teams --merge --pattern "*_data.json" --out c:/tmp/benchmark_schema.json
```

Then compare the merged summary against the expected schema you want to enforce.

---

## Command reference

```powershell
python.exe data/json_shape.py <path-to-json-or-folder>
    [--max-depth N]
    [--samples N]
    [--key-sample-limit N]
    [--out path/to/output.json]
    [--merge]
    [--pattern "*.json"]
    [--recursive | --no-recursive]
```

### Parameters

- `path-to-json-or-folder`
  - JSON file: inspect one document
  - folder: use with `--merge` to compare many files
- `--max-depth`
  - max recursion depth for object and array inspection
- `--samples`
  - number of scalar samples to show when arrays are processed
- `--key-sample-limit`
  - number of object keys to expand before truncating
- `--out`
  - write JSON output to a file instead of stdout
- `--merge`
  - analyze a folder of JSON files and compare their schemas
- `--pattern`
  - file glob pattern for merge mode, for example `*_data.json`
- `--recursive` / `--no-recursive`
  - control whether merge mode probes nested subdirectories

---

## Practical tips

- Start with `--max-depth 2` when you want a high-level summary.
- Use `--merge` when you suspect schema drift between files.
- Use `--pattern "*_data.json"` for team or matchup datasets.
- Use `--out` when generating a repeatable schema snapshot for debugging or QA.
- Use `--key-sample-limit 2` or `3` to keep large id-keyed objects readable.

---

## Example: full end-to-end team scan

```powershell
cd c:/development/mlb_refactor_final
python.exe data/json_shape.py data/teams --merge --pattern "*_data.json" --max-depth 5 --out data/team_merged_shape.json
```

This produces a single merged schema document that captures the union of observed keys and value patterns across all team JSON files. It is an excellent first step before writing transformation logic, validators, or database schemas.
