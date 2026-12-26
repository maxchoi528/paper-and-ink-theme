<div align="center">

# Paper and Ink

**An archival editorial theme for Obsidian.**  
Warm cotton paper, calm charcoal depth, 5 master-calibrated dual-mode presets, and print-grade typography.

[![Version](https://img.shields.io/badge/version-1.2.0-a84a2d?style=flat-square)](https://github.com/maxchoi528/paper-and-ink-theme/releases/tag/1.2.0)
[![Obsidian](https://img.shields.io/badge/Obsidian-1.5%2B-3a352f?style=flat-square)](https://obsidian.md/)
[![Modes](https://img.shields.io/badge/modes-Light%20%26%20Dark-3d6b4e?style=flat-square)](#color-presets)
[![Style Settings](https://img.shields.io/badge/Style%20Settings-38%20controls-355883?style=flat-square)](#customization)
[![License](https://img.shields.io/badge/license-MIT-574f45?style=flat-square)](LICENSE)

[Preview](#preview) | [Presets](#color-presets) | [Installation](#installation) | [Customization](#customization) | [Checkboxes](#extended-checkboxes) | [Plugins](#plugin-compatibility) | [Accessibility](#accessibility--contrast)

<br>

![Paper and Ink Light and Dark Workspace](screenshot.png)

</div>

---

## Highlights

- **Archival Book × Modern Depth** — Whisper-fine cotton fiber grain on light pages, subtle warm desk-lamp radial glow in dark mode, 4-layer ambient shadows, inner top hairlines, and frosted-glass overlays for modals, menus, and the command palette.
- **Full Obsidian Core Coverage** — Implements all **52/52** core design tokens (`--color-base-00..100`, shadows, dividers, tabs, syntax colors, rules, and Bases) so settings dialogs, Quick Switcher, and sidebars match seamlessly.
- **5 Bespoke Dual-Mode Presets** — `Paper`, `Vellum`, `Sage`, `Slate`, and `Ink`, each with its own **8 low-saturation ink pigments** (80 unique colors total) and matching code syntax palette.
- **Print-Grade Typography** — Cross-platform serif headings (`Charter` / `Source Serif 4` / `Noto Serif` / `Georgia`) paired with clean sans prose, optical sizing, ligatures, `text-wrap: balance`, magazine three-line tables, and optional Drop Cap, quote marks, and ornamental rules in Style Settings.
- **Pure, Fast, Zero-Debt CSS** — `63.2 KB`, `0` `!important`, `0` `@import`, `0` external requests inside `theme.css`, and single-source `mask-image` SVG task icons.

| Metric | Paper and Ink v1.1.1 | Notes |
| --- | ---: | --- |
| Core Obsidian Tokens | **52 / 52** | Full `--color-base-00..100`, shadows, tabs, Bases & syntax |
| Unique CSS Variables | **183** | Clean semantic token hierarchy |
| Theme Size | **63.2 KB** | Offline-pure CSS, zero external fonts or images |
| `!important` Debt | **0** | Predictable overrides & easy snippet customization |
| Style Settings Controls | **38** | Grouped across 7 collapsible sections |
| Task Checkbox States | **15** | Enamel-stamp badges or monochrome ink outline mode |

---

## Preview

### Editorial Prose, Syntax Highlighting & Frosted Glass Overlays

Drop caps, quiet highlighter ink, clean flat-tint left rules, multi-token syntax highlighting, and restrained `backdrop-filter: blur(18px)` Quick Switcher overlays. Ambient dark-mode desk lamp glow, quote flourishes, and fleuron rules are all off by default (opt-in inside Style Settings).

![Paper and Ink Editorial Prose and Glass Overlays](docs/overlays-and-editorial.png)

### Built-In Components & 15 Enamel-Stamp Checkboxes

Single-source `mask-image` checkboxes, 3 callout styles with tinted icons, elevated `cards` grids, magazine three-line striped tables with `tabular-nums`, and cohesive Kanban and Calendar styling.

![Paper and Ink Components Showcase](docs/components-showcase.png)

---

## Color Presets

Switch presets instantly via the **Style Settings** plugin. Every preset includes independent Light and Dark base ramps, 8 mood-calibrated semantic inks, and a matching code syntax theme.

![Paper and Ink 5 Master-Calibrated Presets Gallery](docs/presets-gallery.png)

| Preset | Mood | Light Accent | Dark Accent | Normal Text Contrast (L / D) |
| --- | --- | --- | --- | ---: |
| **Paper** *(default)* | Cotton Archival | Terracotta (`#a84a2d`) | Warm Amber (`#e29666`) | `16.00x` / `13.51x` |
| **Vellum** | Aged Parchment | Wax Burgundy (`#822c3c`) | Antique Brass (`#ddb066`) | `14.43x` / `13.94x` |
| **Sage** | Botanical Washi | Pine Moss (`#2d644c`) | Mist Celadon (`#7cc19e`) | `14.78x` / `12.96x` |
| **Slate** | Architectural Drafting | Blueprint (`#275498`) | Ice Steel (`#7cb0f5`) | `15.45x` / `13.66x` |
| **Ink** | Gallery Rag Print | Prussian (`#1d4d9a`) | Moonlight (`#92b9f9`) | `17.97x` / `15.65x` |

---

## Installation

1. In Obsidian, open **Settings → Appearance → Themes → Manage**.
2. Search for **Paper and Ink**, click **Install and use**.
3. *(Recommended)* Install [**Style Settings**](obsidian://show-plugin?id=obsidian-style-settings) to switch presets, customize accents, typography, atmosphere, callouts, and checkbox styles.

> [!TIP]
> Paper and Ink looks complete right out of the box even **without** Style Settings installed—underlined wikilinks, framed syntax-highlighted code blocks, cotton paper grain, frosted modals, pill tags, magazine three-line tables, 15 custom checkboxes, and focus rings are all enabled by default.

<details>
<summary><strong>Manual Installation</strong></summary>

1. Download `theme.css` and `manifest.json` from the [latest release](https://github.com/maxchoi528/paper-and-ink-theme/releases/latest).
2. Place both files inside `<your-vault>/.obsidian/themes/Paper and Ink/`.
3. Restart Obsidian or reload themes, then select **Paper and Ink** under **Settings → Appearance → Themes**.

</details>

---

## Customization

With **Style Settings** enabled, **38 curated controls** are organized into 7 clean collapsible groups:

| Group | What You Can Tune |
| --- | --- |
| **Color Palette & Accents** | 5 presets, custom accent hex override (light & dark), link underline toggle |
| **Paper Craft & Atmosphere** | Cotton fiber grain, dark-mode desk-lamp glow, frosted-glass overlays |
| **Typography & Editorial Rhythm** | Heading & body font style, heading scale, line width, line height, tinted headings, relaxed CJK spacing, Drop Cap, title accent rule, optional quote marks, optional fleuron rules |
| **Components & Reading Craft** | Callout style (Soft / Left Rule / Outlined), blockquote style, table style (Three-Line / Striped / Wide), checkbox aesthetic (Enamel / Ink Outline), tags, code block frame |
| **Cards & Dataview Grids** | Default column count (`auto`, 2, 3, 4) and corner radius |
| **Workspace Chrome & Focus** | Tab bar style (Paper / Underline), sidebar density, thin scrollbars, Properties card, active-line highlight, folder contrast |
| **Mobile & Accessibility** | 42px mobile touch targets, enhanced `:focus-visible` rings, `tabular-nums`, embed borders, global UI radius |

---

## Helper `cssclasses`

Add any class below to a note's frontmatter `cssclasses` property:

| Class | Effect |
| --- | --- |
| `cards` / `list-cards` | Turns Dataview tables or bullet lists into elevated paper card grids |
| `cards-cols-2` / `cards-cols-3` | Locks card grids to 2 or 3 equal columns |
| `table-wide` / `table-100` | Expands tables across the full note width with `tabular-nums` |

---

## Extended Checkboxes

All 15 task states render crisp inline SVG icons via single-source CSS `mask-image` in both Reading View and Live Preview. Switch between **Enamel Stamp Badges** (default) and **Monochrome Ink Outline** in Style Settings.

| Syntax | Meaning | Syntax | Meaning | Syntax | Meaning |
| --- | --- | --- | --- | --- | --- |
| `- [ ]` | Todo | `- [-]` | Cancelled | `- [I]` | Idea |
| `- [x]` | Done | `- [>]` | Forwarded | `- [b]` | Bookmark |
| `- [!]` | Urgent | `- [<]` | Scheduled | `- [l]` | Location |
| `- [?]` | Question | `- [*]` | Starred | `- [$]` | Finance |
| `- [/]` | In Progress | `- [i]` | Info | `- [S]` | Metric / Savings |

---

## Plugin Compatibility

- **Style Settings** — Full preset, typography, atmosphere, and component controls
- **Dataview** — Styled inline fields and `cards` grid layouts
- **Obsidian Bases** — Matching table headers and card surfaces
- **Kanban** — Elevated cards on subtle tonal lanes
- **Calendar** — Highlighted today and active date badges with `tabular-nums`
- **Excalidraw** — Framed canvas container with soft ambient shadow
- **Canvas & Graph** — Preset-matched node cards, highlight inks, and tag colors

---

## Typography & Multilingual Support

Headings default to a cross-platform serif stack (`Charter`, `Source Serif 4`, `Iowan Old Style`, `Palatino Linotype`, `Noto Serif`, `Sitka Text`, `Constantia`, `Georgia`) paired with clean sans body copy (`Inter`, `Segoe UI Variable Text`, system sans). Full multilingual and CJK font fallbacks are built into `theme.css` behind Western faces, alongside an optional **Relaxed CJK Line Spacing** toggle in Style Settings for dense prose.

---

## Accessibility & Contrast

- **WCAG 2.1 Verified**: Across all 10 preset × mode combinations, normal body text ranges from **`12.96x` to `17.97x`** (AAA), muted text from **`6.78x` to `8.97x`**, accent text from **`5.33x` to `8.80x`**, and all 80 semantic ink pigments exceed **`4.48x`** on backgrounds and **`4.71x`** behind checkbox glyphs.
- **Keyboard & Motion**: High-visibility `:focus-visible` outlines and full `@media (prefers-reduced-motion: reduce)` support.
- **Mobile & Print**: Comfortable `42px` touch targets on `.is-mobile`, horizontal scroll protection for wide tables/code, and a clean print stylesheet that strips chrome and paper grain.

---

## Contributing & License

- Issues, preset suggestions, and pull requests are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).
- Released under the [MIT License](LICENSE).
- Optional support: [Buy Max a coffee on Ko-fi](https://ko-fi.com/hearthcraft).
