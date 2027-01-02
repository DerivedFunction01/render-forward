"""Artifact-annotation scanner: no explanatory captions.

In tracked HTML, an annotation-marked element carrying
sentence-form prose is explanation rendered with the
artifact; labels pass, prose convicts.
"""

from __future__ import annotations

import json
from html.parser import HTMLParser
from pathlib import Path

from backend.foundation.scanners.base import Finding, Scanner
from backend.foundation.scanners.files import rel, walk_tracked

WORD_BAR = 10
CONFIG_PATH = Path("tools/gate/scanner-config.json")
TOKENS = {
    "caption",
    "annotation",
    "explainer",
    "commentary",
    "note",
    "hint",
}
_VOID = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "source",
    "track",
    "wbr",
}


def _marked(tag: str, attrs: list) -> bool:
    if tag == "figcaption":
        return True
    for name, value in attrs:
        if name in ("class", "id") and value:
            parts = {p for p in _split_tokens(value)}
            if parts & TOKENS:
                return True
    return False


def _split_tokens(value: str) -> list[str]:
    tokens: list[str] = []
    current = ""
    for ch in value.lower():
        if ch.isalnum():
            current += ch
        elif current:
            tokens.append(current)
            current = ""
    if current:
        tokens.append(current)
    return tokens


class _CaptionParser(HTMLParser):
    """Collects (line, word count) for marked elements."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.hits: list[tuple[int, int]] = []
        self._depth = 0
        self._line = 0
        self._words: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in _VOID:
            return
        if self._depth:
            self._depth += 1
        elif _marked(tag, attrs):
            self._depth = 1
            self._line = self.getpos()[0]
            self._words = []

    def handle_startendtag(self, tag, attrs):
        if not self._depth and _marked(tag, attrs):
            self.hits.append((self.getpos()[0], 0))

    def handle_endtag(self, tag):
        if tag in _VOID:
            return
        if self._depth:
            self._depth -= 1
            if not self._depth:
                self.hits.append((self._line, len(self._words)))

    def handle_data(self, data):
        if self._depth:
            self._words.extend(data.split())


def _word_bar(root: Path) -> int:
    """The configured bar, else the default.

    The tracked scanner-config file carries the value;
    an absent or invalid value reads as the default.
    """
    try:
        data = json.loads((root / CONFIG_PATH).read_text(encoding="utf-8"))
        value = data["artifact_annotation"]["word_bar"]
    except (OSError, ValueError, KeyError, TypeError):
        return WORD_BAR
    if isinstance(value, int) and not isinstance(value, bool) and value > 0:
        return value
    return WORD_BAR


def scan(root: Path) -> list[Finding]:
    findings: list[Finding] = []
    bar = _word_bar(root)
    for path in walk_tracked(root, (".html",)):
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        parser = _CaptionParser()
        parser.feed(text)
        for line, words in parser.hits:
            if words >= bar:
                findings.append(
                    Finding(
                        scanner="artifact_annotation",
                        rule="artifact_annotation/caption-prose",
                        path=rel(root, path),
                        line=line,
                        message=(
                            f"annotation element carries sentence-form "
                            f"prose ({words} words); explanation lives "
                            f"in the decisions record, not the artifact"
                        ),
                    )
                )
    return findings


SCANNER = Scanner(
    name="artifact_annotation",
    description=(
        "no sentence-form prose in annotation-marked elements of tracked HTML artifacts"
    ),
    run=scan,
)
