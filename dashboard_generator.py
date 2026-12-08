from __future__ import annotations

import json
from html import escape
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence

from .project_integration_example import WorkspaceProjectIntegrationExample


class ProjectDashboardGenerator:
    """Generate an interactive HTML dashboard for a multi-project workspace.

    The generated page summarizes the selected project folders, module counts,
    inferred tags, relationship patterns, and project-level details in a compact
    single-page dashboard.
    """

    def __init__(
        self,
        workspace_root: str | Path = r"C:\development",
        output_dir: Optional[str | Path] = None,
    ):
        self.workspace_root = Path(workspace_root).resolve()
        self.output_dir = Path(output_dir).resolve() if output_dir else self.workspace_root / "shared_framework" / "generated"
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def collect_data(
        self,
        project_names: Optional[Sequence[str]] = None,
        max_projects: int = 8,
        max_modules_per_project: int = 40,
    ) -> Dict[str, Any]:
        example = WorkspaceProjectIntegrationExample(
            workspace_root=self.workspace_root,
            project_names=list(project_names) if project_names else None,
            max_projects=max_projects,
            max_modules_per_project=max_modules_per_project,
        )
        return example.run()

    def generate(
        self,
        project_names: Optional[Sequence[str]] = None,
        max_projects: int = 8,
        max_modules_per_project: int = 40,
        filename: str = "project_dashboard.html",
    ) -> Path:
        data = self.collect_data(
            project_names=project_names,
            max_projects=max_projects,
            max_modules_per_project=max_modules_per_project,
        )
        html = self.render_html(data)
        output_path = self.output_dir / filename
        output_path.write_text(html, encoding="utf-8")
        return output_path

    def render_html(self, data: Dict[str, Any]) -> str:
        projects = data.get("projects", [])
        pattern_counts = data.get("pattern_counts", {})
        total_modules = sum(project.get("registered_modules", 0) for project in projects)
        total_projects = len(projects)
        unique_tags = sorted({tag for project in projects for module in project.get("modules", []) for tag in module.get("tags", [])})

        project_cards = []
        project_map = {}
        for project in projects:
            project_name = project["project_name"]
            project_map[project_name] = project
            tags = sorted({tag for module in project.get("modules", []) for tag in module.get("tags", [])})
            project_cards.append(
                f"""
                <article class=\"project-card\" data-project=\"{escape(project_name)}\" data-tags=\"{escape(json.dumps(tags))}\">
                  <div class=\"project-card-header\">
                    <h3>{escape(project_name)}</h3>
                    <span class=\"pill\">{project.get('module_count', 0)} files</span>
                  </div>
                  <p>{project.get('registered_modules', 0)} modules indexed</p>
                  <div class=\"tag-row\">{''.join(f'<span class=\"tag\">{escape(tag)}</span>' for tag in tags[:6])}</div>
                </article>
                """
            )

        pattern_html = "".join(
            f"<div class=\"bar-group\"><span>{escape(label)}</span><div class=\"bar\"><div class=\"bar-fill\" style=\"width:{min((count / max(1, max(pattern_counts.values()) if pattern_counts else 1)) * 100, 100)}%\"></div></div><em>{count}</em></div>"
            for label, count in sorted(pattern_counts.items(), key=lambda item: (-item[1], item[0]))
        ) or "<p class=\"empty-state\">No pattern data available.</p>"

        graph_nodes = []
        graph_links = []
        for project in projects:
            project_name = project["project_name"]
            graph_nodes.append({
                "id": project_name,
                "label": project_name,
                "group": "project",
                "size": max(18, min(40, project.get("registered_modules", 0) * 0.8)),
            })
            for module in project.get("modules", [])[:8]:
                module_id = f"{project_name}:{module['module_name']}"
                graph_nodes.append({
                    "id": module_id,
                    "label": module['module_name'],
                    "group": "module",
                    "size": 8,
                })
                graph_links.append({"source": project_name, "target": module_id, "value": 2})

        module_rows = []
        for project in projects:
            for module in project.get("modules", []):
                module_rows.append(
                    f"""
                    <tr data-project=\"{escape(project['project_name'])}\" data-name=\"{escape(module['module_name'])}\" data-tags=\"{escape(json.dumps(module['tags']))}\">
                      <td>{escape(project['project_name'])}</td>
                      <td>{escape(module['module_name'])}</td>
                      <td>{escape(module['relative_path'])}</td>
                      <td>{''.join(f'<span class=\"tag\">{escape(tag)}</span>' for tag in module.get('tags', [])[:8])}</td>
                    </tr>
                    """
                )

        project_details = []
        for project in projects:
            module_list = "".join(
                f"<li><strong>{escape(module['module_name'])}</strong><span>{escape(module['relative_path'])}</span></li>"
                for module in project.get("modules", [])[:12]
            )
            project_details.append(
                f"""
                <section class=\"project-detail\" data-project=\"{escape(project['project_name'])}\">
                  <h3>{escape(project['project_name'])}</h3>
                  <div class=\"meta-grid\">
                    <div><label>Modules</label><strong>{project.get('registered_modules', 0)}</strong></div>
                    <div><label>Sample files</label><strong>{len(project.get('sample_files', []))}</strong></div>
                    <div><label>Path</label><strong>{escape(project.get('project_path', ''))}</strong></div>
                  </div>
                  <ul class=\"module-list\">{module_list}</ul>
                </section>
                """
            )

        graph_json = json.dumps({"nodes": graph_nodes, "links": graph_links})

        top_tags = [
            tag
            for tag, _ in sorted(pattern_counts.items(), key=lambda item: (-item[1], item[0]))
            if tag not in {project["project_name"] for project in projects}
        ][:8]
        if not top_tags:
            top_tags = unique_tags[:8]

        heatmap_rows = []
        peak_intensity = max(pattern_counts.get(tag, 1) for tag in top_tags) if top_tags else 1
        for project in projects:
            project_name = project["project_name"]
            module_tags = [set(module.get("tags", [])) for module in project.get("modules", [])]
            cells = []
            for tag in top_tags:
                count = sum(1 for tags in module_tags if tag in tags)
                alpha = 0.12 + (count / max(1, peak_intensity)) * 0.75
                cells.append(
                    f"<button class=\"heat-cell\" data-project=\"{escape(project_name)}\" data-tag=\"{escape(tag)}\" title=\"{escape(project_name)} · {escape(tag)} · {count}\"><span>{count}</span></button>".replace(
                        "class=\"heat-cell\"",
                        f"class=\"heat-cell\" style=\"background: rgba(56,189,248,{alpha:.3f});\"",
                    )
                )
            heatmap_rows.append(
                f"<div class=\"heat-row\"><div class=\"heat-row-label\">{escape(project_name)}</div>{''.join(cells)}</div>"
            )

        sankey_links = []
        sankey_evidence: Dict[str, List[Dict[str, str]]] = {}
        for project in projects:
            project_name = project["project_name"]
            modules = project.get("modules", [])
            for tag in top_tags:
                matching_modules = [
                    {
                        "module_name": module.get("module_name", ""),
                        "relative_path": module.get("relative_path", ""),
                    }
                    for module in modules
                    if tag in set(module.get("tags", []))
                ]
                if not matching_modules:
                    continue
                sankey_links.append(
                    {
                        "source": project_name,
                        "target": tag,
                        "value": len(matching_modules),
                    }
                )
                sankey_evidence[f"{project_name}|{tag}"] = matching_modules

        sankey_json = json.dumps(
            {
                "projects": [project["project_name"] for project in projects],
                "tags": top_tags,
                "links": sankey_links,
                "evidence": sankey_evidence,
            }
        )

        base_links = len(graph_links)
        base_modules = total_modules

        return f"""<!DOCTYPE html>
<html lang=\"en\">
<head>
  <meta charset=\"UTF-8\" />
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\" />
  <title>Project Relationship Dashboard</title>
  <style>
    :root {{
      --bg: #0f172a;
      --panel: #111827;
      --panel-2: #1f2937;
      --card: #0b1220;
      --accent: #38bdf8;
      --accent-2: #a78bfa;
      --text: #e5eefb;
      --muted: #94a3b8;
      --success: #34d399;
      --warning: #fbbf24;
      --danger: #f87171;
      --border: rgba(148, 163, 184, 0.2);
      --shadow: 0 10px 30px rgba(2, 6, 23, 0.35);
    }}
    * {{ box-sizing: border-box; }}
    html, body {{ margin: 0; padding: 0; font-family: Segoe UI, Arial, sans-serif; background: linear-gradient(135deg, #020817, #0f172a 30%, #111827); color: var(--text); }}
    body {{ min-height: 100vh; }}
    .dashboard {{ max-width: 1440px; margin: 0 auto; padding: 28px; }}
    .topbar {{ display: flex; justify-content: space-between; align-items: center; gap: 20px; margin-bottom: 20px; }}
    .title-block h1 {{ margin: 0; font-size: clamp(1.8rem, 2vw, 2.5rem); }}
    .title-block p {{ margin: 8px 0 0; color: var(--muted); }}
    .workspace-pill {{ background: rgba(56, 189, 248, 0.12); color: var(--accent); border: 1px solid rgba(56, 189, 248, 0.3); border-radius: 999px; padding: 10px 14px; font-weight: 600; }}
    .stats-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 16px; margin-bottom: 24px; }}
    .stat-card, .panel, .project-card, .project-detail {{ background: rgba(15, 23, 42, 0.9); border: 1px solid var(--border); border-radius: 18px; box-shadow: var(--shadow); }}
    .stat-card {{ padding: 18px 20px; }}
    .stat-card .label {{ color: var(--muted); font-size: 0.8rem; text-transform: uppercase; letter-spacing: 0.08em; }}
    .stat-card .value {{ font-size: 2rem; font-weight: 700; margin-top: 10px; }}
    .layout {{ display: grid; grid-template-columns: 1.2fr 2fr; gap: 22px; }}
    .panel {{ padding: 18px; }}
    .panel-header {{ display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 20px; }}
    .graph-shell {{ min-height: 300px; border-radius: 14px; border: 1px solid var(--border); background: rgba(15,23,42,0.5); overflow: hidden; position: relative; }}
    .graph-shell svg {{ width: 100%; height: 300px; display: block; cursor: crosshair; }}
    .graph-tooltip {{ position: absolute; pointer-events: none; background: rgba(15,23,42,0.96); border: 1px solid var(--border); border-radius: 10px; color: var(--text); padding: 8px 10px; font-size: 0.75rem; transform: translate(8px, -8px); box-shadow: var(--shadow); opacity: 0; transition: opacity 0.15s ease; }}
    .graph-tooltip.visible {{ opacity: 1; }}
    .legend {{ display: flex; gap: 10px; flex-wrap: wrap; margin-top: 12px; color: var(--muted); font-size: 0.8rem; }}
    .legend-item {{ display: inline-flex; align-items: center; gap: 8px; }}
    .legend-swatch {{ width: 10px; height: 10px; border-radius: 50%; display: inline-block; }}
    .panel-header h2 {{ margin: 0; font-size: 1.1rem; }}
    .toolbar {{ display: flex; gap: 12px; margin-bottom: 14px; flex-wrap: wrap; }}
    .toolbar input, .toolbar select {{ flex: 1 1 180px; background: rgba(15, 23, 42, 0.7); color: var(--text); border: 1px solid var(--border); border-radius: 10px; padding: 11px 12px; font-size: 1rem; }}
    .project-list {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; }}
    .project-card {{ padding: 16px 16px 14px; cursor: pointer; transition: 0.15s ease; border: 1px solid transparent; }}
    .project-card:hover {{ border-color: rgba(56, 189, 248, 0.45); transform: translateY(-1px); }}
    .project-card.active {{ border-color: rgba(167, 139, 250, 0.8); box-shadow: 0 0 0 1px rgba(167, 139, 250, 0.3); }}
    .project-card-header {{ display: flex; justify-content: space-between; gap: 10px; align-items: center; }}
    .project-card h3 {{ margin: 0; font-size: 1.1rem; }}
    .pill {{ background: rgba(52, 211, 153, 0.14); color: var(--success); border: 1px solid rgba(52, 211, 153, 0.2); border-radius: 999px; font-size: 0.72rem; padding: 4px 8px; }}
    .project-card p {{ color: var(--muted); margin: 12px 0 8px; font-size: 0.9rem; }}
    .tag-row {{ display: flex; flex-wrap: wrap; gap: 6px; }}
    .tag {{ display: inline-flex; align-items: center; background: rgba(167, 139, 250, 0.1); color: #ddd6fe; border: 1px solid rgba(167, 139, 250, 0.2); padding: 4px 8px; border-radius: 999px; font-size: 0.72rem; }}
    .detail-grid {{ display: grid; grid-template-columns: 1.2fr 0.8fr; gap: 22px; }}
    .project-detail {{ padding: 18px; display: none; }}
    .project-detail.active {{ display: block; }}
    .project-detail h3 {{ margin: 0 0 16px; }}
    .meta-grid {{ display: grid; grid-template-columns: repeat(3, minmax(120px, 1fr)); gap: 12px; margin-bottom: 18px; }}
    .meta-grid div {{ background: rgba(15,23,42,0.6); border: 1px solid var(--border); border-radius: 12px; padding: 10px 12px; }}
    .meta-grid label {{ display: block; color: var(--muted); font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.06em; margin-bottom: 6px; }}
    .meta-grid strong {{ word-break: break-word; }}
    .module-list {{ list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; }}
    .module-list li {{ display: flex; flex-direction: column; gap: 3px; padding: 10px 12px; background: rgba(15, 23, 42, 0.65); border-radius: 10px; border: 1px solid var(--border); }}
    .module-list strong {{ font-size: 0.95rem; }}
    .module-list span {{ color: var(--muted); font-size: 0.8rem; }}
    .bar-group {{ display: grid; grid-template-columns: 150px 1fr 40px; gap: 10px; align-items: center; margin-bottom: 10px; }}
    .heatmap {{ display: grid; gap: 8px; overflow-x: auto; }}
    .heat-header, .heat-row {{ display: grid; grid-template-columns: 180px repeat(8, minmax(52px, 1fr)); gap: 6px; align-items: center; }}
    .heat-head, .heat-row-label {{ color: var(--muted); font-size: 0.75rem; }}
    .heat-row-label {{ font-weight: 600; color: var(--text); }}
    .heat-cell {{ border: 1px solid var(--border); border-radius: 8px; color: #e0f2fe; min-height: 34px; font-size: 0.82rem; font-weight: 700; cursor: pointer; }}
    .heat-cell:hover {{ outline: 2px solid rgba(56, 189, 248, 0.5); }}
    .scenario-grid {{ display: grid; gap: 14px; }}
    .scenario-control label {{ display: block; font-size: 0.8rem; color: var(--muted); margin-bottom: 6px; }}
    .scenario-control input[type=range] {{ width: 100%; }}
    .scenario-stats {{ display: grid; grid-template-columns: repeat(2, minmax(120px, 1fr)); gap: 12px; }}
    .scenario-stats div {{ background: rgba(15,23,42,0.6); border: 1px solid var(--border); border-radius: 10px; padding: 10px 12px; }}
    .scenario-stats strong {{ display: block; font-size: 1.2rem; margin-top: 4px; }}
    .sankey-shell {{ border: 1px solid var(--border); border-radius: 14px; background: rgba(15,23,42,0.55); padding: 10px; }}
    .sankey-shell svg {{ width: 100%; height: 360px; display: block; }}
    .sankey-controls {{ display: grid; grid-template-columns: 1fr; gap: 8px; margin-bottom: 10px; }}
    .sankey-controls label {{ color: var(--muted); font-size: 0.8rem; }}
    .evidence-list {{ list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; max-height: 360px; overflow: auto; }}
    .evidence-list li {{ background: rgba(15,23,42,0.55); border: 1px solid var(--border); border-radius: 10px; padding: 10px 12px; }}
    .evidence-list strong {{ font-size: 0.9rem; }}
    .evidence-list span {{ display: block; margin-top: 3px; color: var(--muted); font-size: 0.78rem; }}
    .bar {{ background: rgba(148, 163, 184, 0.12); height: 10px; border-radius: 999px; overflow: hidden; }}
    .bar-fill {{ display: block; height: 100%; background: linear-gradient(90deg, var(--accent), var(--accent-2)); border-radius: inherit; }}
    table {{ width: 100%; border-collapse: collapse; margin-top: 10px; }}
    th, td {{ padding: 12px 10px; border-bottom: 1px solid var(--border); text-align: left; vertical-align: top; }}
    th {{ color: var(--muted); font-size: 0.72rem; letter-spacing: 0.08em; text-transform: uppercase; }}
    .empty-state {{ color: var(--muted); padding: 12px 0; }}
    @media (max-width: 1100px) {{
      .detail-grid {{ grid-template-columns: 1fr; }}
      .layout {{ grid-template-columns: 1fr; }}
    }}
  </style>
</head>
<body>
  <div class=\"dashboard\">
    <div class=\"topbar\">
      <div class=\"title-block\">
        <h1>Project Relationship Dashboard</h1>
        <p>Workspace-wide overview of projects, modules, tags, and pattern structure</p>
      </div>
      <div class=\"workspace-pill\">{escape(data.get('workspace_root', 'workspace'))}</div>
    </div>

    <div class=\"stats-grid\">
      <div class=\"stat-card\">
        <div class=\"label\">Projects</div>
        <div class=\"value\">{total_projects}</div>
      </div>
      <div class=\"stat-card\">
        <div class=\"label\">Modules</div>
        <div class=\"value\">{total_modules}</div>
      </div>
      <div class=\"stat-card\">
        <div class=\"label\">Pattern tags</div>
        <div class=\"value\">{len(unique_tags)}</div>
      </div>
      <div class=\"stat-card\">
        <div class=\"label\">Unique traits</div>
        <div class=\"value\">{len(pattern_counts)}</div>
      </div>
    </div>

    <div class=\"layout\">
      <section class=\"panel\">
        <div class=\"panel-header\">
          <h2>Projects</h2>
          <span class=\"pill\">{total_projects} selected</span>
        </div>
        <div class=\"toolbar\">
          <input id=\"projectSearch\" type=\"search\" placeholder=\"Search projects/modules\" />
          <select id=\"tagFilter\">
            <option value=\"all\">All tags</option>
            {''.join(f'<option value=\"{escape(tag)}\">{escape(tag)}</option>' for tag in unique_tags)}
          </select>
        </div>
        <div class=\"project-list\" id=\"projectList\">{''.join(project_cards)}</div>
      </section>

      <section class=\"panel\">
        <div class=\"panel-header\">
          <h2>Pattern Distribution</h2>
        </div>
        <div id=\"patternBars\">{pattern_html}</div>
      </section>
    </div>

    <div class=\"layout\" style=\"margin-top: 24px;\">
      <section class=\"panel\">
        <div class=\"panel-header\">
          <h2>Relationship Graph</h2>
        </div>
        <div class=\"graph-shell\">
          <svg id=\"relationshipGraph\" viewBox=\"0 0 640 300\" preserveAspectRatio=\"xMidYMid meet\"></svg>
          <div id=\"graphTooltip\" class=\"graph-tooltip\"></div>
        </div>
        <div class=\"legend\">
          <span class=\"legend-item\"><span class=\"legend-swatch\" style=\"background:#38bdf8\"></span>project</span>
          <span class=\"legend-item\"><span class=\"legend-swatch\" style=\"background:#a78bfa\"></span>module</span>
        </div>
      </section>

      <section class=\"panel\">
        <div class=\"panel-header\">
          <h2>Tag Heatmap</h2>
        </div>
        <div id=\"tagHeatmap\" class=\"tag-row\">{''.join(f'<span class=\"tag\" style=\"background:rgba(56,189,248,{0.18 + (index % 6) * 0.08}); border-color: rgba(56,189,248,0.45);\">{escape(tag)}</span>' for index, tag in enumerate(unique_tags[:24]))}</div>
      </section>
    </div>

    <div class=\"layout\" style=\"margin-top: 24px;\">
      <section class=\"panel\">
        <div class=\"panel-header\">
          <h2>Project × Tag Heatmap</h2>
        </div>
        <div class=\"heatmap\" id=\"projectTagHeatmap\">
          <div class=\"heat-header\">
            <div class=\"heat-head\">project</div>
            {''.join(f'<div class="heat-head">{escape(tag)}</div>' for tag in top_tags)}
          </div>
          {''.join(heatmap_rows)}
        </div>
      </section>

      <section class=\"panel\">
        <div class=\"panel-header\">
          <h2>Future Scenario Explorer</h2>
        </div>
        <div class=\"scenario-grid\">
          <div class=\"scenario-control\">
            <label for=\"growthRange\">Projected module growth (%)</label>
            <input id=\"growthRange\" type=\"range\" min=\"0\" max=\"200\" value=\"25\" />
          </div>
          <div class=\"scenario-control\">
            <label for=\"adoptionRange\">Shared-framework adoption factor (%)</label>
            <input id=\"adoptionRange\" type=\"range\" min=\"0\" max=\"100\" value=\"30\" />
          </div>
          <div class=\"scenario-stats\">
            <div><label>Projected modules</label><strong id=\"projModules\">0</strong></div>
            <div><label>Projected links</label><strong id=\"projLinks\">0</strong></div>
          </div>
          <p class=\"empty-state\">Use this to visualize plausible future relationship density before implementing structural changes.</p>
        </div>
      </section>
    </div>

    <div class=\"layout\" style=\"margin-top: 24px;\">
      <section class=\"panel\">
        <div class=\"panel-header\">
          <h2>Relationship Flow (Sankey-style)</h2>
        </div>
        <div class=\"sankey-controls\">
          <label for=\"sankeyThreshold\">Minimum flow count: <strong id=\"sankeyThresholdValue\">1</strong></label>
          <input id=\"sankeyThreshold\" type=\"range\" min=\"1\" max=\"20\" value=\"1\" />
        </div>
        <div class=\"sankey-shell\">
          <svg id=\"sankeyGraph\" viewBox=\"0 0 760 360\" preserveAspectRatio=\"xMidYMid meet\"></svg>
        </div>
      </section>

      <section class=\"panel\">
        <div class=\"panel-header\">
          <h2>Flow Evidence Panel</h2>
        </div>
        <p id=\"sankeySelectionHint\" class=\"empty-state\">Select a flow to inspect contributing modules.</p>
        <ul id=\"sankeyEvidence\" class=\"evidence-list\"></ul>
      </section>
    </div>

    <div class=\"detail-grid\" style=\"margin-top: 24px;\">
      <section class=\"panel\" style=\"padding: 18px;\">
        <div class=\"panel-header\">
          <h2>Project Detail</h2>
        </div>
        <div id=\"projectDetailContainer\">{''.join(project_details)}</div>
      </section>

      <section class=\"panel\" style=\"padding: 18px;\">
        <div class=\"panel-header\">
          <h2>Module Index</h2>
        </div>
        <table>
          <thead>
            <tr>
              <th>Project</th>
              <th>Module</th>
              <th>Relative path</th>
              <th>Tags</th>
            </tr>
          </thead>
          <tbody id=\"moduleTableBody\">{''.join(module_rows)}</tbody>
        </table>
      </section>
    </div>
  </div>

  <script>
    const projectData = {json.dumps(projects)};
  const graphData = {graph_json};
  const sankeyData = {sankey_json};
  const projectCards = Array.from(document.querySelectorAll('.project-card'));
  const detailSections = Array.from(document.querySelectorAll('.project-detail'));
  const searchInput = document.getElementById('projectSearch');
  const tagFilter = document.getElementById('tagFilter');
  const moduleTableBody = document.getElementById('moduleTableBody');
  const svg = document.getElementById('relationshipGraph');
  const tooltip = document.getElementById('graphTooltip');
  const heatmapCells = Array.from(document.querySelectorAll('.heat-cell'));
  const growthRange = document.getElementById('growthRange');
  const adoptionRange = document.getElementById('adoptionRange');
  const projModules = document.getElementById('projModules');
  const projLinks = document.getElementById('projLinks');
  const sankeySvg = document.getElementById('sankeyGraph');
  const sankeyThreshold = document.getElementById('sankeyThreshold');
  const sankeyThresholdValue = document.getElementById('sankeyThresholdValue');
  const sankeyEvidence = document.getElementById('sankeyEvidence');
  const sankeySelectionHint = document.getElementById('sankeySelectionHint');
  const graphState = {{
    positions: new Map(),
    selectedId: null,
    hoveredId: null,
    draggingId: null,
    offsetX: 0,
    offsetY: 0,
    neighbors: new Set(),
  }};
  const sankeyState = {{
    selectedProject: null,
    selectedTag: null,
  }};

  function projectColor(node) {{
    return node.group === 'project' ? '#38bdf8' : '#a78bfa';
  }}

  function buildInitialPositions() {{
    const width = 640;
    const height = 300;
    const nodes = graphData.nodes || [];
    const projectNodes = nodes.filter((node) => node.group === 'project');
    const moduleNodes = nodes.filter((node) => node.group === 'module');
    const xStep = width / Math.max(1, projectNodes.length + 1);
    const positions = new Map();

    projectNodes.forEach((node, index) => {{
      positions.set(node.id, {{ x: xStep * (index + 1), y: height / 2 }});
    }});

    moduleNodes.forEach((node, index) => {{
      const projectIndex = index % Math.max(1, projectNodes.length);
      const projectNode = projectNodes[projectIndex];
      const base = positions.get(projectNode.id) || {{ x: width / 2, y: height / 2 }};
      const angle = (index / Math.max(1, moduleNodes.length)) * Math.PI * 2;
      positions.set(node.id, {{
        x: Math.min(width - 24, Math.max(18, base.x + Math.cos(angle) * 120)),
        y: Math.min(height - 24, Math.max(18, base.y + Math.sin(angle) * 80)),
      }});
    }});

    graphState.positions = positions;
  }}

  function renderRelationshipGraph() {{
    const width = 640;
    const height = 300;
    const nodes = graphData.nodes || [];
    const links = graphData.links || [];
    const positions = graphState.positions;
    const selectedId = graphState.selectedId;
    const hoveredId = graphState.hoveredId;
    const neighborSet = graphState.neighbors;

    const lineMarkup = links.map((link) => {{
      const source = positions.get(link.source) || {{ x: width / 2, y: height / 2 }};
      const target = positions.get(link.target) || {{ x: width / 2, y: height / 2 }};
      const isConnected = selectedId && (link.source === selectedId || link.target === selectedId || neighborSet.has(link.source) || neighborSet.has(link.target));
      const opacity = selectedId ? (isConnected ? 0.9 : 0.18) : 0.68;
      return `<line x1="${{source.x}}" y1="${{source.y}}" x2="${{target.x}}" y2="${{target.y}}" stroke="rgba(148,163,184,${{opacity}})" stroke-width="1.5" />`;
    }}).join('');

    const nodeMarkup = nodes.map((node) => {{
      const pos = positions.get(node.id) || {{ x: width / 2, y: height / 2 }};
      const isSelected = selectedId === node.id;
      const isHovered = hoveredId === node.id;
      const isRelated = selectedId && (node.id === selectedId || neighborSet.has(node.id));
      const opacity = selectedId ? (isRelated ? 1 : 0.35) : 1;
      const radius = Number(node.size) || 12;
      const strokeWidth = isSelected ? 3 : isHovered ? 2 : 1;
      const stroke = isSelected ? '#f8fafc' : 'rgba(255,255,255,0.45)';
      const fill = projectColor(node);
      const label = node.label.length > 12 ? node.label.slice(0, 12) : node.label;
      return `
        <g class="graph-node" data-node-id="${{node.id}}" style="cursor:pointer;">
          <circle cx="${{pos.x}}" cy="${{pos.y}}" r="${{radius + (isHovered ? 3 : 0)}}" fill="${{fill}}" fill-opacity="${{opacity}}" stroke="${{stroke}}" stroke-width="${{strokeWidth}}" />
          <text x="${{pos.x}}" y="${{pos.y + radius + 12}}" text-anchor="middle" font-size="10" fill="#e5eefb">${{label}}</text>
        </g>
      `;
    }}).join('');

    svg.innerHTML = `<defs><filter id="glow"><feGaussianBlur stdDeviation="2.5" result="blur"/><feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>${{lineMarkup}}${{nodeMarkup}}`;

    svg.querySelectorAll('.graph-node').forEach((nodeEl) => {{
      const id = nodeEl.getAttribute('data-node-id');
      const nodeMeta = (graphData.nodes || []).find((node) => node.id === id);
      nodeEl.addEventListener('pointerenter', (event) => {{
        graphState.hoveredId = id;
        renderRelationshipGraph();
        tooltip.innerHTML = `<strong>${{nodeMeta?.label || id}}</strong><br>${{nodeMeta?.group || 'node'}}`;
        tooltip.classList.add('visible');
        const rect = svg.getBoundingClientRect();
        tooltip.style.left = `${{event.clientX - rect.left + 10}}px`;
        tooltip.style.top = `${{event.clientY - rect.top + 10}}px`;
      }});
      nodeEl.addEventListener('pointerleave', () => {{
        graphState.hoveredId = null;
        tooltip.classList.remove('visible');
        renderRelationshipGraph();
      }});
      nodeEl.addEventListener('click', () => {{
        const nodeId = id;
        graphState.selectedId = nodeId;
        const selectedNode = (graphData.nodes || []).find((node) => node.id === nodeId);
        const neighbors = new Set();
        (graphData.links || []).forEach((link) => {{
          if (link.source === nodeId) neighbors.add(link.target);
          if (link.target === nodeId) neighbors.add(link.source);
        }});
        graphState.neighbors = neighbors;
        renderRelationshipGraph();
        if (selectedNode) {{
          const projectName = selectedNode.group === 'project' ? selectedNode.label : nodeId.split(':')[0];
          document.querySelectorAll('.project-card').forEach((card) => {{
            const cardName = card.getAttribute('data-project');
            card.classList.toggle('active', cardName === projectName);
          }});
          document.querySelectorAll('.project-detail').forEach((detail) => {{
            const detailName = detail.getAttribute('data-project');
            detail.classList.toggle('active', detailName === projectName);
          }});
        }}
      }});
      nodeEl.addEventListener('pointerdown', (event) => {{
        const idToDrag = id;
        const pos = graphState.positions.get(idToDrag) || {{ x: 320, y: 150 }};
        const point = svg.createSVGPoint();
        point.x = event.clientX;
        point.y = event.clientY;
        const svgPoint = point.matrixTransform(svg.getScreenCTM().inverse());
        graphState.draggingId = idToDrag;
        graphState.offsetX = pos.x - svgPoint.x;
        graphState.offsetY = pos.y - svgPoint.y;
        graphState.selectedId = idToDrag;
        renderRelationshipGraph();
        event.preventDefault();
      }});
    }});
  }}

  svg.addEventListener('pointermove', (event) => {{
    if (!graphState.draggingId) return;
    const point = svg.createSVGPoint();
    point.x = event.clientX;
    point.y = event.clientY;
    const svgPoint = point.matrixTransform(svg.getScreenCTM().inverse());
    const pos = graphState.positions.get(graphState.draggingId) || {{ x: 320, y: 150 }};
    pos.x = Math.min(620, Math.max(20, svgPoint.x + graphState.offsetX));
    pos.y = Math.min(280, Math.max(20, svgPoint.y + graphState.offsetY));
    renderRelationshipGraph();
  }});
  svg.addEventListener('pointerup', () => {{
    graphState.draggingId = null;
  }});
  svg.addEventListener('pointerleave', () => {{
    graphState.draggingId = null;
    tooltip.classList.remove('visible');
  }});

  function getTagFilterValue() {{
    return tagFilter.value || 'all';
  }}

  function applyHeatmapSelection(projectName, tag) {{
    searchInput.value = projectName;
    if (Array.from(tagFilter.options).some((opt) => opt.value === tag)) {{
      tagFilter.value = tag;
    }}
    applyFilters();
  }}

  function updateScenarioProjection() {{
    const growth = Number(growthRange.value) / 100;
    const adoption = Number(adoptionRange.value) / 100;
    const projectedModules = Math.round({base_modules} * (1 + growth));
    const projectedLinks = Math.round({base_links} * (1 + growth * 0.6 + adoption * 1.2));
    projModules.textContent = String(projectedModules);
    projLinks.textContent = String(projectedLinks);
  }}

  function renderSankey() {{
    const threshold = Number(sankeyThreshold.value || 1);
    sankeyThresholdValue.textContent = String(threshold);
    const width = 760;
    const height = 360;
    const leftX = 120;
    const rightX = 620;
    const links = (sankeyData.links || []).filter((link) => Number(link.value) >= threshold);
    const projects = sankeyData.projects || [];
    const tags = sankeyData.tags || [];
    const projectYStep = height / Math.max(1, projects.length + 1);
    const tagYStep = height / Math.max(1, tags.length + 1);
    const projectPos = new Map(projects.map((name, index) => [name, 40 + projectYStep * (index + 0.5)]));
    const tagPos = new Map(tags.map((name, index) => [name, 40 + tagYStep * (index + 0.5)]));
    const maxValue = Math.max(1, ...links.map((link) => Number(link.value)));

    const pathMarkup = links.map((link) => {{
      const y1 = projectPos.get(link.source) || 20;
      const y2 = tagPos.get(link.target) || 20;
      const widthScale = 2 + (Number(link.value) / maxValue) * 14;
      const isSelected = sankeyState.selectedProject === link.source && sankeyState.selectedTag === link.target;
      const opacity = sankeyState.selectedProject ? (isSelected ? 0.95 : 0.22) : 0.7;
      const stroke = isSelected ? 'rgba(251,191,36,0.96)' : 'rgba(56,189,248,0.72)';
      return `<path class="sankey-link" data-project="${{link.source}}" data-tag="${{link.target}}" data-value="${{link.value}}" title="${{link.source}} → ${{link.target}} (${{link.value}})" d="M ${{leftX}} ${{y1}} C 330 ${{y1}}, 420 ${{y2}}, ${{rightX}} ${{y2}}" fill="none" stroke="${{stroke}}" stroke-opacity="${{opacity}}" stroke-width="${{widthScale}}" stroke-linecap="round" />`;
    }}).join('');

    const leftLabels = projects.map((name) => {{
      const y = projectPos.get(name) || 20;
      return `<g><rect x="10" y="${{y - 12}}" width="96" height="24" rx="8" fill="rgba(167,139,250,0.16)" stroke="rgba(167,139,250,0.4)"/><text x="58" y="${{y + 4}}" text-anchor="middle" font-size="11" fill="#ddd6fe">${{name.slice(0, 16)}}</text></g>`;
    }}).join('');
    const rightLabels = tags.map((name) => {{
      const y = tagPos.get(name) || 20;
      return `<g><rect x="628" y="${{y - 12}}" width="120" height="24" rx="8" fill="rgba(56,189,248,0.14)" stroke="rgba(56,189,248,0.35)"/><text x="688" y="${{y + 4}}" text-anchor="middle" font-size="11" fill="#bae6fd">${{name.slice(0, 18)}}</text></g>`;
    }}).join('');

    sankeySvg.innerHTML = `${{pathMarkup}}${{leftLabels}}${{rightLabels}}`;

    sankeySvg.querySelectorAll('.sankey-link').forEach((pathEl) => {{
      pathEl.addEventListener('click', () => {{
        const project = pathEl.getAttribute('data-project') || '';
        const tag = pathEl.getAttribute('data-tag') || '';
        sankeyState.selectedProject = project;
        sankeyState.selectedTag = tag;
        applyHeatmapSelection(project, tag);
        renderSankeyEvidence(project, tag);
        renderSankey();
      }});
    }});
  }}

  function renderSankeyEvidence(project, tag) {{
    const key = `${{project}}|${{tag}}`;
    const items = (sankeyData.evidence && sankeyData.evidence[key]) || [];
    sankeySelectionHint.textContent = items.length
      ? `Showing module evidence for ${{project}} → ${{tag}}`
      : 'Select a flow to inspect contributing modules.';
    sankeyEvidence.innerHTML = items.slice(0, 40).map((item) => {{
      return `<li><strong>${{item.module_name}}</strong><span>${{item.relative_path}}</span></li>`;
    }}).join('');
  }}

  function applyFilters() {{
    const term = searchInput.value.trim().toLowerCase();
    const selectedTag = getTagFilterValue();
    const visibleProjects = new Set();

    projectCards.forEach((card) => {{
      const projectName = card.getAttribute('data-project').toLowerCase();
      const rawTags = card.getAttribute('data-tags');
      const tags = rawTags ? JSON.parse(rawTags) : [];
      const nameMatch = !term || projectName.includes(term) || tags.some((tag) => tag.toLowerCase().includes(term));
      const tagMatch = selectedTag === 'all' || tags.includes(selectedTag);
      const visible = nameMatch && tagMatch;
      card.style.display = visible ? 'block' : 'none';
      if (visible) visibleProjects.add(card.getAttribute('data-project'));
    }});

    detailSections.forEach((section) => {{
      const projectName = section.getAttribute('data-project');
      const visible = visibleProjects.has(projectName);
      section.style.display = visible ? 'block' : 'none';
    }});

    Array.from(moduleTableBody.querySelectorAll('tr')).forEach((row) => {{
      const projectName = row.getAttribute('data-project');
      const rowName = row.getAttribute('data-name').toLowerCase();
      const rawTags = row.getAttribute('data-tags');
      const tags = rawTags ? JSON.parse(rawTags) : [];
      const searchText = (rowName + ' ' + projectName + ' ' + tags.join(' ')).toLowerCase();
      const nameMatch = !term || searchText.includes(term);
      const tagMatch = selectedTag === 'all' || tags.includes(selectedTag);
      row.style.display = nameMatch && tagMatch ? '' : 'none';
    }});

    const activeProject = Array.from(projectCards).find((card) => card.style.display !== 'none')?.getAttribute('data-project') || projectData[0]?.project_name;
    projectCards.forEach((card) => {{
      card.classList.toggle('active', card.getAttribute('data-project') === activeProject);
    }});
    detailSections.forEach((section) => {{
      section.classList.toggle('active', section.getAttribute('data-project') === activeProject);
    }});
  }}

  searchInput.addEventListener('input', applyFilters);
  tagFilter.addEventListener('change', applyFilters);
  growthRange.addEventListener('input', updateScenarioProjection);
  adoptionRange.addEventListener('input', updateScenarioProjection);
  sankeyThreshold.addEventListener('input', renderSankey);

  heatmapCells.forEach((cell) => {{
    cell.addEventListener('click', () => {{
      const project = cell.getAttribute('data-project') || '';
      const tag = cell.getAttribute('data-tag') || 'all';
      applyHeatmapSelection(project, tag);
    }});
  }});

  projectCards.forEach((card) => {{
    card.addEventListener('click', () => {{
      const projectName = card.getAttribute('data-project');
      projectCards.forEach((item) => item.classList.toggle('active', item.getAttribute('data-project') === projectName));
      detailSections.forEach((section) => section.classList.toggle('active', section.getAttribute('data-project') === projectName));
    }});
  }});

  buildInitialPositions();
  renderRelationshipGraph();
  renderSankey();
  updateScenarioProjection();
  applyFilters();
  </script>
</body>
</html>
"""


def generate_project_dashboard(
    workspace_root: str | Path = r"C:\development",
    output_dir: Optional[str | Path] = None,
    project_names: Optional[Sequence[str]] = None,
    max_projects: int = 8,
    max_modules_per_project: int = 40,
    filename: str = "project_dashboard.html",
) -> Path:
    generator = ProjectDashboardGenerator(workspace_root=workspace_root, output_dir=output_dir)
    return generator.generate(
        project_names=project_names,
        max_projects=max_projects,
        max_modules_per_project=max_modules_per_project,
        filename=filename,
    )


if __name__ == "__main__":
    output_path = generate_project_dashboard()
    print(output_path)
