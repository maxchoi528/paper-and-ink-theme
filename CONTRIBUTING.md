# Contributing to Paper & Ink

Thanks for contributing!

## Principles
- **Zero external requests**: Never add `@import url(https://...)` or remote fonts/images. All icons use inline SVG data URIs.
- **Zero `!important` debt**: Prefer semantic CSS custom properties and Obsidian tokens over `!important` overrides.
- **WCAG AA contrast**: Verify body text >= 4.5:1 and muted UI >= 4.5:1 across all 5 color presets in both Light and Dark modes.
- **Cross-platform typography**: Keep serif, sans, and monospace fallback stacks ordered consistently for crisp rendering across macOS, Windows, and Linux.
- **Local verification**: Run `python3 scripts/audit-and-render.py` before opening a PR.
