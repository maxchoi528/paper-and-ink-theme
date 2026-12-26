#!/usr/bin/env python3
"""Static structural audit, 52-token Obsidian core check, 80-pigment WCAG check,
and Playwright showcase renderer for Paper and Ink v1.1.1."""

from __future__ import annotations

import json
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

CORE_TOKENS = [
    "--color-base-00", "--color-base-05", "--color-base-10", "--color-base-20",
    "--color-base-25", "--color-base-30", "--color-base-35", "--color-base-40",
    "--color-base-50", "--color-base-60", "--color-base-70", "--color-base-100",
    "--titlebar-background", "--titlebar-background-focused",
    "--divider-color", "--divider-width",
    "--shadow-s", "--shadow-l",
    "--code-background", "--code-normal", "--code-comment", "--code-keyword", "--code-string", "--code-function", "--code-value",
    "--bold-color", "--italic-color", "--bold-weight",
    "--link-color", "--link-color-hover", "--link-external-color", "--link-unresolved-color",
    "--hr-color", "--hr-thickness",
    "--callout-border-width", "--callout-blend-mode", "--callout-title-color",
    "--tab-background-active", "--tab-text-color-active", "--tab-curve",
    "--bases-table-header-background", "--bases-cards-background",
    "--checkbox-color", "--checkbox-marker-color", "--checkbox-border-color",
    "--scrollbar-thumb-bg", "--scrollbar-active-thumb-bg",
    "--cursor-color", "--caret-color",
    "--icon-color", "--icon-color-hover", "--icon-color-active",
]

SEM_KEYS = ["red", "orange", "yellow", "green", "cyan", "blue", "purple", "pink"]

NOTE_ICON_SVG = '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/></svg>'
TIP_ICON_SVG = '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 18h6M10 22h4M12 2a7 7 0 0 0-4 12.7c.7.5 1 1.3 1 2.1V17h6v-.2c0-.8.3-1.6 1-2.1A7 7 0 0 0 12 2z"/></svg>'
QUOTE_ICON_SVG = '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 11h6V5H4zM14 11h6V5h-6zM10 11v3a3 3 0 0 1-3 3M20 11v3a3 3 0 0 1-3 3"/></svg>'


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
    for vm in re.finditer(r"(--[a-zA-Z0-9-]+)\s*:\s*([^;]+);", m.group(1)):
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
    stats: dict = {"contrasts": {}, "kb": 0.0, "important": 0, "ext_urls": 0, "core_hit": 0, "ss_controls": 0}
    raw = CSS_PATH.read_text(encoding="utf-8")
    code = strip_comments(raw)

    braces_open = code.count("{")
    braces_close = code.count("}")
    important_count = len(re.findall(r"!important\b", code, flags=re.IGNORECASE))
    imports = re.findall(r"@import\b", code, flags=re.IGNORECASE)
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
    borders = len(re.findall(r"\bborder(?:-(?:top|right|bottom|left|inline|block)(?:-(?:start|end))?)?(?:-width)?\s*:", code))
    shadows = len(re.findall(r"\bbox-shadow\s*:", code))

    core_present = [t for t in CORE_TOKENS if t in code]
    core_missing = [t for t in CORE_TOKENS if t not in code]

    ss_match = re.search(r"/\*\s*@settings(.*?)\*/", raw, flags=re.DOTALL)
    ss_controls = ss_headings = 0
    if ss_match:
        types = re.findall(r"^\s*type:\s*([a-z-]+)\s*$", ss_match.group(1), flags=re.MULTILINE)
        ss_headings = sum(1 for t in types if t == "heading")
        ss_controls = sum(1 for t in types if t != "heading")

    checkbox_glyphs = sorted(set(re.findall(r'data-task="([^"]+)"', code)))
    stats.update({
        "kb": kb, "lines": lines, "important": important_count, "ext_urls": len(ext_urls),
        "core_hit": len(core_present), "ss_controls": ss_controls, "borders": borders, "shadows": shadows,
    })

    print("=== PAPER AND INK v1.1.1 STATIC AUDIT ===")
    print(f"Size: {kb:.1f} KB | Lines: {lines} | Unique CSS vars: {len(all_vars)}")
    print(f"Obsidian Core Tokens: {len(core_present)}/{len(CORE_TOKENS)} | Missing: {core_missing}")
    print(f"Style Settings controls: {ss_controls} (headings: {ss_headings})")
    print(f"Borders: {borders} | Shadows: {shadows} | mask-image SVGs: {len(svg_uris)} | data-task ({len(checkbox_glyphs)}): {''.join(checkbox_glyphs)}")
    print(f"Braces: {{={braces_open} }}={braces_close} | !important: {important_count} | @import: {len(imports)} | ext URLs: {len(ext_urls)}")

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
    if len(core_present) < len(CORE_TOKENS):
        failures.append(f"Missing core tokens: {core_missing}")

    if TOP50_REPORT.exists():
        rep = json.loads(TOP50_REPORT.read_text(encoding="utf-8"))
        print("\n=== BENCHMARK vs TOP 50 MEDIAN ===")
        print(f"  Size: {kb:.1f} KB vs {rep['kb']['median']:.1f} KB | !important: {important_count} vs {rep['important']['median']} | CSS vars: {len(all_vars)} vs {rep['css_vars']['median']} | Core Tokens: {len(core_present)}/52 (was 1/52)")

    base_light = extract_block_vars(code, r"\.theme-light,\s*\.theme-light\.pi-scheme-paper")
    base_dark = extract_block_vars(code, r"\.theme-dark,\s*\.theme-dark\.pi-scheme-paper")
    presets = ["paper", "vellum", "sage", "slate", "ink"]

    print("\n=== WCAG 2.1 MATRIX (5 PRESETS x 2 MODES + 80 INK PIGMENTS) ===")
    print(f"{'Preset':<14} {'p>s':>5} {'p>b':>5} {'norm':>7} {'muted':>6} {'faint':>6} {'acc':>6} {'onA':>6} {'inkBg':>6} {'glyph':>6}")
    print("-" * 78)
    for mode, base in (("light", base_light), ("dark", base_dark)):
        for p in presets:
            merged = dict(base)
            if p != "paper":
                merged.update(extract_block_vars(code, rf"\.theme-{mode}\.pi-scheme-{p}"))
            bg = resolve_var(merged["--background-primary"], merged)
            sec = resolve_var(merged["--background-secondary"], merged)
            brd = resolve_var(merged["--background-modifier-border"], merged)
            fg = resolve_var(merged["--text-normal"], merged)
            mu = resolve_var(merged["--text-muted"], merged)
            fa = resolve_var(merged["--text-faint"], merged)
            ac = resolve_var(merged["--pi-accent-color"], merged)
            oa = resolve_var(merged["--text-on-accent"], merged)
            gly = resolve_var(merged["--pi-enamel-ink"], merged)

            ps = contrast_ratio(bg, sec)
            pb = contrast_ratio(bg, brd)
            cn = contrast_ratio(fg, bg)
            cm = contrast_ratio(mu, bg)
            cf = contrast_ratio(fa, bg)
            ca = contrast_ratio(ac, bg)
            co = contrast_ratio(oa, ac)
            min_ink = min(contrast_ratio(merged[f"--color-{s}"], bg) for s in SEM_KEYS)
            min_gly = min(contrast_ratio(gly, merged[f"--color-{s}"]) for s in SEM_KEYS)

            stats["contrasts"][f"{p}-{mode}"] = {
                "normal": cn, "muted": cm, "faint": cf, "accent": ca, "on_acc": co,
                "min_ink": min_ink, "min_gly": min_gly, "ps": ps, "pb": pb,
            }
            print(f"{f'{p}-{mode}':<14} {ps:>4.2f}x {pb:>4.2f}x {cn:>6.2f}x {cm:>5.2f}x {cf:>5.2f}x {ca:>5.2f}x {co:>5.2f}x {min_ink:>5.2f}x {min_gly:>5.2f}x")
            if cn < 12.0: failures.append(f"{p}-{mode}: normal {cn:.2f} < 12.0")
            if cm < 5.5: failures.append(f"{p}-{mode}: muted {cm:.2f} < 5.5")
            if cf < 4.0: failures.append(f"{p}-{mode}: faint {cf:.2f} < 4.0")
            if ca < 4.5: failures.append(f"{p}-{mode}: accent {ca:.2f} < 4.5")
            if co < 4.5: failures.append(f"{p}-{mode}: onAccent {co:.2f} < 4.5")
            if min_ink < 4.2: failures.append(f"{p}-{mode}: min ink on bg {min_ink:.2f} < 4.2")
            if min_gly < 4.0: failures.append(f"{p}-{mode}: min glyph on ink {min_gly:.2f} < 4.0")

    if failures:
        print("\nAUDIT FAILURES:")
        for f in failures:
            print("  -", f)
        return 1, stats
    print("\nALL 52 CORE TOKENS, STATIC & 80-PIGMENT WCAG CHECKS PASSED.")
    return 0, stats


def workspace_pane_html(mode: str, preset: str, label: str, stats: dict) -> str:
    paper_c = stats["contrasts"][f"paper-{mode}"]["normal"]
    slate_c = stats["contrasts"][f"slate-{mode}"]["normal"]
    return f"""
<div class="pi-pane theme-{mode} pi-scheme-{preset}">
  <div class="pi-ribbon workspace-ribbon">
    <div class="rib-dot active"></div><div class="rib-dot"></div><div class="rib-dot"></div><div class="rib-dot"></div>
    <div class="rib-spacer"></div><div class="rib-dot"></div>
  </div>
  <div class="pi-sidebar">
    <div class="pi-vault-title">Archival Vault</div>
    <div class="nav-folder mod-root"><div class="nav-folder-children">
      <div class="nav-folder">
        <div class="nav-folder-title">▾ 01 Essays</div>
        <div class="nav-file-title is-active">Design Systems &amp; Paper</div>
        <div class="nav-file-title">Typographic Rhythm</div>
        <div class="nav-file-title">Reading Notes · Rhythm</div>
      </div>
      <div class="nav-folder">
        <div class="nav-folder-title">▾ 02 Atlas</div>
        <div class="nav-file-title">MOC — Architecture</div>
        <div class="nav-file-title">Reading Ledger 2026</div>
      </div>
      <div class="nav-folder"><div class="nav-folder-title">▸ 03 Archive</div></div>
    </div></div>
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
    <div class="pi-doc pi-paper-surface markdown-rendered">
      <div class="inline-title">Design Systems &amp; Archival Paper</div>
      <div class="metadata-container">
        <div class="meta-row"><span class="meta-k">updated</span><span class="meta-v">2026-12-26</span></div>
        <div class="meta-row"><span class="meta-k">status</span><span class="meta-v">evergreen · <mark>v1.1.1</mark></span></div>
        <div class="meta-row"><span class="meta-k">tags</span><span class="meta-v"><a class="tag">#typography</a> <a class="tag">#editorial</a> <a class="tag">#pkm</a></span></div>
      </div>
      <h2>Why Warm Surfaces Feel Effortless</h2>
      <p>Long-form thinking deserves calm depth rather than flat glare. Print-grade serif headings paired with crisp prose and <a class="internal-link">semantic base ramps</a> — balanced measure and generous breathing room — keep extended sessions quiet and luminous.</p>
      <blockquote><p>Good typography is like a well-lit room: you notice the warmth before you notice the fixture.</p></blockquote>
      <div class="callout" style="--callout-color: var(--color-blue-rgb);">
        <div class="callout-title"><span class="callout-icon">{NOTE_ICON_SVG}</span><span>Note · Editorial Craft</span></div>
        <div class="callout-content">All 52 Obsidian core tokens, 80 calibrated ink pigments, and syntax colors harmonize per preset.</div>
      </div>
      <table>
        <thead><tr><th>Preset</th><th>Surface</th><th>Contrast</th><th>Words</th></tr></thead>
        <tbody>
          <tr><td>Paper</td><td>Cotton Archival</td><td>{paper_c:.2f} : 1</td><td>12,480</td></tr>
          <tr><td>Slate</td><td>Drafting Vellum</td><td>{slate_c:.2f} : 1</td><td>8,910</td></tr>
        </tbody>
      </table>
      <ul class="task-list">
        <li class="task-list-item is-checked" data-task="x"><input type="checkbox" class="task-list-item-checkbox" checked><p>Full 52/52 Obsidian core base ramp</p></li>
        <li class="task-list-item" data-task="/"><input type="checkbox" class="task-list-item-checkbox"><span>Calibrate cotton grain &amp; ambient glow</span></li>
        <li class="task-list-item" data-task="!"><input type="checkbox" class="task-list-item-checkbox"><span>Verify 80 enamel-stamp ink pigments</span></li>
      </ul>
      <hr>
      <pre><code><span class="token comment">/* Editorial token harmony */</span>
<span class="token selector">.theme-light</span> {{ <span class="token property">--accent-h</span><span class="token operator">:</span> <span class="token number">14</span>; <span class="token property">--code-string</span><span class="token operator">:</span> <span class="token string">"sage-ink"</span>; }}</code></pre>
    </div>
    <div class="status-bar"><span>248 words · 4 backlinks</span><span>Paper and Ink · v1.1.1</span></div>
  </div>
</div>"""


def build_screenshot_html(css: str, stats: dict) -> str:
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><style>{css}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; padding: 0; width: 1280px; height: 720px; overflow: hidden; background: #0e0d0b; font-family: var(--pi-font-sans); }}
.split {{ display: grid; grid-template-columns: 1fr 1fr; width: 1280px; height: 720px; gap: 2px; background: #26231e; }}
.pi-pane {{ display: grid; grid-template-columns: 30px 160px 1fr; height: 720px; background: var(--background-primary); color: var(--text-normal); overflow: hidden; }}
.pi-ribbon {{ display: flex; flex-direction: column; align-items: center; gap: 11px; padding: 13px 0; border-right: 1px solid var(--divider-color); }}
.rib-dot {{ width: 11px; height: 11px; border-radius: 3px; background: var(--icon-color); opacity: 0.42; }}
.rib-dot.active {{ background: var(--interactive-accent); opacity: 1; }}
.rib-spacer {{ flex: 1; }}
.pi-sidebar {{ background: var(--background-secondary); border-right: 1px solid var(--divider-color); padding: 11px 8px; display: flex; flex-direction: column; gap: 8px; }}
.pi-vault-title {{ font-size: 10.2px; font-weight: 700; letter-spacing: 0.06em; text-transform: uppercase; color: var(--text-faint); padding: 0 5px 6px; border-bottom: 1px solid var(--divider-color); }}
.nav-folder-title {{ font-size: 11px; padding: 3px 5px; margin-top: 3px; color: var(--text-normal); }}
.nav-file-title {{ font-size: 10.6px; padding: 3.5px 6px 3.5px 11px; color: var(--text-muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.pi-mini-cal {{ margin-top: auto; padding: 7px 6px; background: color-mix(in srgb, var(--background-primary) 55%, transparent); border-radius: var(--radius-m); box-shadow: inset 0 0 0 1px var(--divider-color); }}
.cal-head {{ font-size: 9.8px; font-weight: 600; color: var(--text-muted); text-align: center; margin-bottom: 4px; }}
.cal-grid {{ display: grid; grid-template-columns: repeat(7, 1fr); gap: 2px; text-align: center; font-size: 9.2px; color: var(--text-muted); }}
.cal-grid .day {{ padding: 2px 0; }}
.pi-editor {{ display: flex; flex-direction: column; height: 720px; background: var(--background-primary); min-width: 0; }}
.pi-tabbar {{ display: flex; align-items: center; gap: 4px; height: 33px; padding: 0 10px; background: var(--titlebar-background); border-bottom: 1px solid var(--divider-color); }}
.workspace-tab-header {{ font-size: 10.6px; padding: 6px 10px; color: var(--text-muted); white-space: nowrap; border-radius: 6px 6px 0 0; }}
.pi-mode-badge {{ margin-left: auto; font-size: 9px; font-weight: 700; letter-spacing: 0.06em; text-transform: uppercase; color: var(--text-accent); background: var(--background-modifier-active-hover); padding: 2px 7px; border-radius: 999px; }}
.pi-doc {{ flex: 1; padding: 17px 26px 10px; overflow: hidden; font-size: 11.4px; line-height: 1.52; }}
.pi-doc .inline-title {{ font-size: 19.5px; margin: 0 0 8px; padding-bottom: 3px; }}
.pi-doc .metadata-container {{ padding: 7px 11px; margin-bottom: 9px; display: flex; flex-direction: column; gap: 2.5px; font-size: 10.2px; }}
.meta-row {{ display: flex; gap: 10px; align-items: center; }}
.meta-k {{ width: 50px; color: var(--text-faint); font-weight: 500; }}
.meta-v {{ color: var(--text-normal); display: flex; gap: 4px; flex-wrap: wrap; align-items: center; }}
.pi-doc a.tag {{ font-size: 9.4px; padding: 1px 6px; }}
.pi-doc h2 {{ font-size: 14.5px; margin: 9px 0 4px; color: var(--text-normal); }}
.pi-doc p {{ margin: 0 0 6px; color: var(--text-normal); }}
.pi-doc blockquote {{ margin: 7px 0; padding: 7px 14px 7px 32px; font-size: 10.6px; }}
.pi-doc blockquote::before {{ font-size: 2.2em; left: 9px; top: -1px; }}
.pi-doc blockquote p {{ margin: 0; color: var(--text-muted); }}
.pi-doc .callout {{ padding: 8px 12px; margin: 7px 0; font-size: 10.4px; }}
.pi-doc .callout-title {{ font-size: 10.6px; }}
.pi-doc .callout-content {{ margin-top: 2px; color: var(--text-muted); }}
.pi-doc table {{ margin: 7px 0; font-size: 10.3px; min-width: 100%; width: 100%; }}
.pi-doc thead th {{ padding: 5px 8px; font-size: 9px; }}
.pi-doc td {{ padding: 4.5px 8px; }}
.task-list {{ list-style: none; padding: 0; margin: 7px 0; display: flex; flex-direction: column; gap: 4px; font-size: 10.6px; }}
.task-list li {{ display: flex; align-items: center; gap: 7px; }}
.task-list li p {{ margin: 0; }}
.pi-doc hr {{ margin: 10px auto; }}
.pi-doc pre {{ margin: 0; padding: 8px 11px; font-size: 9.8px; }}
.status-bar {{ display: flex; justify-content: space-between; align-items: center; height: 23px; padding: 0 12px; font-size: 9.6px; color: var(--text-muted); border-top: 1px solid var(--divider-color); }}
</style></head>
<body><div class="split">
{workspace_pane_html("light", "paper", "Light · Paper", stats)}
{workspace_pane_html("dark", "paper", "Dark · Paper", stats)}
</div></body></html>"""


def build_presets_html(css: str) -> str:
    presets = [
        ("paper", "Paper", "Cotton Archival", "Terracotta / Amber"),
        ("vellum", "Vellum", "Aged Parchment", "Burgundy / Brass"),
        ("sage", "Sage", "Botanical Washi", "Pine Moss / Celadon"),
        ("slate", "Slate", "Architectural Drafting", "Blueprint / Ice Steel"),
        ("ink", "Ink", "Gallery Rag Print", "Prussian / Moonlight"),
    ]
    swatches_html = "".join(
        f'<span class="ink-dot" style="background: var(--color-{c});"></span>'
        for c in SEM_KEYS
    )
    cards = []
    for mode in ("light", "dark"):
        for slug, name, mood, pair in presets:
            cards.append(f"""
<div class="preset-card theme-{mode} pi-scheme-{slug}">
  <div class="pc-chrome"><span class="pc-dot"></span><span class="pc-name">{name}</span><span class="pc-mode">{mode.upper()}</span></div>
  <div class="pc-body pi-paper-surface markdown-rendered">
    <div class="pc-title">The Quiet Craft</div>
    <p class="pc-prose">Harmonious inks for writing, <a class="internal-link">linked notes</a>, and calm reading.</p>
    <div class="pc-tags"><a class="tag">#reading</a><a class="tag">#{slug}</a></div>
    <pre class="pc-code"><code><span class="token keyword">const</span> ink = <span class="token string">"{slug}"</span>;</code></pre>
    <div class="pc-meta">{mood}</div>
    <div class="pc-swatches">{swatches_html}</div>
    <div class="pc-pair">{pair}</div>
  </div>
</div>""")
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><style>{css}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; padding: 0; width: 1280px; height: 760px; overflow: hidden; background: #11100e; color: #ece6da; font-family: var(--pi-font-sans); }}
.wrap {{ padding: 24px 28px 22px; display: flex; flex-direction: column; height: 760px; gap: 16px; }}
.hdr {{ display: flex; align-items: baseline; justify-content: space-between; border-bottom: 1px solid #2b2722; padding-bottom: 10px; }}
.hdr h1 {{ margin: 0; font-family: var(--pi-font-serif); font-size: 22px; font-weight: 700; color: #faf7f0; letter-spacing: -0.02em; white-space: nowrap; }}
.hdr .sub {{ font-size: 11.4px; color: #aea494; white-space: nowrap; }}
.grid {{ display: grid; grid-template-columns: repeat(5, 1fr); grid-template-rows: 1fr 1fr; gap: 14px; flex: 1; }}
.preset-card {{ display: flex; flex-direction: column; background: var(--background-primary); color: var(--text-normal); border-radius: 12px; overflow: hidden; box-shadow: var(--pi-top-highlight), 0 6px 20px rgba(0,0,0,0.28); }}
.pc-chrome {{ display: flex; align-items: center; gap: 7px; padding: 8px 12px; background: var(--background-secondary); border-bottom: 1px solid var(--divider-color); }}
.pc-dot {{ width: 9px; height: 9px; border-radius: 50%; background: var(--interactive-accent); box-shadow: inset 0 1px 0 rgba(255,255,255,0.3); }}
.pc-name {{ font-size: 12.5px; font-weight: 700; color: var(--text-normal); }}
.pc-mode {{ margin-left: auto; font-size: 9px; font-weight: 700; letter-spacing: 0.06em; color: var(--text-faint); }}
.pc-body {{ padding: 13px 13px 11px; display: flex; flex-direction: column; flex: 1; }}
.pc-title {{ font-family: var(--pi-font-serif); font-size: 16.5px; font-weight: 700; color: var(--text-normal); margin-bottom: 6px; letter-spacing: -0.015em; }}
.pc-prose {{ font-size: 10.9px; line-height: 1.52; margin: 0 0 9px; color: var(--text-normal); min-height: 33px; }}
.pc-tags {{ display: flex; gap: 5px; margin-bottom: 9px; }}
.pc-tags a.tag {{ font-size: 9.4px; padding: 1.5px 6px; }}
.markdown-rendered pre.pc-code {{ margin: 0 0 10px; padding: 6px 8px; font-size: 9.4px; }}
.pc-meta {{ margin-top: auto; font-size: 10.5px; font-weight: 600; color: var(--text-muted); margin-bottom: 6px; }}
.pc-swatches {{ display: grid; grid-template-columns: repeat(8, 1fr); gap: 3px; margin-bottom: 6px; }}
.ink-dot {{ height: 14px; border-radius: 3px; box-shadow: inset 0 1px 0 rgba(255,255,255,0.22); }}
.pc-pair {{ font-size: 9.5px; color: var(--text-faint); }}
</style></head>
<body><div class="wrap">
  <div class="hdr">
    <h1>Paper and Ink — 5 Master-Calibrated Presets</h1>
    <span class="sub">80 unique low-saturation ink pigments · Dedicated syntax themes · Verified AAA body &amp; AA accents across all 10 modes</span>
  </div>
  <div class="grid">{''.join(cards)}</div>
</div></body></html>"""


def build_components_html(css: str, stats: dict) -> str:
    p_dark = stats["contrasts"]["paper-dark"]
    v_dark = stats["contrasts"]["vellum-dark"]
    i_dark = stats["contrasts"]["ink-dark"]
    tasks = [
        (" ", "Todo item", False), ("x", "Completed task", True), ("!", "Urgent priority", False),
        ("?", "Open question", False), ("/", "In progress", False), ("-", "Cancelled", False),
        (">", "Forwarded", False), ("<", "Scheduled", False), ("*", "Starred highlight", False),
        ("i", "Info reference", False), ("I", "Idea spark", False), ("b", "Bookmark", False),
        ("l", "Location pin", False), ("$", "Finance / cost", False), ("S", "Savings / metric", False),
    ]
    def task_list() -> str:
        items = []
        for sym, desc, checked in tasks:
            chk = " checked" if checked else ""
            cls = "task-list-item is-checked" if checked else "task-list-item"
            items.append(f'<li class="{cls}" data-task="{sym}"><input type="checkbox" class="task-list-item-checkbox"{chk}><span><code>[{sym}]</code> {desc}</span></li>')
        return '<ul class="task-grid">' + "".join(items) + "</ul>"

    def col_html(mode: str, heading: str, badge: str, tbl_html: str, note_text: str) -> str:
        return f"""
  <div class="col {'dark' if mode == 'dark' else ''} pi-paper-surface theme-{mode} pi-scheme-paper pi-table-striped markdown-rendered">
    <div class="top-row"><h1>{heading}</h1><span class="pill">{badge}</span></div>
    <h3 class="sec-h">15 Enamel-Stamp Checkboxes (Single-Source mask-image)</h3>
    {task_list()}
    <h3 class="sec-h">3 Callout Styles (Soft Wash · Left Rule · Outlined)</h3>
    <div class="callout-stack">
      <div class="callout callout-demo" style="--callout-color: var(--color-blue-rgb);"><div class="callout-title"><span class="callout-icon">{NOTE_ICON_SVG}</span><span>Soft Wash</span></div><div class="callout-content">Tonal gradient paper.</div></div>
      <div class="callout callout-demo co-rule" style="--callout-color: var(--color-green-rgb);"><div class="callout-title"><span class="callout-icon">{TIP_ICON_SVG}</span><span>Left Rule</span></div><div class="callout-content">Editorial margin bar.</div></div>
      <div class="callout callout-demo co-outline" style="--callout-color: var(--color-purple-rgb);"><div class="callout-title"><span class="callout-icon">{QUOTE_ICON_SVG}</span><span>Outlined</span></div><div class="callout-content">Crisp elevated card.</div></div>
    </div>
    <h3 class="sec-h">Cards cssclass (Elevated Paper Cards)</h3>
    <div class="list-cards cards-cols-3"><ul>
      <li><div class="card-t">The Elements of Style</div><div class="card-s">Strunk &amp; White · 1920</div><div><a class="tag">#writing</a></div></li>
      <li><div class="card-t">Thinking in Systems</div><div class="card-s">Donella Meadows · 2008</div><div><a class="tag">#systems</a></div></li>
      <li><div class="card-t">Grid Systems</div><div class="card-s">J. Müller-Brockmann</div><div><a class="tag">#design</a></div></li>
    </ul></div>
    <h3 class="sec-h">Magazine Three-Line Table (tabular-nums)</h3>
    <div class="tbl-wrap">{tbl_html}</div>
    <h3 class="sec-h">Kanban &amp; Calendar Compatibility</h3>
    <div class="plugin-row">
      <div class="kanban-plugin__board">
        <div class="kanban-plugin__lane"><div class="lane-h">Drafting</div><div class="kanban-plugin__item-content-wrapper">Cotton grain</div><div class="kanban-plugin__item-content-wrapper">Glass modals</div></div>
        <div class="kanban-plugin__lane"><div class="lane-h">Shipped</div><div class="kanban-plugin__item-content-wrapper">52/52 tokens</div><div class="kanban-plugin__item-content-wrapper">v1.1.1 release</div></div>
      </div>
      <div class="cal-box calendar">
        <div class="cal-title">December 2026</div>
        <div class="cal-days">
          <span class="day">14</span><span class="day">15</span><span class="day">16</span><span class="day">17</span><span class="day">18</span><span class="day">19</span><span class="day">20</span>
          <span class="day">21</span><span class="day">22</span><span class="day">23</span><span class="day">24</span><span class="day">25</span><span class="day today">26</span><span class="day active">27</span>
        </div>
      </div>
    </div>
    <div class="craft-note">{note_text}</div>
  </div>"""

    tbl_l = f"""<table><thead><tr><th>Metric</th><th>Paper and Ink v1.1</th><th>Top 50 Median</th></tr></thead><tbody>
      <tr><td>Obsidian Core Tokens</td><td>{stats['core_hit']} / 52 (was 1)</td><td>Varies</td></tr>
      <tr><td>Theme Size / !important</td><td>{stats['kb']:.1f} KB / {stats['important']}</td><td>121.1 KB / 24</td></tr>
      <tr><td>Style Settings Controls</td><td>{stats['ss_controls']} curated</td><td>67</td></tr>
    </tbody></table>"""
    tbl_d = f"""<table><thead><tr><th>Preset</th><th>Normal Ratio</th><th>Muted / Ink Min</th></tr></thead><tbody>
      <tr><td>Paper Dark</td><td>{p_dark['normal']:.2f} : 1</td><td>{p_dark['muted']:.2f} / {p_dark['min_ink']:.2f}</td></tr>
      <tr><td>Vellum Dark</td><td>{v_dark['normal']:.2f} : 1</td><td>{v_dark['muted']:.2f} / {v_dark['min_ink']:.2f}</td></tr>
      <tr><td>Ink Dark</td><td>{i_dark['normal']:.2f} : 1</td><td>{i_dark['muted']:.2f} / {i_dark['min_ink']:.2f}</td></tr>
    </tbody></table>"""

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><style>{css}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; padding: 0; width: 1280px; height: 800px; overflow: hidden; font-family: var(--pi-font-sans); }}
.canvas {{ display: grid; grid-template-columns: 1fr 1fr; width: 1280px; height: 800px; }}
.col {{ padding: 15px 24px 14px; background: var(--background-primary); color: var(--text-normal); display: flex; flex-direction: column; gap: 7px; overflow: hidden; }}
.col.dark {{ border-left: 1px solid var(--divider-color); }}
.markdown-rendered h3.sec-h {{ font-size: 9.8px; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; color: var(--text-accent); border-bottom: 1px solid var(--divider-color); padding-bottom: 3px; margin: 2px 0 0; line-height: 1.2; }}
.top-row {{ display: flex; align-items: baseline; justify-content: space-between; }}
.markdown-rendered .top-row h1 {{ margin: 0; font-family: var(--pi-font-serif); font-size: 20px; line-height: 1.2; }}
.pill {{ font-size: 9.6px; font-weight: 700; letter-spacing: 0.06em; padding: 2px 8px; border-radius: 999px; background: var(--background-modifier-active-hover); color: var(--text-accent); }}
.task-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 4.5px 10px; list-style: none; padding: 0; margin: 0; font-size: 10.6px; }}
.task-grid li {{ display: flex; align-items: center; gap: 6px; white-space: nowrap; overflow: hidden; }}
.task-grid code {{ font-size: 9.2px; padding: 1px 3px; }}
.callout-stack {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }}
.markdown-rendered .callout-demo {{ margin: 0; padding: 8px 10px; font-size: 10.2px; }}
.markdown-rendered .co-rule {{ border-inline-start: 3px solid rgb(var(--callout-color)); border-radius: 0 var(--callout-radius) var(--callout-radius) 0; background: linear-gradient(90deg, rgba(var(--callout-color), 0.10), transparent 88%); box-shadow: none; }}
.markdown-rendered .co-outline {{ background: var(--pi-card-bg); box-shadow: var(--pi-top-highlight), inset 0 0 0 1px rgba(var(--callout-color), 0.34); }}
.list-cards > ul {{ margin: 0; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }}
.list-cards > ul > li {{ padding: 9px 11px; gap: 3px; font-size: 10.3px; }}
.card-t {{ font-weight: 700; font-size: 11.2px; color: var(--text-normal); }}
.card-s {{ color: var(--text-muted); font-size: 9.8px; }}
.plugin-row {{ display: grid; grid-template-columns: 1.4fr 1fr; gap: 10px; }}
.kanban-plugin__board {{ padding: 6px; display: grid; grid-template-columns: 1fr 1fr; gap: 7px; box-shadow: inset 0 0 0 1px var(--divider-color); }}
.kanban-plugin__lane {{ padding: 6px; display: flex; flex-direction: column; gap: 4px; }}
.lane-h {{ font-size: 9.8px; font-weight: 700; color: var(--text-muted); }}
.kanban-plugin__item-content-wrapper {{ padding: 4px 7px; font-size: 10px; }}
.cal-box {{ background: var(--background-secondary); border-radius: var(--radius-l); padding: 7px 9px; box-shadow: inset 0 0 0 1px var(--divider-color); }}
.cal-title {{ font-size: 9.8px; font-weight: 700; color: var(--text-muted); margin-bottom: 4px; text-align: center; }}
.cal-days {{ display: grid; grid-template-columns: repeat(7, 1fr); gap: 2px; text-align: center; font-size: 9.6px; }}
.cal-days .day {{ padding: 2px 0; color: var(--text-normal); }}
.tbl-wrap table {{ width: 100%; margin: 0; font-size: 10.2px; }}
.tbl-wrap thead th {{ font-size: 9px; padding: 4px 9px; }}
.tbl-wrap td {{ padding: 4px 9px; }}
.craft-note {{ margin-top: auto; padding: 8px 12px; background: color-mix(in srgb, var(--background-primary-alt) 72%, transparent); border-inline-start: 2.5px solid var(--interactive-accent); border-radius: 0 var(--radius-m) var(--radius-m) 0; font-size: 10.3px; line-height: 1.5; color: var(--text-normal); }}
</style></head>
<body><div class="canvas">
{col_html("light", "Components Showcase", "LIGHT · PAPER", tbl_l, "<strong>Editorial Craft:</strong> Serif headings (<code>Charter</code> / <code>Noto Serif</code>) paired with clean sans prose, <code>tabular-nums</code>, cotton fiber grain, and optional <code>pi-checkbox-ink</code> outline mode.")}
{col_html("dark", "Dark Mode Parity", "DARK · PAPER", tbl_d, "<strong>Dark Lamp Comfort:</strong> Layered warm charcoal surfaces with a whisper-soft radial glow and 80 muted preset pigments keep night sessions calm and legible — zero harsh neon.")}
</div></body></html>"""


def build_overlays_html(css: str) -> str:
    def pane(mode: str, badge: str) -> str:
        return f"""
  <div class="ov-pane pi-paper-surface theme-{mode} pi-scheme-paper pi-drop-cap markdown-rendered">
    <div class="ov-hdr"><span class="ov-title">Editorial Prose &amp; Glass Overlays</span><span class="pill">{badge}</span></div>
    <p>Typography shapes attention before a single sentence is consciously judged. Warm archival cotton, calibrated shadows, and <mark>quiet highlighter ink</mark> turn long notes into finished essays.<sup class="footnote-ref"><a href="#fn1">1</a></sup></p>
    <blockquote><p>Less box noise, more spatial depth — let surface warmth and serif contrast carry the hierarchy naturally.</p></blockquote>
    <hr>
    <pre><code><span class="token comment">// Full harmonious syntax palette per preset</span>
<span class="token keyword">export function</span> <span class="token function">readNote</span>(path<span class="token operator">:</span> <span class="token property">string</span>) {{
  <span class="token keyword">const</span> mode <span class="token operator">=</span> <span class="token string">"archival-paper"</span>;
  <span class="token keyword">return</span> {{ mode, contrast<span class="token operator">:</span> <span class="token number">16.0</span>, clean<span class="token operator">:</span> <span class="token boolean">true</span> }};
}}</code></pre>
    <div class="prompt-wrap">
      <div class="prompt">
        <div class="prompt-input">⌘ Quick Switcher · paper…</div>
        <div class="prompt-list">
          <div class="suggestion-item is-selected"><span>Design Systems &amp; Archival Paper</span><span class="s-meta">01 Essays</span></div>
          <div class="suggestion-item"><span>Reading Ledger 2026</span><span class="s-meta">02 Atlas</span></div>
          <div class="suggestion-item"><span>Style Guide · Editorial Notes</span><span class="s-meta">01 Essays</span></div>
        </div>
      </div>
    </div>
    <div class="footnotes"><ol><li>Rendered directly from <code>theme.css</code> with frosted <code>backdrop-filter: blur(18px)</code> and zero <code>!important</code>.</li></ol></div>
  </div>"""
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><style>{css}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; padding: 0; width: 1280px; height: 720px; overflow: hidden; font-family: var(--pi-font-sans); }}
.wrap {{ display: grid; grid-template-columns: 1fr 1fr; width: 1280px; height: 720px; }}
.ov-pane {{ padding: 26px 34px 20px; display: flex; flex-direction: column; gap: 11px; color: var(--text-normal); position: relative; overflow: hidden; }}
.ov-pane + .ov-pane {{ border-left: 1px solid var(--divider-color); }}
.ov-hdr {{ display: flex; align-items: baseline; justify-content: space-between; border-bottom: 1px solid var(--divider-color); padding-bottom: 8px; }}
.ov-title {{ font-family: var(--pi-font-serif); font-size: 21px; font-weight: 700; letter-spacing: -0.02em; }}
.pill {{ font-size: 9.6px; font-weight: 700; letter-spacing: 0.06em; padding: 2px 8px; border-radius: 999px; background: var(--background-modifier-active-hover); color: var(--text-accent); }}
.ov-pane p {{ margin: 0; font-size: 13px; line-height: 1.66; }}
.ov-pane blockquote {{ margin: 2px 0; }}
.ov-pane blockquote p {{ font-size: 12.2px; }}
.ov-pane hr {{ margin: 6px auto; }}
.ov-pane pre {{ margin: 0; font-size: 11.4px; }}
.prompt-wrap {{ position: relative; padding: 14px 16px; border-radius: var(--radius-l); background: radial-gradient(circle at 20% 20%, color-mix(in srgb, var(--interactive-accent) 22%, transparent), transparent 62%), radial-gradient(circle at 82% 76%, color-mix(in srgb, var(--color-blue) 18%, transparent), transparent 60%); }}
.prompt {{ width: 100%; padding: 8px 10px 10px; }}
.prompt-input {{ font-size: 13px; color: var(--text-normal); padding: 7px 9px 9px; margin-bottom: 6px; font-weight: 500; }}
.prompt-list {{ display: flex; flex-direction: column; gap: 3px; }}
.suggestion-item {{ display: flex; justify-content: space-between; align-items: center; padding: 6.5px 10px; font-size: 12px; color: var(--text-normal); }}
.s-meta {{ font-size: 10px; color: var(--text-faint); }}
.ov-pane .footnotes {{ margin-top: auto; padding-top: 8px; font-size: 10.6px; }}
.ov-pane .footnotes ol {{ margin: 0; padding-left: 18px; }}
</style></head>
<body class="pi-drop-cap"><div class="wrap">
{pane("light", "LIGHT · PAPER")}
{pane("dark", "DARK · PAPER")}
</div></body></html>"""


def render_all(stats: dict) -> None:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    css = CSS_PATH.read_text(encoding="utf-8")
    jobs = [
        ("screenshot.png", 1280, 720, build_screenshot_html(css, stats), ROOT / "screenshot.png"),
        ("docs/presets-gallery.png", 1280, 760, build_presets_html(css), DOCS_DIR / "presets-gallery.png"),
        ("docs/components-showcase.png", 1280, 800, build_components_html(css, stats), DOCS_DIR / "components-showcase.png"),
        ("docs/overlays-and-editorial.png", 1280, 720, build_overlays_html(css), DOCS_DIR / "overlays-and-editorial.png"),
    ]
    print("\n=== RENDERING 4 SHOWCASE PNGS ===")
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
