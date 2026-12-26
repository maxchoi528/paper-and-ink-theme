#!/usr/bin/env python3
"""Static structural audit, WCAG contrast check, and Playwright showcase renderer
for the Paper & Ink Obsidian theme."""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
CSS_PATH = ROOT / "theme.css"
DOCS_DIR = ROOT / "docs"
TOP50_REPORT = Path(
    "/home/max/.gemini/antigravity/brain/7340cc78-49ef-4353-bb79-f383e2180055/scratch/top50_report.json"
)


def strip_comments(css: str) -> str:
    return re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)


def hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def rel_luminance(hex_color: str) -> float:
    r, g, b = hex_to_rgb(hex_color)
    def ch(c: int) -> float:
        x = c / 255.0
        return x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast_ratio(fg: str, bg: str) -> float:
    l1, l2 = rel_luminance(fg), rel_luminance(bg)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def extract_block_vars(css: str, selector_pattern: str) -> dict[str, str]:
    pattern = re.compile(selector_pattern + r"\s*\{([^}]*)\}", re.DOTALL)
    m = pattern.search(css)
    if not m:
        raise ValueError(f"Block not found for selector pattern: {selector_pattern}")
    out: dict[str, str] = {}
    for line in m.group(1).splitlines():
        vm = re.search(r"(--[a-zA-Z0-9-]+)\s*:\s*([^;]+);", line)
        if vm:
            out[vm.group(1)] = vm.group(2).strip()
    return out


def resolve_var(val: str, merged: dict[str, str], depth: int = 0) -> str:
    if depth > 6:
        return val
    m = re.fullmatch(r"var\((--[a-zA-Z0-9-]+)(?:,\s*([^)]+))?\)", val.strip())
    if m:
        key, fallback = m.group(1), m.group(2)
        if key in merged:
            return resolve_var(merged[key], merged, depth + 1)
        if fallback:
            return fallback.strip()
    return val.strip()


def run_audit() -> tuple[int, dict]:
    stats: dict = {"contrasts": {}, "kb": 0.0, "important": 0, "ext_urls": 0}
    raw = CSS_PATH.read_text(encoding="utf-8")
    code = strip_comments(raw)

    # Syntax & hygiene assertions
    braces_open = code.count("{")
    braces_close = code.count("}")
    important_count = len(re.findall(r"!important\b", code, flags=re.IGNORECASE))
    imports = re.findall(r"@import\b", code, flags=re.IGNORECASE)
    # Ignore SVG XML namespace inside data URIs
    ext_urls = [
        u for u in re.findall(r"https?://[^\s'\"<>)]+", code)
        if "www.w3.org/2000/svg" not in u
    ]
    bad_accent_rgba = re.findall(r"rgba\(\s*var\(--accent-h", code)
    bad_format_x = re.findall(r"^\s*format:\s*x\s*$", raw, flags=re.MULTILINE)

    svg_uris = re.findall(r"data:image/svg\+xml", code)
    all_vars = sorted(set(re.findall(r"--[a-zA-Z0-9-]+(?=\s*:)", code)))
    kb = len(raw.encode("utf-8")) / 1024.0
    lines = len(raw.splitlines())
    stats.update({"kb": kb, "lines": lines, "important": important_count, "ext_urls": len(ext_urls)})

    # Style Settings controls (excluding heading dividers)
    ss_match = re.search(r"/\*\s*@settings(.*?)\*/", raw, flags=re.DOTALL)
    ss_controls = 0
    ss_headings = 0
    if ss_match:
        ss_text = ss_match.group(1)
        types = re.findall(r"^\s*type:\s*([a-z-]+)\s*$", ss_text, flags=re.MULTILINE)
        ss_headings = sum(1 for t in types if t == "heading")
        ss_controls = sum(1 for t in types if t != "heading")

    # Feature coverage checks
    checkbox_glyphs = sorted(set(re.findall(r'data-task="([^"]+)"', code)))
    h_levels = sum(1 for i in range(1, 7) if re.search(rf"\bh{i}\b", code))

    print("=== PAPER & INK STATIC AUDIT ===")
    print(f"Size: {kb:.1f} KB | Lines: {lines} | Unique CSS vars: {len(all_vars)}")
    print(f"Style Settings controls: {ss_controls} (headings: {ss_headings})")
    print(f"Inline SVG data URIs: {len(svg_uris)} | Extended data-task glyphs ({len(checkbox_glyphs)}): {''.join(checkbox_glyphs)}")
    print(f"Braces: {{={braces_open} }}={braces_close} | !important: {important_count} | @import: {len(imports)} | ext URLs: {len(ext_urls)}")
    print(f"H-levels styled: {h_levels}/6 | focus-visible: {'focus-visible' in code} | reduced-motion: {'prefers-reduced-motion' in code} | tabular-nums: {'tabular-nums' in code} | is-mobile: {'.is-mobile' in code}")

    failures: list[str] = []
    if braces_open != braces_close:
        failures.append(f"Brace mismatch: {{={braces_open}, }}={braces_close}")
    if important_count != 0:
        failures.append(f"Found {important_count} !important occurrences")
    if imports:
        failures.append(f"Found @import: {imports}")
    if ext_urls:
        failures.append(f"Found external URLs: {ext_urls}")
    if bad_accent_rgba:
        failures.append("Invalid rgba(var(--accent-h...)) found")
    if bad_format_x:
        failures.append("Invalid Style Settings `format: x` found")

    # Compare vs Top 50 report
    if TOP50_REPORT.exists():
        rep = json.loads(TOP50_REPORT.read_text(encoding="utf-8"))
        vv = rep["vaultvale_ours"]
        print("\n=== BENCHMARK vs TOP 50 & VAULTVALE HEARTHWOOD ===")
        print(f"{'Metric':<26} {'Paper & Ink':>12} {'Top 50 Med':>12} {'VaultVale':>12}")
        print("-" * 66)
        print(f"{'Size (KB)':<26} {kb:>11.1f} {rep['kb']['median']:>11.1f} {vv['kb']:>11.1f}")
        print(f"{'!important count':<26} {important_count:>12} {rep['important']['median']:>12} {vv['important']:>12}")
        print(f"{'Unique CSS vars':<26} {len(all_vars):>12} {rep['css_vars']['median']:>12} {vv['css_vars']:>12}")
        print(f"{'Style Settings controls':<26} {ss_controls:>12} {rep['ss_controls_when_enabled']['median']:>12} {vv['ss_controls']:>12}")
        print(f"{'External URLs':<26} {len(ext_urls):>12} {'6% have':>12} {vv['ext_urls']:>12}")
        print(f"{'SVG data URIs':<26} {len(svg_uris):>12} {'62% have':>12} {vv['svg_data_uris']:>12}")

    # WCAG 2.1 contrast audit across all 5 presets x 2 modes
    base_light = extract_block_vars(code, r"\.theme-light,\s*\.theme-light\.pi-scheme-paper")
    base_dark = extract_block_vars(code, r"\.theme-dark,\s*\.theme-dark\.pi-scheme-paper")
    presets = ["paper", "vellum", "sage", "slate", "ink"]

    print("\n=== WCAG 2.1 CONTRAST MATRIX (5 PRESETS x 2 MODES) ===")
    print(f"{'Preset':<14} {'bg':<9} {'normal':>7} {'muted':>7} {'faint':>7} {'accent':>7} {'onAcc':>7}")
    print("-" * 64)
    for mode, base in (("light", base_light), ("dark", base_dark)):
        for p in presets:
            merged = dict(base)
            if p != "paper":
                merged.update(extract_block_vars(code, rf"\.theme-{mode}\.pi-scheme-{p}"))
            bg = resolve_var(merged["--background-primary"], merged)
            fg = resolve_var(merged["--text-normal"], merged)
            mu = resolve_var(merged["--text-muted"], merged)
            fa = resolve_var(merged["--text-faint"], merged)
            ac = resolve_var(merged["--pi-accent-color"], merged)
            oa = resolve_var(merged["--text-on-accent"], merged)

            c_norm = contrast_ratio(fg, bg)
            c_mut = contrast_ratio(mu, bg)
            c_fai = contrast_ratio(fa, bg)
            c_acc = contrast_ratio(ac, bg)
            c_ona = contrast_ratio(oa, ac)
            stats["contrasts"][f"{p}-{mode}"] = {
                "normal": c_norm, "muted": c_mut, "faint": c_fai, "accent": c_acc, "on_acc": c_ona,
            }

            print(f"{f'{p}-{mode}':<14} {bg:<9} {c_norm:>6.2f}x {c_mut:>6.2f}x {c_fai:>6.2f}x {c_acc:>6.2f}x {c_ona:>6.2f}x")
            if c_norm < 7.0:
                failures.append(f"{p}-{mode}: text-normal contrast {c_norm:.2f} < 7.0 (AAA)")
            if c_mut < 4.5:
                failures.append(f"{p}-{mode}: text-muted contrast {c_mut:.2f} < 4.5 (AA)")
            if c_acc < 4.5:
                failures.append(f"{p}-{mode}: accent-on-bg contrast {c_acc:.2f} < 4.5 (AA)")
            if c_ona < 4.5:
                failures.append(f"{p}-{mode}: text-on-accent contrast {c_ona:.2f} < 4.5 (AA)")

    # Semantic badge contrast (white glyph in light, #1c1b18 glyph in dark)
    print("\n=== CHECKBOX GLYPH CONTRAST ===")
    sem_keys = ["red", "orange", "yellow", "green", "cyan", "blue", "purple", "pink"]
    for mode, base, glyph in (("light", base_light, "#ffffff"), ("dark", base_dark, "#1c1b18")):
        row = []
        for s in sem_keys:
            col = base[f"--color-{s}"]
            cr = contrast_ratio(glyph, col)
            row.append(f"{s}:{cr:.2f}")
            if cr < 3.0:
                failures.append(f"Checkbox {mode} --color-{s} ({col}) vs {glyph} contrast {cr:.2f} < 3.0")
        print(f"  {mode:<5} vs {glyph}: " + "  ".join(row))

    if failures:
        print("\nAUDIT FAILURES:")
        for f in failures:
            print("  -", f)
        return 1, stats
    print("\nALL STATIC & WCAG CHECKS PASSED.")
    return 0, stats


def workspace_pane_html(mode: str, preset: str, label: str, stats: dict) -> str:
    theme_cls = f"theme-{mode} pi-scheme-{preset}"
    paper_c = stats["contrasts"][f"paper-{mode}"]["normal"]
    slate_c = stats["contrasts"][f"slate-{mode}"]["normal"]
    return f"""
<div class="pi-pane {theme_cls}">
  <div class="pi-ribbon workspace-ribbon">
    <div class="rib-dot active"></div>
    <div class="rib-dot"></div>
    <div class="rib-dot"></div>
    <div class="rib-dot"></div>
    <div class="rib-spacer"></div>
    <div class="rib-dot"></div>
  </div>
  <div class="pi-sidebar">
    <div class="pi-vault-title">Archival Vault</div>
    <div class="nav-folder mod-root">
      <div class="nav-folder-children">
        <div class="nav-folder">
          <div class="nav-folder-title">▾ 01 Essays</div>
          <div class="nav-file-title is-active">Design Systems &amp; Paper</div>
          <div class="nav-file-title">Typographic Rhythm</div>
          <div class="nav-file-title">阅读笔记 · 秩序与留白</div>
        </div>
        <div class="nav-folder">
          <div class="nav-folder-title">▾ 02 Atlas</div>
          <div class="nav-file-title">MOC — Architecture</div>
          <div class="nav-file-title">Reading Ledger 2026</div>
        </div>
        <div class="nav-folder">
          <div class="nav-folder-title">▸ 03 Archive</div>
        </div>
      </div>
    </div>
    <div class="pi-mini-cal calendar">
      <div class="cal-head">December 2026</div>
      <div class="cal-grid">
        <span class="day">21</span><span class="day">22</span><span class="day">23</span>
        <span class="day">24</span><span class="day">25</span><span class="day today">26</span><span class="day active">27</span>
      </div>
    </div>
  </div>
  <div class="pi-editor">
    <div class="pi-tabbar">
      <div class="workspace-tab-header is-active">Design Systems &amp; Paper</div>
      <div class="workspace-tab-header">Reading Ledger</div>
      <div class="pi-mode-badge">{label}</div>
    </div>
    <div class="pi-doc markdown-rendered">
      <div class="inline-title">Design Systems &amp; Archival Paper</div>
      <div class="metadata-container">
        <div class="meta-row"><span class="meta-k">updated</span><span class="meta-v">2026-12-26</span></div>
        <div class="meta-row"><span class="meta-k">status</span><span class="meta-v">evergreen</span></div>
        <div class="meta-row"><span class="meta-k">tags</span><span class="meta-v"><a class="tag">#typography</a> <a class="tag">#editorial</a> <a class="tag">#pkm</a></span></div>
      </div>
      <h2>Why Warm Surfaces Reduce Fatigue</h2>
      <p>Long-form thinking deserves calm contrast rather than sterile glare. By balancing serif headings with clean sans body copy and <a class="internal-link">semantic surface layers</a>, bilingual prose — 中文与英文混排同样保持克制而清晰的呼吸感 — stays effortless across extended sessions.</p>
      <div class="callout" style="--callout-color: var(--color-blue-rgb);">
        <div class="callout-title">Note · Reading Craft</div>
        <div class="callout-body">All numeric columns, dates, and vault metrics align vertically with <code>tabular-nums</code>.</div>
      </div>
      <table>
        <thead><tr><th>Preset</th><th>Surface</th><th>Contrast</th><th>Words</th></tr></thead>
        <tbody>
          <tr><td>Paper</td><td>Warm Archival</td><td>{paper_c:.2f} : 1</td><td>12,480</td></tr>
          <tr><td>Slate</td><td>Architectural</td><td>{slate_c:.2f} : 1</td><td>8,910</td></tr>
        </tbody>
      </table>
      <ul class="task-list">
        <li class="task-list-item is-checked" data-task="x"><input type="checkbox" class="task-list-item-checkbox" checked><p>Calibrate 5 dual-mode presets</p></li>
        <li class="task-list-item" data-task="/"><input type="checkbox" class="task-list-item-checkbox"><span>Polish CJK + Latin baseline rhythm</span></li>
        <li class="task-list-item" data-task="!"><input type="checkbox" class="task-list-item-checkbox"><span>Verify AAA body contrast &amp; focus rings</span></li>
      </ul>
      <pre><code>:root {{ --line-height-normal: 1.65; --file-line-width: 46rem; }}</code></pre>
    </div>
    <div class="status-bar">
      <span>248 words · 4 backlinks</span>
      <span>Paper &amp; Ink · v1.0.0</span>
    </div>
  </div>
</div>
"""


def build_screenshot_html(css: str, stats: dict) -> str:
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><style>{css}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; padding: 0; width: 1280px; height: 720px; overflow: hidden; background: #0f0e0c; font-family: var(--pi-font-sans); }}
.split {{ display: grid; grid-template-columns: 1fr 1fr; width: 1280px; height: 720px; gap: 2px; background: #2c2924; }}
.pi-pane {{ display: grid; grid-template-columns: 32px 168px 1fr; height: 720px; background: var(--background-primary); color: var(--text-normal); overflow: hidden; }}
.pi-ribbon {{ display: flex; flex-direction: column; align-items: center; gap: 12px; padding: 14px 0; border-right: 1px solid var(--background-modifier-border); }}
.rib-dot {{ width: 12px; height: 12px; border-radius: 3px; background: var(--text-faint); opacity: 0.45; }}
.rib-dot.active {{ background: var(--interactive-accent); opacity: 1; }}
.rib-spacer {{ flex: 1; }}
.pi-sidebar {{ background: var(--background-secondary); border-right: 1px solid var(--background-modifier-border); padding: 12px 9px; display: flex; flex-direction: column; gap: 10px; }}
.pi-vault-title {{ font-size: 11px; font-weight: 700; letter-spacing: 0.04em; text-transform: uppercase; color: var(--text-muted); padding: 0 4px 6px; border-bottom: 1px solid var(--background-modifier-border); }}
.nav-folder-title {{ font-size: 11.5px; padding: 3px 5px; margin-top: 4px; color: var(--text-normal); }}
.nav-file-title {{ font-size: 11px; padding: 4px 6px 4px 12px; color: var(--text-muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.pi-mini-cal {{ margin-top: auto; padding: 8px 6px; background: var(--background-primary-alt); border: 1px solid var(--background-modifier-border); border-radius: var(--radius-m); }}
.cal-head {{ font-size: 10px; font-weight: 600; color: var(--text-muted); text-align: center; margin-bottom: 5px; }}
.cal-grid {{ display: grid; grid-template-columns: repeat(7, 1fr); gap: 2px; text-align: center; font-size: 9.5px; color: var(--text-muted); }}
.cal-grid .day {{ padding: 2px 0; }}
.pi-editor {{ display: flex; flex-direction: column; height: 720px; background: var(--background-primary); min-width: 0; }}
.pi-tabbar {{ display: flex; align-items: center; gap: 4px; height: 34px; padding: 0 10px; background: var(--background-secondary); border-bottom: 1px solid var(--background-modifier-border); }}
.workspace-tab-header {{ font-size: 11px; padding: 6px 10px; color: var(--text-muted); white-space: nowrap; }}
.pi-mode-badge {{ margin-left: auto; font-size: 9.5px; font-weight: 700; letter-spacing: 0.06em; text-transform: uppercase; color: var(--text-accent); background: var(--background-modifier-active-hover); padding: 2px 7px; border-radius: 999px; }}
.pi-doc {{ flex: 1; padding: 20px 26px 12px; overflow: hidden; font-size: 12.2px; line-height: 1.56; }}
.pi-doc .inline-title {{ font-size: 21px; margin: 0 0 10px; padding-bottom: 6px; }}
.metadata-container {{ padding: 7px 10px !important; margin-bottom: 11px !important; display: flex; flex-direction: column; gap: 3px; font-size: 10.8px; }}
.meta-row {{ display: flex; gap: 10px; align-items: center; }}
.meta-k {{ width: 54px; color: var(--text-muted); font-weight: 500; }}
.meta-v {{ color: var(--text-normal); display: flex; gap: 4px; flex-wrap: wrap; }}
.pi-doc a.tag {{ font-size: 9.8px; padding: 1px 6px; }}
.pi-doc h2 {{ font-size: 15.5px; margin: 10px 0 5px; color: var(--text-normal); }}
.pi-doc p {{ margin: 0 0 8px; color: var(--text-normal); }}
.pi-doc a.internal-link {{ color: var(--text-accent); }}
.callout {{ padding: 8px 11px; margin: 8px 0; font-size: 11px; }}
.callout-title {{ font-size: 11.2px; color: var(--text-normal); margin-bottom: 2px; }}
.callout-body {{ color: var(--text-muted); }}
.pi-doc table {{ margin: 8px 0; font-size: 10.8px; min-width: 100%; width: 100%; }}
.pi-doc thead th {{ padding: 5px 8px; }}
.pi-doc td {{ padding: 5px 8px; }}
.task-list {{ list-style: none; padding: 0; margin: 8px 0; display: flex; flex-direction: column; gap: 4px; font-size: 11.2px; }}
.task-list li {{ display: flex; align-items: center; gap: 7px; }}
.task-list li p {{ margin: 0; }}
.pi-doc pre {{ margin: 8px 0 0; padding: 8px 10px; font-size: 10px; }}
.status-bar {{ display: flex; justify-content: space-between; align-items: center; height: 24px; padding: 0 12px; font-size: 10px; color: var(--text-muted); border-top: 1px solid var(--background-modifier-border); }}
</style></head>
<body><div class="split">
{workspace_pane_html("light", "paper", "Light · Paper", stats)}
{workspace_pane_html("dark", "paper", "Dark · Paper", stats)}
</div></body></html>"""


def build_presets_html(css: str) -> str:
    presets = [
        ("paper", "Paper", "Warm Archival", "Terracotta / Amber"),
        ("vellum", "Vellum", "Aged Parchment", "Burgundy / Brass"),
        ("sage", "Sage", "Botanical Calm", "Forest / Mist Mint"),
        ("slate", "Slate", "Architectural Cool", "Blueprint / Sky Steel"),
        ("ink", "Ink", "High-Contrast Studio", "Cobalt / Cool Blue"),
    ]
    cards = []
    for mode in ("light", "dark"):
        for slug, name, mood, accent_pair in presets:
            cards.append(f"""
<div class="preset-card theme-{mode} pi-scheme-{slug}">
  <div class="pc-chrome">
    <span class="pc-dot"></span>
    <span class="pc-name">{name}</span>
    <span class="pc-mode">{mode.upper()}</span>
  </div>
  <div class="pc-body markdown-rendered">
    <div class="pc-title">The Quiet Craft</div>
    <p class="pc-prose">Calm contrast for writing, <a class="internal-link">linked notes</a>, and 中英文混排阅读。</p>
    <div class="pc-tags"><a class="tag">#reading</a><a class="tag">#{slug}</a></div>
    <div class="pc-meta">{mood}</div>
    <div class="pc-swatches">
      <span class="sw" style="background: var(--background-secondary);" title="secondary"></span>
      <span class="sw" style="background: var(--background-primary-alt);" title="alt"></span>
      <span class="sw" style="background: var(--interactive-accent);" title="accent"></span>
      <span class="sw" style="background: var(--text-muted);" title="muted"></span>
      <span class="sw" style="background: var(--text-normal);" title="ink"></span>
    </div>
    <div class="pc-pair">{accent_pair}</div>
  </div>
</div>""")
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><style>{css}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; padding: 0; width: 1280px; height: 760px; overflow: hidden; background: #141310; color: #eae4d9; font-family: var(--pi-font-sans); }}
.wrap {{ padding: 28px 30px 26px; display: flex; flex-direction: column; height: 760px; gap: 18px; }}
.hdr {{ display: flex; align-items: baseline; justify-content: space-between; border-bottom: 1px solid #2e2b25; padding-bottom: 12px; }}
.hdr h1 {{ margin: 0; font-family: var(--pi-font-serif); font-size: 26px; font-weight: 700; color: #faf7f2; letter-spacing: -0.02em; }}
.hdr .sub {{ font-size: 13px; color: #a9a192; }}
.grid {{ display: grid; grid-template-columns: repeat(5, 1fr); grid-template-rows: 1fr 1fr; gap: 16px; flex: 1; }}
.preset-card {{ display: flex; flex-direction: column; background: var(--background-primary); color: var(--text-normal); border: 1px solid var(--background-modifier-border); border-radius: 10px; overflow: hidden; }}
.pc-chrome {{ display: flex; align-items: center; gap: 7px; padding: 9px 12px; background: var(--background-secondary); border-bottom: 1px solid var(--background-modifier-border); }}
.pc-dot {{ width: 9px; height: 9px; border-radius: 50%; background: var(--interactive-accent); }}
.pc-name {{ font-size: 13px; font-weight: 700; color: var(--text-normal); }}
.pc-mode {{ margin-left: auto; font-size: 9.5px; font-weight: 700; letter-spacing: 0.06em; color: var(--text-muted); }}
.pc-body {{ padding: 14px 14px 12px; display: flex; flex-direction: column; flex: 1; }}
.pc-title {{ font-family: var(--pi-font-serif); font-size: 19px; font-weight: 700; color: var(--text-normal); margin-bottom: 7px; letter-spacing: -0.015em; }}
.pc-prose {{ font-size: 11.4px; line-height: 1.56; margin: 0 0 11px; color: var(--text-normal); min-height: 36px; }}
.pc-prose a.internal-link {{ color: var(--text-accent); }}
.pc-tags {{ display: flex; gap: 5px; margin-bottom: 12px; }}
.pc-tags a.tag {{ font-size: 10px; padding: 2px 7px; }}
.pc-meta {{ margin-top: auto; font-size: 11px; font-weight: 600; color: var(--text-muted); margin-bottom: 7px; }}
.pc-swatches {{ display: flex; gap: 6px; margin-bottom: 7px; }}
.sw {{ flex: 1; height: 18px; border-radius: 4px; border: 1px solid var(--background-modifier-border-hover); }}
.pc-pair {{ font-size: 10px; color: var(--text-faint); }}
</style></head>
<body><div class="wrap">
  <div class="hdr">
    <h1>Paper &amp; Ink — 5 Dual-Mode Presets</h1>
    <span class="sub">Switch instantly via Style Settings · Verified WCAG AAA body text &amp; AA accents across all 10 palettes</span>
  </div>
  <div class="grid">{''.join(cards)}</div>
</div></body></html>"""


def build_components_html(css: str, stats: dict) -> str:
    p_dark = stats["contrasts"]["paper-dark"]
    v_dark = stats["contrasts"]["vellum-dark"]
    i_dark = stats["contrasts"]["ink-dark"]
    tasks = [
        (" ", "Todo item", False),
        ("x", "Completed task", True),
        ("!", "Urgent priority", False),
        ("?", "Open question", False),
        ("/", "In progress", False),
        ("-", "Cancelled", False),
        (">", "Forwarded", False),
        ("<", "Scheduled", False),
        ("*", "Starred highlight", False),
        ("i", "Info reference", False),
        ("I", "Idea spark", False),
        ("b", "Bookmark", False),
        ("l", "Location pin", False),
        ("$", "Finance / cost", False),
        ("S", "Savings / metric", False),
    ]
    def task_list(cls: str) -> str:
        items = []
        for sym, desc, checked in tasks:
            chk = " checked" if checked else ""
            li_cls = "task-list-item is-checked" if checked else "task-list-item"
            items.append(f'<li class="{li_cls}" data-task="{sym}"><input type="checkbox" class="task-list-item-checkbox"{chk}><span><code>[{sym}]</code> {desc}</span></li>')
        return f'<ul class="task-grid {cls}">' + "".join(items) + "</ul>"

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><style>{css}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; padding: 0; width: 1280px; height: 800px; overflow: hidden; font-family: var(--pi-font-sans); }}
.canvas {{ display: grid; grid-template-columns: 1fr 1fr; width: 1280px; height: 800px; }}
.col {{ padding: 15px 24px 14px; background: var(--background-primary); color: var(--text-normal); display: flex; flex-direction: column; gap: 7px; overflow: hidden; }}
.col.dark {{ border-left: 1px solid var(--background-modifier-border); }}
.markdown-rendered h3.sec-h {{ font-size: 10px; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; color: var(--text-accent); border-bottom: 1px solid var(--background-modifier-border); padding-bottom: 3px; margin: 2px 0 0; line-height: 1.2; }}
.top-row {{ display: flex; align-items: baseline; justify-content: space-between; margin-bottom: 0; }}
.markdown-rendered .top-row h1 {{ margin: 0; font-family: var(--pi-font-serif); font-size: 20px; line-height: 1.2; }}
.pill {{ font-size: 10px; font-weight: 700; letter-spacing: 0.06em; padding: 2px 8px; border-radius: 999px; background: var(--background-modifier-active-hover); color: var(--text-accent); }}
.task-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 4px 10px; list-style: none; padding: 0; margin: 0; font-size: 10.8px; }}
.task-grid li {{ display: flex; align-items: center; gap: 6px; white-space: nowrap; overflow: hidden; }}
.task-grid code {{ font-size: 9.5px; padding: 1px 3px; }}
.callout-stack {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }}
.callout-demo {{ margin: 0; padding: 7px 10px; font-size: 10.5px; }}
.co-rule {{ border-width: 0 0 0 3px; border-color: rgb(var(--callout-color)); border-radius: 0 var(--callout-radius) var(--callout-radius) 0; background-color: rgba(var(--callout-color), 0.06); }}
.co-outline {{ background-color: var(--pi-card-bg); border: 1px solid rgba(var(--callout-color), 0.42); }}
.list-cards > ul {{ margin: 0; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }}
.list-cards > ul > li {{ padding: 8px 10px; gap: 3px; font-size: 10.5px; }}
.card-t {{ font-weight: 700; font-size: 11.4px; color: var(--text-normal); }}
.card-s {{ color: var(--text-muted); font-size: 10px; }}
.plugin-row {{ display: grid; grid-template-columns: 1.4fr 1fr; gap: 10px; }}
.kanban-plugin__board {{ padding: 6px; border-radius: var(--radius-l); display: grid; grid-template-columns: 1fr 1fr; gap: 7px; border: 1px solid var(--background-modifier-border); }}
.kanban-plugin__lane {{ padding: 6px; display: flex; flex-direction: column; gap: 4px; }}
.lane-h {{ font-size: 10px; font-weight: 700; color: var(--text-muted); }}
.kanban-plugin__item-content-wrapper {{ padding: 4px 7px; font-size: 10.2px; }}
.cal-box {{ background: var(--background-secondary); border: 1px solid var(--background-modifier-border); border-radius: var(--radius-l); padding: 7px 9px; }}
.cal-title {{ font-size: 10px; font-weight: 700; color: var(--text-muted); margin-bottom: 4px; text-align: center; }}
.cal-days {{ display: grid; grid-template-columns: repeat(7, 1fr); gap: 2px; text-align: center; font-size: 9.8px; }}
.cal-days .day {{ padding: 2px 0; color: var(--text-normal); }}
.tbl-wrap table {{ width: 100%; margin: 0; font-size: 10.5px; }}
.tbl-wrap thead th, .tbl-wrap td {{ padding: 4px 9px; }}
.cjk-sample {{ margin-top: auto; padding: 8px 12px; background: var(--background-primary-alt); border-inline-start: 3px solid var(--interactive-accent); border-radius: 0 var(--radius-m) var(--radius-m) 0; font-size: 10.5px; line-height: 1.5; color: var(--text-normal); }}
</style></head>
<body><div class="canvas">
  <div class="col theme-light pi-scheme-paper pi-table-striped markdown-rendered">
    <div class="top-row"><h1>Components Showcase</h1><span class="pill">LIGHT · PAPER</span></div>
    <h3 class="sec-h">15 Inline SVG Task Checkboxes (Zero External Icons)</h3>
    {task_list("")}
    <h3 class="sec-h">3 Callout Styles (Soft · Left Rule · Outline)</h3>
    <div class="callout-stack">
      <div class="callout callout-demo" style="--callout-color: var(--color-blue-rgb);"><div class="callout-title">Soft Paper</div><div>Calm tinted wash.</div></div>
      <div class="callout callout-demo co-rule" style="--callout-color: var(--color-green-rgb);"><div class="callout-title">Left Rule</div><div>Editorial accent bar.</div></div>
      <div class="callout callout-demo co-outline" style="--callout-color: var(--color-purple-rgb);"><div class="callout-title">Outlined</div><div>Crisp card border.</div></div>
    </div>
    <h3 class="sec-h">Cards cssclass (Dataview / Reading Lists)</h3>
    <div class="list-cards cards-cols-3"><ul>
      <li><div class="card-t">The Elements of Style</div><div class="card-s">Strunk &amp; White · 1920</div><div><a class="tag">#writing</a></div></li>
      <li><div class="card-t">Thinking in Systems</div><div class="card-s">Donella Meadows · 2008</div><div><a class="tag">#systems</a></div></li>
      <li><div class="card-t">Grid Systems</div><div class="card-s">Josef Müller-Brockmann</div><div><a class="tag">#design</a></div></li>
    </ul></div>
    <h3 class="sec-h">Striped Table (tabular-nums)</h3>
    <div class="tbl-wrap"><table>
      <thead><tr><th>Metric</th><th>Paper &amp; Ink</th><th>Top 50 Median</th></tr></thead>
      <tbody>
        <tr><td>Theme Size</td><td>{stats['kb']:.1f} KB</td><td>121.1 KB</td></tr>
        <tr><td>!important Debt</td><td>{stats['important']}</td><td>24</td></tr>
        <tr><td>External URLs</td><td>{stats['ext_urls']}</td><td>6% use external</td></tr>
      </tbody>
    </table></div>
    <h3 class="sec-h">Kanban &amp; Calendar Compatibility</h3>
    <div class="plugin-row">
      <div class="kanban-plugin__board">
        <div class="kanban-plugin__lane"><div class="lane-h">Drafting</div><div class="kanban-plugin__item-content-wrapper">Preset swatches</div><div class="kanban-plugin__item-content-wrapper">Mobile targets</div></div>
        <div class="kanban-plugin__lane"><div class="lane-h">Shipped</div><div class="kanban-plugin__item-content-wrapper">WCAG AAA audit</div><div class="kanban-plugin__item-content-wrapper">v1.0.0 release</div></div>
      </div>
      <div class="cal-box calendar">
        <div class="cal-title">December 2026</div>
        <div class="cal-days">
          <span class="day">14</span><span class="day">15</span><span class="day">16</span><span class="day">17</span><span class="day">18</span><span class="day">19</span><span class="day">20</span>
          <span class="day">21</span><span class="day">22</span><span class="day">23</span><span class="day">24</span><span class="day">25</span><span class="day today">26</span><span class="day active">27</span>
        </div>
      </div>
    </div>
    <div class="cjk-sample"><strong>CJK + Latin Pairing:</strong> 衬线标题搭配无衬线正文与等宽数字，在中文与英文混合排版中依然保持稳定的字重与阅读节奏 — optimized with <code>pi-cjk-spacing</code>.</div>
  </div>
  <div class="col dark theme-dark pi-scheme-paper pi-table-striped markdown-rendered">
    <div class="top-row"><h1>Dark Mode Parity</h1><span class="pill">DARK · PAPER</span></div>
    <h3 class="sec-h">15 Inline SVG Task Checkboxes (Dark-Ink High Contrast)</h3>
    {task_list("")}
    <h3 class="sec-h">3 Callout Styles (Soft · Left Rule · Outline)</h3>
    <div class="callout-stack">
      <div class="callout callout-demo" style="--callout-color: var(--color-blue-rgb);"><div class="callout-title">Soft Paper</div><div>Calm tinted wash.</div></div>
      <div class="callout callout-demo co-rule" style="--callout-color: var(--color-green-rgb);"><div class="callout-title">Left Rule</div><div>Editorial accent bar.</div></div>
      <div class="callout callout-demo co-outline" style="--callout-color: var(--color-purple-rgb);"><div class="callout-title">Outlined</div><div>Crisp card border.</div></div>
    </div>
    <h3 class="sec-h">Cards cssclass (Dataview / Reading Lists)</h3>
    <div class="list-cards cards-cols-3"><ul>
      <li><div class="card-t">The Elements of Style</div><div class="card-s">Strunk &amp; White · 1920</div><div><a class="tag">#writing</a></div></li>
      <li><div class="card-t">Thinking in Systems</div><div class="card-s">Donella Meadows · 2008</div><div><a class="tag">#systems</a></div></li>
      <li><div class="card-t">Grid Systems</div><div class="card-s">Josef Müller-Brockmann</div><div><a class="tag">#design</a></div></li>
    </ul></div>
    <h3 class="sec-h">Striped Table (tabular-nums)</h3>
    <div class="tbl-wrap"><table>
      <thead><tr><th>Preset</th><th>Normal Ratio</th><th>Muted Ratio</th></tr></thead>
      <tbody>
        <tr><td>Paper Dark</td><td>{p_dark['normal']:.2f} : 1</td><td>{p_dark['muted']:.2f} : 1</td></tr>
        <tr><td>Vellum Dark</td><td>{v_dark['normal']:.2f} : 1</td><td>{v_dark['muted']:.2f} : 1</td></tr>
        <tr><td>Ink Dark</td><td>{i_dark['normal']:.2f} : 1</td><td>{i_dark['muted']:.2f} : 1</td></tr>
      </tbody>
    </table></div>
    <h3 class="sec-h">Kanban &amp; Calendar Compatibility</h3>
    <div class="plugin-row">
      <div class="kanban-plugin__board">
        <div class="kanban-plugin__lane"><div class="lane-h">Drafting</div><div class="kanban-plugin__item-content-wrapper">Preset swatches</div><div class="kanban-plugin__item-content-wrapper">Mobile targets</div></div>
        <div class="kanban-plugin__lane"><div class="lane-h">Shipped</div><div class="kanban-plugin__item-content-wrapper">WCAG AAA audit</div><div class="kanban-plugin__item-content-wrapper">v1.0.0 release</div></div>
      </div>
      <div class="cal-box calendar">
        <div class="cal-title">December 2026</div>
        <div class="cal-days">
          <span class="day">14</span><span class="day">15</span><span class="day">16</span><span class="day">17</span><span class="day">18</span><span class="day">19</span><span class="day">20</span>
          <span class="day">21</span><span class="day">22</span><span class="day">23</span><span class="day">24</span><span class="day">25</span><span class="day today">26</span><span class="day active">27</span>
        </div>
      </div>
    </div>
    <div class="cjk-sample"><strong>Dark Charcoal Comfort:</strong> 深暖炭灰底色避免纯黑眩光，低饱和度语义色与深墨 SVG 图标确保夜间同样清晰可读 — zero harsh neon.</div>
  </div>
</div></body></html>"""


def render_all(stats: dict) -> None:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    css = CSS_PATH.read_text(encoding="utf-8")
    jobs = [
        ("screenshot.png", 1280, 720, build_screenshot_html(css, stats), ROOT / "screenshot.png"),
        ("docs/presets-gallery.png", 1280, 760, build_presets_html(css), DOCS_DIR / "presets-gallery.png"),
        ("docs/components-showcase.png", 1280, 800, build_components_html(css, stats), DOCS_DIR / "components-showcase.png"),
    ]
    print("\n=== RENDERING SHOWCASE PNGS ===")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        for label, w, h, html, out_path in jobs:
            page = browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
            page.set_content(html, wait_until="load")
            page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
            page.screenshot(path=str(out_path), type="png", full_page=False)
            page.close()
            size_kb = out_path.stat().st_size / 1024.0
            print(f"  wrote {label} ({w}x{h}, {size_kb:.1f} KB)")
        browser.close()


def main() -> int:
    rc, stats = run_audit()
    if rc != 0:
        return rc
    render_all(stats)
    return 0


if __name__ == "__main__":
    sys.exit(main())
