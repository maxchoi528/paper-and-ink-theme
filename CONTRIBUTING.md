# Contributing to Paper and Ink

Thanks for contributing!

## Principles
- **Zero external requests**: Never add `@import url(https://...)` or remote fonts/images. All icons use inline SVG data URIs.
- **Zero `!important` debt**: Prefer semantic CSS custom properties and Obsidian tokens over `!important` overrides.
- **WCAG AA contrast**: Verify body text >= 4.5:1 and muted UI >= 4.5:1 across all 5 color presets in both Light and Dark modes.
- **Cross-platform & multilingual typography**: Place Western typefaces ahead of CJK fallbacks so both Latin and multilingual vaults align cleanly across macOS, Windows, and Linux.
- **Local verification**: Run `python3 scripts/audit-and-render.py` before opening a PR.
