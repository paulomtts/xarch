"""Reading JSON with comments and trailing commas (JSONC). Knows no module."""
from __future__ import annotations

import json
from typing import Any


class JsoncReader:
    def read(self, text: str) -> Any:
        """The document the text holds, its `//` and `/* */` comments outside strings and its commas before a `}` or
        a `]` dropped; raises ValueError if it is no JSON then."""
        kept: list[str] = []
        comma: int | None = None
        at, end = 0, len(text)
        while at < end:
            character = text[at]
            if character == '"':
                closing = at + 1
                while closing < end and text[closing] != '"':
                    closing += 2 if text[closing] == "\\" else 1
                kept.append(text[at:closing + 1])
                comma, at = None, closing + 1
                continue
            if text.startswith("//", at):
                found = text.find("\n", at)
                at = end if found < 0 else found
                continue
            if text.startswith("/*", at):
                found = text.find("*/", at + 2)
                at = end if found < 0 else found + 2
                kept.append(" ")
                continue
            if character in "}]" and comma is not None:
                kept[comma] = ""
            if not character.isspace():
                comma = len(kept) if character == "," else None
            kept.append(character)
            at += 1
        return json.loads("".join(kept))
