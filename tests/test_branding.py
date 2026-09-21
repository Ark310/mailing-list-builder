"""Branding. Contrast is a requirement here, not a preference."""
from __future__ import annotations

import re

from dsml.gui import assets, palette


def luminance(hex_colour: str) -> float:
    def channel(value: float) -> float:
        value /= 255
        return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4

    r, g, b = (int(hex_colour[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast(a: str, b: str) -> float:
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def test_brand_colours_match_the_spec():
    assert palette.BRAND == "#51639e"
    assert palette.BRAND_DEEP == "#3f4f82"


def test_every_palette_colour_is_a_css_hex():
    for name in ("BRAND", "BRAND_DEEP", "HEADER_BG", "BORDER", "SURFACE",
                 "MUTED", "DISABLED_BG", "DISABLED_FG", "NEW_BADGE_BG"):
        assert re.fullmatch(r"#[0-9a-f]{6}", getattr(palette, name)), name


def test_disabled_controls_stay_readable():
    """Measured failure in the sibling project: #eeeeee on #b7bcd6 at 1.62:1,
    on the very buttons that explain what is unavailable."""
    assert contrast(palette.DISABLED_FG, palette.DISABLED_BG) >= 4.5


def test_muted_text_on_the_header_is_readable():
    assert contrast(palette.MUTED, palette.HEADER_BG) >= 4.5


def test_white_on_the_button_colour_is_readable():
    assert contrast("#ffffff", palette.BRAND_DEEP) >= 4.5


def test_the_stylesheet_is_a_non_empty_string_naming_the_brand():
    css = palette.stylesheet()
    assert isinstance(css, str) and palette.BRAND_DEEP in css


def test_palette_does_not_import_qt():
    """It returns a string, so it must be usable with no display attached."""
    import ast
    import inspect

    tree = ast.parse(inspect.getsource(palette))
    imported = {
        node.module or "" for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
    } | {
        alias.name for node in ast.walk(tree)
        if isinstance(node, ast.Import) for alias in node.names
    }
    assert not any(name.startswith("PySide6") for name in imported), imported


def test_the_logo_is_present_and_found():
    assert assets.logo_path() is not None
    assert assets.logo_path().is_file()


def test_a_missing_icon_returns_none_rather_than_raising():
    """The app must run from a fresh checkout before anyone generates it."""
    assert assets.icon_path() is None or assets.icon_path().is_file()
