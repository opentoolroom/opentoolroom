# SPDX-License-Identifier: Apache-2.0
"""Rules for solid milled parts. Also used when a drawing does not say what type of part it shows."""

from collections.abc import Iterator
from decimal import Decimal
from typing import Any

from ..flags import Callout, number, with_flags

__all__ = ["check_drawing"]

# Shares of the pitch that the drill is smaller than an ISO metric thread. The basic minor diameter of
# ISO 68-1 is 1.0825 pitches smaller, and a drill of size minus pitch is usual. Forming taps need a larger drill
SMALLEST, LARGEST = Decimal("1.0825"), Decimal("0.4")
DEEPEST = 4  # Thread sizes. A deeper thread is possible, but a misread depth is more likely


def check_drawing(drawing: dict[str, Any]) -> dict[str, Any]:
    metric = drawing["unit"] == "mm"
    return with_flags(drawing, lambda callout: _doubts(callout, metric))


def _doubts(callout: Callout, metric: bool) -> Iterator[str]:
    if callout["kind"] != "thread" or not metric:
        return
    size = number(callout["size"])
    if "drill" in callout and "pitch" in callout:
        drill, pitch = number(callout["drill"]), number(callout["pitch"])
        smallest = size - SMALLEST * pitch - Decimal("0.01")  # Drill sizes are rounded
        if not smallest <= drill <= size - LARGEST * pitch:
            thread = f"M{callout['size']}x{callout['pitch']}"
            yield f"The drill of {callout['drill']} does not fit {thread}. About {size - pitch:f} is usual"
    if "depth" in callout and number(callout["depth"]) > DEEPEST * size:
        yield f"The thread is more than {DEEPEST} times as deep as its size. Check the depth"
