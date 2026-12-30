"""Adapted from Irodori-TTS 96a21954 for the node's character limit."""
import re

from .vendor.irodori_v5.text_normalization import ANNOTATION_TAG_PATTERN


def split_long_text(text: str, max_chars: int) -> list[str]:
    """Split an overlong normalized transcript at natural breaks outside scoped tags."""
    if max_chars < 20:
        raise ValueError("chunk_max_chars must be at least 20.")
    text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    # Record legal cuts as (spoken characters, text offset, preference). A closing
    # quote belongs to the preceding phrase. A decimal point is not a sentence end.
    cuts = []
    spoken = scope = brackets = 0
    priority = 4
    after_tag = False
    for match in re.finditer(ANNOTATION_TAG_PATTERN.pattern + r"|[\s\S]", text):
        unit = match.group()
        end = match.end()
        # Whitespace after a delivery tag must not move the cut past the tag.
        if after_tag and unit.isspace():
            continue
        if len(unit) == 1:
            spoken += 1
        if len(unit) > 1:
            if unit.startswith("</"):
                scope = max(0, scope - 1)
            elif unit.startswith("<"):
                scope += 1
            else:
                # Prefer a fresh section for a delivery tag over a mid-word cut.
                if not scope and cuts and not after_tag:
                    count, offset, rank = cuts[-1]
                    cuts[-1] = (count, offset, min(rank, 3))
                after_tag = True
                continue
        elif unit in "「『（(【":
            brackets += 1
            continue
        elif (
            unit in ('"', "'")
            and match.start() > 0
            and text[match.start() - 1].isspace()
            and end < len(text)
            and not text[end].isspace()
        ):
            # An opening quote after a break belongs to the following speech.
            continue
        elif unit in "」』）)】\"'":
            brackets = max(0, brackets - 1)
        elif unit in "。．！？!?…\n" or (unit == "." and text[end : end + 1].isspace()):
            priority = int(brackets > 0)
        elif unit in "、，,；;：:":
            priority = 2
        elif unit.isspace():
            priority = min(priority, 3)
        else:
            priority = 4
        after_tag = False
        if not scope and spoken:
            cuts.append((spoken, end, priority))

    limit = max_chars
    parts = []
    start = previous = i = 0
    while spoken - previous > limit:
        best = None
        while i < len(cuts) and cuts[i][0] <= previous + limit:
            count, end, priority = cuts[i]
            if count > previous and (best is None or priority <= best[2]):
                best = cuts[i]
            i += 1
        if best is None:
            # A single scoped span can be longer than the preferred chunk size.
            if i == len(cuts) or cuts[i][0] >= spoken:
                break
            best = cuts[i]
        previous, end, _ = best
        parts.append(text[start:end].strip())
        start = end
        while i and cuts[i - 1][1] > start:
            i -= 1
    parts.append(text[start:].strip())
    return [part for part in parts if part]
