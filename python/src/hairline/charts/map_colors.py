"""Colours of a map: the land, tinted in an active brand's colour, areas laid over it as opaque tints, and what
`colors=` means for a map with and without groups. Mirrored in R's map_colors.R."""

from __future__ import annotations

from collections.abc import Mapping

from matplotlib.colors import is_color_like

from hairline.marks import lone_color, single_color
from hairline.palettes import default_ramp, ramp
from hairline.settings import current_settings
from hairline.tokens import load_tokens


def laid_over(color: str, ground: str, share: float) -> str:
    """`color` at `share` over `ground`, as one opaque colour."""
    channels = [round(int(color[index:index + 2], 16) * share + int(ground[index:index + 2], 16) * (1 - share))
                for index in (1, 3, 5)]
    return "#" + "".join(f"{channel:02x}" for channel in channels)


def land_color() -> str:
    """The neutral band; under a brand a light tint of its first colour, unless the brand file sets `band` itself."""
    settings, tokens = current_settings(), load_tokens()
    band = settings.neutral["band"]
    if settings.brand_name is None or band not in (tokens["neutral"]["band"], tokens["neutral_dark"]["band"]):
        return band
    return laid_over(lone_color(settings), settings.neutral["surface"], tokens["map"]["land_share"])


def area_tint(color: str) -> str:
    """The colour laid over the land at `map.area_share`, as one opaque colour: the area and its legend square
    match, and neighbouring areas never mix."""
    return laid_over(color, land_color(), load_tokens()["map"]["area_share"])


def map_colors(colors: Mapping[str, str] | str | None, has_groups: bool,
               has_times: bool) -> tuple[str, Mapping[str, str] | str | None, str]:
    """The colour of routes, circles and coverage, the groups' colours, and the driving times' ramp. One colour
    ("#0b3d6e") is for the first, a mapping for the groups, a ramp's name for groups or driving times."""
    if colors is None or isinstance(colors, Mapping):
        return lone_color(), colors, default_ramp()
    if is_color_like(colors) or not (has_groups or has_times):
        return single_color(colors, "map"), None, default_ramp()
    return lone_color(), colors, colors if has_times else default_ramp()


def distance_shades(ramp_name: str, count: int) -> list[str]:
    """`count` steps of a ramp's lighter half, light to dark, thinned so that names stay readable on the darkest (the
    dark half would thin to grey)."""
    surface, share = current_settings().neutral["surface"], load_tokens()["map"]["shade_share"]
    return [laid_over(color, surface, share) for color in ramp(ramp_name, 2 * count + 1)[1:count + 1]]


def quiet_color(is_on_colour: bool) -> str:
    """Colour of what steps back (distances, towns for orientation): grey, which reads on bare land only."""
    neutral = current_settings().neutral
    return neutral["ink"] if is_on_colour else neutral["muted"]
