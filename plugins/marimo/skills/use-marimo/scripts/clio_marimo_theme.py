#!/usr/bin/env python3
"""Materialize CLIO's published host theme tokens as a marimo XDG config directory.

Reads ``CLIO_THEME_FILE`` (written by CLIO's host theme store) and writes
``<out_dir>/marimo/clio-theme.css`` plus ``<out_dir>/marimo/marimo.toml`` with
``[display] theme = "system"`` and ``custom_css``. Prints ``<out_dir>`` on stdout
for ``XDG_CONFIG_HOME`` on ``marimo edit``, ``marimo run``, and ``marimo export``.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any

_FALLBACK_FONTS: dict[str, str] = {
    "typeface-ui": "'IBM Plex Sans', system-ui, -apple-system, 'Segoe UI', sans-serif",
    "typeface-heading": "'Literata Variable', 'Literata', 'Iowan Old Style', Georgia, serif",
    "typeface-mono": "'IBM Plex Mono', ui-monospace, 'SFMono-Regular', Menlo, monospace",
}

_FALLBACK_LIGHT: dict[str, str] = {
    "background": "#f3efe6",
    "foreground": "#2b2a26",
    "card": "#fbf8f1",
    "card-foreground": "#2b2a26",
    "popover": "#fffdf8",
    "popover-foreground": "#2b2a26",
    "secondary": "#ede7da",
    "secondary-foreground": "#2b2a26",
    "muted": "#ede7da",
    "muted-foreground": "#675f53",
    "accent": "#dcebe7",
    "accent-foreground": "#1f4f4b",
    "border": "#ddd6c8",
    "input": "#c9c0ae",
    "ring": "#2f6f6a",
    "link": "#2f6f6a",
    "primary": "#2f6f6a",
    "primary-foreground": "#fbf8f1",
    "action": "#9a4a12",
    "destructive": "#b3261e",
    "destructive-foreground": "#fbf8f1",
    "success": "#2f6f6a",
    "success-foreground": "#fbf8f1",
    "warning": "#8a5d10",
    "warning-foreground": "#6e4e12",
    "chart-1": "#2f6f6a",
    "chart-2": "#b07a1e",
    "chart-3": "#a8472f",
    "chart-4": "#4f6d8f",
    "chart-5": "#847c6d",
    "syntax-background": "#ede7da",
    "syntax-token-comment": "#6b655a",
}

_FALLBACK_DARK: dict[str, str] = {
    "background": "#1e1c19",
    "foreground": "#ece6da",
    "card": "#26231f",
    "card-foreground": "#ece6da",
    "popover": "#2f2c26",
    "popover-foreground": "#ece6da",
    "secondary": "#2a2823",
    "secondary-foreground": "#ece6da",
    "muted": "#2a2823",
    "muted-foreground": "#9c9588",
    "accent": "#21403d",
    "accent-foreground": "#9fd3cb",
    "border": "#3a3630",
    "input": "#4a453d",
    "ring": "#5fa8a0",
    "link": "#74b8b0",
    "primary": "#5fa8a0",
    "primary-foreground": "#16211f",
    "action": "#e8a05f",
    "destructive": "#e5675c",
    "destructive-foreground": "#1e1c19",
    "success": "#5fa8a0",
    "success-foreground": "#16211f",
    "warning": "#e8c27a",
    "warning-foreground": "#1e1c19",
    "chart-1": "#5fa8a0",
    "chart-2": "#e8c27a",
    "chart-3": "#e8a595",
    "chart-4": "#8db4da",
    "chart-5": "#b3ac9f",
    "syntax-background": "#2a2823",
    "syntax-token-comment": "#9c9588",
}

_SAFE_CSS_VALUE = re.compile(r"^[#(),.%+\-/:\w\s'\"]+$")


def _clean(value: Any, default: str) -> str:
    if isinstance(value, str):
        stripped = value.strip()
        if stripped and len(stripped) <= 320 and _SAFE_CSS_VALUE.match(stripped):
            return stripped
    return default


def _load_snapshot(theme_file: str) -> dict[str, Any]:
    if theme_file:
        try:
            loaded = json.loads(Path(theme_file).read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                return loaded
        except (OSError, ValueError):
            pass
    return {}


def _variant_tokens(
    snapshot: dict[str, Any], side: str, fallback: dict[str, str]
) -> dict[str, str]:
    variants = snapshot.get("variants")
    if isinstance(variants, dict) and isinstance(variants.get(side), dict):
        raw = variants[side].get("tokens")
        if isinstance(raw, dict) and raw:
            return {k: _clean(raw.get(k), v) for k, v in {**fallback, **raw}.items()}
    if snapshot.get("color_scheme") == side and isinstance(snapshot.get("tokens"), dict):
        raw = snapshot["tokens"]
        return {k: _clean(raw.get(k), v) for k, v in {**fallback, **raw}.items()}
    return dict(fallback)


def _pair(
    light: dict[str, str], dark: dict[str, str], key: str, fallback_key: str | None = None
) -> str:
    lk = (
        light.get(key)
        or (light.get(fallback_key) if fallback_key else None)
        or _FALLBACK_LIGHT[key]
    )
    dk = dark.get(key) or (dark.get(fallback_key) if fallback_key else None) or _FALLBACK_DARK[key]
    return f"light-dark({lk}, {dk})"


def build_css(snapshot: dict[str, Any]) -> str:
    """Build marimo custom CSS mapping CLIO's light/dark tokens and font stacks."""
    light = _variant_tokens(snapshot, "light", _FALLBACK_LIGHT)
    dark = _variant_tokens(snapshot, "dark", _FALLBACK_DARK)
    raw_fonts = snapshot.get("fonts") if isinstance(snapshot.get("fonts"), dict) else {}
    raw_len = snapshot.get("length") if isinstance(snapshot.get("length"), dict) else {}

    ui_font = _clean(raw_fonts.get("typeface-ui"), _FALLBACK_FONTS["typeface-ui"])
    heading_font = _clean(raw_fonts.get("typeface-heading"), _FALLBACK_FONTS["typeface-heading"])
    mono_font = _clean(raw_fonts.get("typeface-mono"), _FALLBACK_FONTS["typeface-mono"])
    radius = _clean(raw_len.get("radius"), "0.5rem")

    color_vars = [
        f"  --background: {_pair(light, dark, 'background')};",
        f"  --foreground: {_pair(light, dark, 'foreground')};",
        f"  --muted: {_pair(light, dark, 'muted')};",
        f"  --muted-foreground: {_pair(light, dark, 'muted-foreground')};",
        f"  --popover: {_pair(light, dark, 'popover')};",
        f"  --popover-foreground: {_pair(light, dark, 'popover-foreground')};",
        f"  --card: {_pair(light, dark, 'card')};",
        f"  --card-foreground: {_pair(light, dark, 'card-foreground')};",
        f"  --border: {_pair(light, dark, 'border')};",
        f"  --input: {_pair(light, dark, 'input')};",
        f"  --primary: {_pair(light, dark, 'primary')};",
        f"  --primary-foreground: {_pair(light, dark, 'primary-foreground')};",
        f"  --secondary: {_pair(light, dark, 'secondary')};",
        f"  --secondary-foreground: {_pair(light, dark, 'secondary-foreground')};",
        f"  --accent: {_pair(light, dark, 'accent')};",
        f"  --accent-foreground: {_pair(light, dark, 'accent-foreground')};",
        f"  --ring: {_pair(light, dark, 'ring')};",
        f"  --brand: {_pair(light, dark, 'primary')};",
        f"  --brand-hover: {_pair(light, dark, 'link')};",
        f"  --brand-foreground: {_pair(light, dark, 'primary-foreground')};",
        f"  --link: {_pair(light, dark, 'link')};",
        f"  --link-visited: {_pair(light, dark, 'accent-foreground')};",
        f"  --destructive: {_pair(light, dark, 'destructive')};",
        f"  --destructive-hover: {_pair(light, dark, 'destructive')};",
        f"  --destructive-border: {_pair(light, dark, 'destructive')};",
        f"  --destructive-foreground: {_pair(light, dark, 'primary-foreground')};",
        f"  --error: {_pair(light, dark, 'destructive')};",
        f"  --error-foreground: {_pair(light, dark, 'primary-foreground')};",
        f"  --success: {_pair(light, dark, 'success')};",
        f"  --success-hover: {_pair(light, dark, 'success')};",
        f"  --success-border: {_pair(light, dark, 'success')};",
        f"  --success-foreground: {_pair(light, dark, 'primary-foreground')};",
        f"  --action: {_pair(light, dark, 'warning')};",
        f"  --action-hover: {_pair(light, dark, 'warning')};",
        f"  --action-border: {_pair(light, dark, 'action')};",
        f"  --action-foreground: {_pair(light, dark, 'warning-foreground')};",
        f"  --cm-background: {_pair(light, dark, 'syntax-background', 'muted')};",
        f"  --cm-comment: {_pair(light, dark, 'syntax-token-comment', 'muted-foreground')};",
    ]
    for idx in range(1, 6):
        key = f"chart-{idx}"
        if key in light or key in dark:
            color_vars.append(f"  --clio-{key}: {_pair(light, dark, key, 'primary')};")
    for idx in range(1, 13):
        key = f"category-{idx}"
        if key in light or key in dark:
            lval = light.get(key) or light.get("primary", "#2f6f6a")
            dval = dark.get(key) or dark.get("primary", "#5fa8a0")
            color_vars.append(f"  --clio-{key}: light-dark({lval}, {dval});")

    body_vars = "\n".join(color_vars)
    return (
        "/* Generated from CLIO_THEME_FILE for marimo. */\n"
        ":root,\n"
        ".marimo {\n"
        f"  --marimo-text-font: {ui_font};\n"
        f"  --marimo-heading-font: {heading_font};\n"
        f"  --marimo-monospace-font: {mono_font};\n"
        f"  --text-font: var(--marimo-text-font);\n"
        f"  --heading-font: var(--marimo-heading-font);\n"
        f"  --monospace-font: var(--marimo-monospace-font);\n"
        f"  --radius: {radius};\n"
        "}\n\n"
        ":root,\n"
        ".marimo,\n"
        ".dark,\n"
        ".marimo:not(.light):is(.dark *),\n"
        ":is(.marimo, :root) * {\n"
        f"{body_vars}\n"
        "}\n\n"
        "body,\n"
        ".marimo {\n"
        "  background-color: var(--background);\n"
        "  color: var(--foreground);\n"
        "  font-family: var(--marimo-text-font);\n"
        "}\n"
    )


def _hex_rgb(color: str) -> tuple[int, int, int] | None:
    raw = color.strip()
    if not raw.startswith("#"):
        return None
    digits = raw[1:]
    if len(digits) == 3 and all(c in "0123456789abcdefABCDEF" for c in digits):
        digits = "".join(c * 2 for c in digits)
    if len(digits) == 6 and all(c in "0123456789abcdefABCDEF" for c in digits):
        return int(digits[0:2], 16), int(digits[2:4], 16), int(digits[4:6], 16)
    return None


def _midtone_rgba(light_hex: str, dark_hex: str, alpha: float) -> str:
    l_rgb = _hex_rgb(light_hex) or (103, 95, 83)
    d_rgb = _hex_rgb(dark_hex) or (156, 149, 136)
    r = round((l_rgb[0] + d_rgb[0]) / 2)
    g = round((l_rgb[1] + d_rgb[1]) / 2)
    b = round((l_rgb[2] + d_rgb[2]) / 2)
    return f"rgba({r}, {g}, {b}, {alpha:.2f})"


def build_altair_theme_config(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Build a Vega-Lite / Altair config aligned with CLIO's light and dark tokens."""
    light = _variant_tokens(snapshot, "light", _FALLBACK_LIGHT)
    dark = _variant_tokens(snapshot, "dark", _FALLBACK_DARK)
    scheme = "light" if snapshot.get("color_scheme") == "light" else "dark"
    active = light if scheme == "light" else dark
    raw_fonts = snapshot.get("fonts") if isinstance(snapshot.get("fonts"), dict) else {}

    ui_font = _clean(raw_fonts.get("typeface-ui"), _FALLBACK_FONTS["typeface-ui"])
    heading_font = _clean(raw_fonts.get("typeface-heading"), _FALLBACK_FONTS["typeface-heading"])

    l_muted = light.get("muted-foreground", _FALLBACK_LIGHT["muted-foreground"])
    d_muted = dark.get("muted-foreground", _FALLBACK_DARK["muted-foreground"])
    grid_color = _midtone_rgba(l_muted, d_muted, 0.40)
    rule_color = _midtone_rgba(l_muted, d_muted, 0.56)
    frame_color = _midtone_rgba(l_muted, d_muted, 0.36)

    palette: list[str] = []
    for idx in range(1, 13):
        val = active.get(f"category-{idx}")
        if val and val not in palette:
            palette.append(val)
    for idx in range(1, 6):
        val = active.get(f"chart-{idx}")
        if val and val not in palette:
            palette.append(val)

    config: dict[str, Any] = {
        "background": "transparent",
        "font": ui_font,
        "view": {
            "fill": "transparent",
            "stroke": frame_color,
        },
        "title": {
            "font": heading_font,
        },
        "axis": {
            "labelFont": ui_font,
            "titleFont": ui_font,
            "gridColor": grid_color,
            "domainColor": rule_color,
            "tickColor": rule_color,
            "gridOpacity": {
                "condition": {"test": "datum.label !== ''", "value": 1},
                "value": 0,
            },
        },
        "axisQuantitative": {
            "tickCount": 5,
        },
        "legend": {
            "labelFont": ui_font,
            "titleFont": ui_font,
            "symbolOpacity": 1,
            "symbolStrokeWidth": 2.5,
            "symbolSize": 96,
        },
    }
    if palette:
        config["range"] = {"category": palette}
    return config


def _build_altair_bootstrap_module(fallback_snapshot_path: Path) -> str:
    """Build the marimo kernel lifespan hook that enables CLIO's Altair theme."""
    theme_script = Path(__file__).resolve().as_posix()
    snapshot_posix = fallback_snapshot_path.resolve().as_posix()
    return f'''"""Auto-registered marimo kernel lifespan hook for CLIO's Altair chart theme."""

from __future__ import annotations

import contextlib
import importlib.util
import os
import sys
from typing import Any

_THEME_SCRIPT = {theme_script!r}
_FALLBACK_SNAPSHOT = {snapshot_posix!r}


def _load_theme_helper() -> Any:
    spec = importlib.util.spec_from_file_location("_clio_marimo_theme_helper", _THEME_SCRIPT)
    if spec is None or spec.loader is None:
        return None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["_clio_marimo_theme_helper"] = mod
    spec.loader.exec_module(mod)
    return mod


def _clio_altair_config() -> dict[str, Any]:
    helper = _load_theme_helper()
    if helper is None:
        return {{"background": "transparent"}}
    theme_file = os.environ.get("CLIO_THEME_FILE") or _FALLBACK_SNAPSHOT
    snapshot = helper._load_snapshot(theme_file) or helper._load_snapshot(_FALLBACK_SNAPSHOT)
    return {{"config": helper.build_altair_theme_config(snapshot)}}


def _configure_altair(alt: Any) -> None:
    try:
        if hasattr(alt, "theme") and hasattr(alt.theme, "register"):
            alt.theme.register("clio", enable=True)(_clio_altair_config)
        elif hasattr(alt, "themes"):
            alt.themes.register("clio", _clio_altair_config)
            alt.themes.enable("clio")
    except Exception:
        return


def install() -> None:
    alt = sys.modules.get("altair")
    if alt is not None:
        _configure_altair(alt)
        return
    try:
        import altair as imported_alt  # noqa: PLC0415
    except ImportError:
        return
    _configure_altair(imported_alt)


@contextlib.asynccontextmanager
async def lifespan(_app: Any):
    install()
    yield
'''


def write_xdg_marimo_config(out_dir: Path, snapshot: dict[str, Any]) -> Path:
    """Write ``marimo/clio-theme.css``, Altair hook, and ``marimo/marimo.toml`` under ``out_dir``."""
    marimo_dir = out_dir / "marimo"
    marimo_dir.mkdir(parents=True, exist_ok=True)
    snapshot_path = (marimo_dir / "theme-snapshot.json").resolve()
    snapshot_path.write_text(json.dumps(snapshot), encoding="utf-8", newline="\n")

    py_dir = (marimo_dir / "python").resolve()
    dist_info = py_dir / "clio_marimo_altair-0.1.0.dist-info"
    dist_info.mkdir(parents=True, exist_ok=True)
    (py_dir / "clio_marimo_altair.py").write_text(
        _build_altair_bootstrap_module(snapshot_path),
        encoding="utf-8",
        newline="\n",
    )
    (dist_info / "METADATA").write_text(
        "Metadata-Version: 2.1\nName: clio-marimo-altair\nVersion: 0.1.0\n",
        encoding="utf-8",
        newline="\n",
    )
    (dist_info / "entry_points.txt").write_text(
        "[marimo.kernel.lifespan]\nclio = clio_marimo_altair:lifespan\n",
        encoding="utf-8",
        newline="\n",
    )

    css_path = (marimo_dir / "clio-theme.css").resolve()
    css_path.write_text(build_css(snapshot), encoding="utf-8", newline="\n")
    css_posix = css_path.as_posix()
    py_posix = py_dir.as_posix()
    toml_text = (
        "# Generated from CLIO_THEME_FILE so marimo matches CLIO's theme.\n"
        "[display]\n"
        'theme = "system"\n'
        f'custom_css = ["{css_posix}"]\n\n'
        "[runtime]\n"
        f'pythonpath = ["{py_posix}"]\n'
    )
    (marimo_dir / "marimo.toml").write_text(toml_text, encoding="utf-8", newline="\n")
    return out_dir.resolve()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--theme-file",
        default=os.environ.get("CLIO_THEME_FILE", ""),
        help="Path to CLIO's published theme JSON (defaults to $CLIO_THEME_FILE).",
    )
    parser.add_argument(
        "--out-dir",
        default="",
        help="XDG_CONFIG_HOME directory to populate (defaults to <tempdir>/clio-marimo-xdg).",
    )
    args = parser.parse_args()
    target = Path(args.out_dir) if args.out_dir else Path(tempfile.gettempdir()) / "clio-marimo-xdg"
    snapshot = _load_snapshot(args.theme_file)
    resolved = write_xdg_marimo_config(target, snapshot)
    print(str(resolved))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
