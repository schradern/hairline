"""What a figure shows and says, for tests that read it as a reader would."""

import warnings

from matplotlib.text import Text


def drawn_texts(figure) -> list[str]:
    figure.figure.canvas.draw()
    return [text.get_text() for text in figure.figure.findobj(Text) if text.get_visible() and text.get_text()]


def caught(call) -> tuple[object, list[str]]:
    """The call's result and hairline's own warnings."""
    with warnings.catch_warnings(record=True) as record:
        warnings.simplefilter("always")
        result = call()
    return result, [str(item.message) for item in record if str(item.message).startswith("hairline")]
