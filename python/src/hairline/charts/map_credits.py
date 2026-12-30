"""Credits of a map's sources: what the data states about itself, what the user names with `credit=`, and a warning
for supplied boundaries, lines or areas that nobody credits. Mirrored in R's map_credits.R."""

from __future__ import annotations

import warnings
from collections.abc import Sequence

from hairline.charts.common import with_caption
from hairline.numbers import listed, word

# OpenStreetMap asks for its name and, where a link is not possible (print, PDF), this page written out.
OSM, OSM_NAME, OSM_PAGE = "osm", "openstreetmap", "openstreetmap.org/copyright"


def stated_credit(collection: dict) -> str | None:
    """The attribution a GeoJSON carries, at its top or in its metadata (as openrouteservice writes it)."""
    metadata = collection.get("metadata")
    given = collection.get("attribution") or (metadata.get("attribution") if isinstance(metadata, dict) else None)
    return str(given) if given else None


def credit_text(credit: str) -> str:
    """A credit as a sentence; 'osm' is OpenStreetMap's, and any text naming OpenStreetMap gets its licence page."""
    text = word("map_osm") if credit.lower() == OSM else credit.strip()
    if OSM_NAME in text.lower() and OSM_PAGE not in text.lower():
        text = f"{text.rstrip('.')} ({OSM_PAGE})"
    return text if text.endswith(".") else f"{text}."


def credit_parts(layers: dict[str, dict | None],
                 credit: str | Sequence[str] | bool | None) -> tuple[list[str], list[str]]:
    """The credits of the supplied `layers` (GeoJSON or None), and those without one."""
    if credit is True:
        raise ValueError("hairline: map: credit names the source ('osm' or any text), or is False when none is due")
    named = [] if credit is None or credit is False else [credit] if isinstance(credit, str) else list(credit)
    stated = {layer: stated_credit(collection) for layer, collection in layers.items()
              if collection is not None}
    texts = [credit_text(text) for text in [*named, *filter(None, stated.values())]]
    uncredited = [layer for layer, text in stated.items() if text is None] if credit is None else []
    return list(dict.fromkeys(texts)), uncredited


def attributed(caption: str | None, spec: dict) -> str | None:
    """The caption with hairline's notes and every credit it does not hold yet; warns about sources without one."""
    given = (caption or "").lower()
    if spec["uncredited"] and "\u00a9" not in given and OSM_NAME not in given:
        warnings.warn(f"hairline: map: no source is named for the {listed(spec['uncredited'])}; give credit='osm' for "
                      "data from OpenStreetMap (also by way of a routing engine), credit='...' for another source, or "
                      "credit=False when none is due", stacklevel=3)
    source = spec["attribution"]
    credits = [text for text in spec["credits"] if text.rstrip(".").lower() not in given]
    return with_caption(caption, *spec["notes"], word("map_attribution", None, source=source) if source else None,
                        *credits)
