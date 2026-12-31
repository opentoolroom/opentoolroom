# SPDX-License-Identifier: Apache-2.0
"""The last look at a page: did every character end somewhere?

It does not trust the steps before it. It compares what is printed with the
finished result, so a mistake in any step shows up as a place that was not read.
"""

from collections import Counter
from collections.abc import Iterable

from .characters import Character
from .group import group_page
from .runs import Group

LOST = "This text was found on the page, but it is missing in the result"
UNUSED = "Some of its characters are missing in the text"


def lost_text(characters: list[Character], groups: list[Group], placed: Iterable[Group]) -> list[Group]:
    """Everything printed, and every sign recognised beside it, that is in no placed group."""
    kept = {id(c) for g in placed for c in g.characters}
    everything = {id(c): c for c in [*characters, *(c for g in groups for c in g.characters)]}
    missing = [c for key, c in everything.items() if key not in kept and c.text.strip()]
    return group_page(missing, []) if missing else []


def is_complete(group: Group) -> bool:
    """Whether the text of a group holds each of its characters."""
    printed = Counter("".join(c.text for c in group.characters if c.text.strip()))
    return not printed - Counter(group.text)
