from __future__ import annotations

import hashlib
import json
import re
from html.parser import HTMLParser
from typing import Any

from page_monitor_site_profiles import detect_site_profile, extract_profile_candidates, should_filter_profile_noise


PRICE_PATTERN = re.compile(
    r"(?:(?:CNY|RMB|USD|EUR|GBP|JPY)\s*([0-9]+(?:\.[0-9]+)?)|([$€£¥])\s*([0-9]+(?:\.[0-9]+)?)|([0-9]+(?:\.[0-9]+)?)\s*(?:CNY|RMB|USD|EUR|GBP|JPY))",
    re.IGNORECASE,
)
PERCENT_PATTERN = re.compile(r"(-?[0-9]+(?:\.[0-9]+)?)\s*%")
NUMBER_PATTERN = re.compile(r"(-?[0-9]+(?:\.[0-9]+)?)")
RANKING_PATTERN = re.compile(r"(?:rank|ranking|position|standing|standings|top)\s*[:#]?\s*([0-9]+)", re.IGNORECASE)
KEY_VALUE_PATTERN = re.compile(r"^\s*([^:]{1,60})\s*:\s*(.+?)\s*$")
STATUS_HINTS = {
    "available",
    "sold out",
    "out of stock",
    "in stock",
    "open",
    "closed",
    "yes",
    "no",
    "live",
    "final",
}
BLOCK_TAGS = {"div", "p", "br", "li", "section", "article", "h1", "h2", "h3", "h4", "span", "dd", "dt"}
SCRIPT_ASSIGNMENT_MARKERS = ("window.__INITIAL_STATE__", "window.__DATA__", "__INITIAL_STATE__", "__DATA__")
DEFAULT_LABELS = {
    "price": ["price", "fare", "cost", "amount", "sale price", "ticket price"],
    "stock": ["stock", "inventory", "availability", "status"],
    "status": ["status", "availability", "stock", "inventory"],
    "ranking": ["rank", "ranking", "position", "standing", "standings"],
    "points": ["points", "score", "homeScore", "awayScore"],
    "score": ["score", "points", "homeScore", "awayScore"],
    "games": ["games", "game", "schedule", "matchup", "box score"],
    "schedule": ["schedule", "game", "games", "matchup", "box score"],
    "team": ["team", "teams", "matchup"],
    "temperature": ["temperature", "temp", "forecast", "weather"],
}
SPORTS_HINTS = {
    "team",
    "teams",
    "homeTeam",
    "awayTeam",
    "score",
    "games",
    "schedule",
    "game",
    "matchup",
    "box score",
    "points",
    "pts",
    "period",
    "quarter",
    "final",
    "standings",
}


class _DiscoveryHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._skip_depth = 0
        self._stack: list[tuple[str, dict[str, str]]] = []
        self._lines: list[dict[str, Any]] = []
        self._current_line: list[str] = []
        self._current_source = "html_text"

        self._inside_table = False
        self._current_table: list[list[dict[str, Any]]] = []
        self._tables: list[list[list[dict[str, Any]]]] = []
        self._current_row: list[dict[str, Any]] | None = None
        self._current_cell_parts: list[str] = []
        self._current_cell_tag: str | None = None

        self._script_attrs: dict[str, str] | None = None
        self._current_script_parts: list[str] = []
        self._scripts: list[dict[str, Any]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {key: value for key, value in attrs if value}

        if tag in {"script", "style", "noscript"}:
            self._skip_depth += 1
            if tag == "script":
                self._script_attrs = attr_map
                self._current_script_parts = []
            return

        self._stack.append((tag, attr_map))

        if tag == "table":
            self._inside_table = True
            self._current_table = []
        elif tag == "tr" and self._inside_table:
            self._current_row = []
        elif tag in {"th", "td"} and self._inside_table:
            self._current_cell_tag = tag
            self._current_cell_parts = []
            self._current_source = "html_table"
        elif tag in BLOCK_TAGS:
            self._flush_line()

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "noscript"} and self._skip_depth > 0:
            self._skip_depth -= 1
            if tag == "script":
                self._scripts.append({"attrs": self._script_attrs or {}, "text": "".join(self._current_script_parts).strip()})
                self._script_attrs = None
                self._current_script_parts = []
            return

        if tag in {"th", "td"} and self._inside_table and self._current_row is not None:
            text = " ".join(self._current_cell_parts).strip()
            self._current_row.append({"text": text, "tag": self._current_cell_tag or tag})
            self._current_cell_tag = None
            self._current_cell_parts = []
            self._current_source = "html_text"
        elif tag == "tr" and self._inside_table and self._current_row is not None:
            if any(cell.get("text") for cell in self._current_row):
                self._current_table.append(self._current_row)
            self._current_row = None
            self._flush_line()
        elif tag == "table" and self._inside_table:
            if self._current_table:
                self._tables.append(self._current_table)
            self._inside_table = False
            self._current_table = []
        elif tag in BLOCK_TAGS:
            self._flush_line()

        if self._stack:
            self._stack.pop()

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            if self._script_attrs is not None:
                self._current_script_parts.append(data)
            return

        text = " ".join(data.split())
        if not text:
            return

        if self._inside_table and self._current_cell_tag:
            self._current_cell_parts.append(text)
        else:
            self._current_line.append(text)

    def lines(self) -> list[dict[str, Any]]:
        self._flush_line()
        return self._lines

    @property
    def tables(self) -> list[list[list[dict[str, Any]]]]:
        return self._tables

    @property
    def scripts(self) -> list[dict[str, Any]]:
        return self._scripts

    def _flush_line(self) -> None:
        text = " ".join(self._current_line).strip()
        if text:
            self._lines.append(
                {
                    "text": text,
                    "selector_hint": _selector_hint_from_stack(self._stack),
                    "source": self._current_source,
                }
            )
        self._current_line = []
        self._current_source = "html_text"


def discover_fields_from_html(
    html: str,
    target_metric: str,
    candidate_labels: list[str],
    url: str | None = None,
) -> dict[str, Any]:
    parser = _DiscoveryHTMLParser()
    parser.feed(html or "")
    lines = parser.lines()
    hints = _build_hints(target_metric, candidate_labels)
    profile = detect_site_profile(url, html)

    candidates: list[dict[str, Any]] = []
    if profile and url:
        candidates.extend(
            extract_profile_candidates(
                profile,
                url,
                html,
                target_metric,
                candidate_labels,
            )
        )
    candidates.extend(_extract_from_lines(lines, hints, target_metric))
    candidates.extend(_extract_from_tables(parser.tables, hints, target_metric))
    candidates.extend(_extract_from_embedded_json(parser.scripts, hints, target_metric))

    deduped = _dedupe_candidates(candidates)
    deduped = _apply_profile_candidate_ranking(profile, deduped)
    deduped.sort(key=lambda item: item.get("confidence", 0.0), reverse=True)
    for candidate in deduped:
        candidate["id"] = candidate.get("id") or _stable_candidate_id(candidate)
        candidate["confidence"] = round(float(candidate.get("confidence", 0.0)), 3)
        candidate["context"] = candidate.get("context", "") or ""
        candidate["value"] = candidate.get("value", None)

    return {
        "status": "success",
        "url": url,
        "profile": profile,
        "field_candidates": deduped[:12],
    }


def _extract_from_lines(lines: list[dict[str, Any]], hints: list[str], target_metric: str) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    for index, line in enumerate(lines):
        text = line["text"]
        selector_hint = line.get("selector_hint")
        source = line.get("source") or "html_text"
        nearby = " | ".join(item["text"] for item in lines[index : min(index + 2, len(lines))])
        candidate = _extract_candidate(
            text,
            nearby,
            hints,
            selector_hint,
            source,
            target_metric=target_metric,
        )
        if candidate is not None:
            candidates.append(candidate)
            continue
        fallback_candidate = _extract_hint_text_candidate(
            text=text,
            context=nearby,
            hints=hints,
            selector_hint=selector_hint,
            source=source,
            target_metric=target_metric,
        )
        if fallback_candidate is not None:
            candidates.append(fallback_candidate)
    return candidates


def _extract_from_tables(
    tables: list[list[list[dict[str, Any]]]],
    hints: list[str],
    target_metric: str,
) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    for table in tables:
        headers, data_rows = _normalize_table(table)
        if not headers or not data_rows:
            continue

        for row in data_rows[:25]:
            context_parts = []
            for index, header in enumerate(headers):
                cell_text = row[index] if index < len(row) else ""
                context_parts.append(f"{header}: {cell_text}")
            context = " | ".join(part for part in context_parts if part.strip())
            row_text = " ".join(context_parts).lower()

            for index, header in enumerate(headers):
                cell_text = row[index] if index < len(row) else ""
                if not cell_text:
                    continue
                combined_text = f"{header}: {cell_text}"
                if not _table_cell_matches(header, cell_text, row_text, hints, target_metric):
                    continue

                preferred_metric_type = _metric_type_from_label(header, target_metric, cell_text)
                candidate = _extract_candidate(
                    combined_text,
                    context,
                    hints,
                    selector_hint="table",
                    source="html_table",
                    force_label=header,
                    target_metric=target_metric,
                    preferred_metric_type=preferred_metric_type,
                )
                if candidate is None:
                    candidate = _fallback_table_candidate(header, cell_text, context, preferred_metric_type, target_metric, hints)
                if candidate is not None:
                    candidate["confidence"] = max(candidate.get("confidence", 0.0), _table_confidence(header, target_metric))
                    candidates.append(candidate)
    return candidates


def _extract_from_embedded_json(
    scripts: list[dict[str, Any]],
    hints: list[str],
    target_metric: str,
) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    for script in scripts:
        objects = _extract_json_objects(script)
        for obj in objects:
            for item in _flatten_json(obj):
                key = item["key"]
                value = item["value"]
                path = item["path"]
                context = item["context"]
                if not _json_leaf_matches(key, path, value, hints, target_metric):
                    continue

                metric_type = _metric_type_from_label(key, target_metric, str(value))
                normalized_value = _normalize_scalar_value(value, metric_type)
                candidates.append(
                    _candidate(
                        label=key,
                        value=value,
                        normalized_value=normalized_value,
                        metric_type=metric_type,
                        unit=None,
                        context=context,
                        selector_hint=f"script:{script.get('attrs', {}).get('id') or script.get('attrs', {}).get('type') or 'embedded'}",
                        confidence=_embedded_json_confidence(key, path, value, hints, target_metric),
                        source="embedded_json",
                    )
                )
    return candidates


def _extract_candidate(
    text: str,
    context: str,
    hints: list[str],
    selector_hint: str | None,
    source: str,
    *,
    target_metric: str,
    force_label: str | None = None,
    preferred_metric_type: str | None = None,
) -> dict[str, Any] | None:
    lowered = text.lower()
    label = force_label or _label_from_text(text)

    money_match = PRICE_PATTERN.search(text)
    if money_match:
        number_text = money_match.group(1) or money_match.group(3) or money_match.group(4)
        raw_value = money_match.group(0)
        return _candidate(
            label=label,
            value=raw_value,
            normalized_value=float(number_text),
            metric_type="money",
            unit=_detect_currency(raw_value),
            context=context,
            selector_hint=selector_hint,
            confidence=_score(lowered, hints, target_metric=target_metric, base=0.72),
            source=source,
        )

    ranking_match = RANKING_PATTERN.search(text)
    if ranking_match:
        return _candidate(
            label=label,
            value=ranking_match.group(1),
            normalized_value=int(ranking_match.group(1)),
            metric_type="ranking",
            unit=None,
            context=context,
            selector_hint=selector_hint,
            confidence=_score(lowered, hints, target_metric=target_metric, base=0.68),
            source=source,
        )

    percent_match = PERCENT_PATTERN.search(text)
    if percent_match:
        return _candidate(
            label=label,
            value=percent_match.group(0),
            normalized_value=float(percent_match.group(1)),
            metric_type="percentage",
            unit="%",
            context=context,
            selector_hint=selector_hint,
            confidence=_score(lowered, hints, target_metric=target_metric, base=0.6),
            source=source,
        )

    status = _detect_status(text)
    if status is not None:
        return _candidate(
            label=label,
            value=status,
            normalized_value=status.lower(),
            metric_type="status",
            unit=None,
            context=context,
            selector_hint=selector_hint,
            confidence=_score(lowered, hints, target_metric=target_metric, base=0.58),
            source=source,
        )

    key_value_match = KEY_VALUE_PATTERN.match(text)
    if key_value_match:
        value = key_value_match.group(2).strip()
        if _contains_hint(lowered, hints) or _contains_hint(key_value_match.group(1).lower(), hints):
            numeric_match = NUMBER_PATTERN.search(value)
            normalized_value = float(numeric_match.group(1)) if numeric_match else value
            metric_type = preferred_metric_type or ("number" if numeric_match else "text")
            return _candidate(
                label=force_label or key_value_match.group(1).strip(),
                value=value or None,
                normalized_value=normalized_value,
                metric_type=metric_type,
                unit=None,
                context=context,
                selector_hint=selector_hint,
                confidence=_score(lowered, hints, target_metric=target_metric, base=0.54),
                source=source,
            )

    number_match = NUMBER_PATTERN.search(text)
    if number_match and (_contains_hint(lowered, hints) or preferred_metric_type in {"number", "ranking"}):
        metric_type = preferred_metric_type or "number"
        normalized = float(number_match.group(1))
        if metric_type == "ranking" and normalized.is_integer():
            normalized = int(normalized)
        return _candidate(
            label=label,
            value=number_match.group(1),
            normalized_value=normalized,
            metric_type=metric_type,
            unit=None,
            context=context,
            selector_hint=selector_hint,
            confidence=_score(lowered, hints, target_metric=target_metric, base=0.5),
            source=source,
        )

    return None


def _extract_hint_text_candidate(
    *,
    text: str,
    context: str,
    hints: list[str],
    selector_hint: str | None,
    source: str,
    target_metric: str,
) -> dict[str, Any] | None:
    if target_metric not in {"score", "games", "ranking", "points", "team", "schedule"}:
        return None
    lowered = text.lower()
    if not _contains_hint(lowered, hints):
        return None
    if len(text.strip()) > 96:
        return None
    label = _best_hint_label(lowered, hints) or _label_from_text(text)
    normalized_value = _count_hint_tokens(lowered, hints)
    metric_type = "number" if target_metric in {"games", "schedule"} else "text"
    return _candidate(
        label=label.title() if label.islower() else label,
        value=text.strip(),
        normalized_value=normalized_value if metric_type == "number" else text.strip(),
        metric_type=metric_type,
        unit=None,
        context=context,
        selector_hint=selector_hint,
        confidence=0.4 if source == "html_text" else 0.43,
        source=source,
    )


def _fallback_table_candidate(
    header: str,
    cell_text: str,
    context: str,
    preferred_metric_type: str,
    target_metric: str,
    hints: list[str],
) -> dict[str, Any] | None:
    numeric_match = NUMBER_PATTERN.search(cell_text)
    if numeric_match:
        normalized = float(numeric_match.group(1))
        if preferred_metric_type == "ranking" and normalized.is_integer():
            normalized = int(normalized)
        return _candidate(
            label=header,
            value=cell_text,
            normalized_value=normalized,
            metric_type=preferred_metric_type,
            unit=None,
            context=context,
            selector_hint="table",
            confidence=_score(f"{header} {cell_text}".lower(), hints, target_metric=target_metric, base=0.57),
            source="html_table",
        )
    status = _detect_status(cell_text)
    if status is not None:
        return _candidate(
            label=header,
            value=status,
            normalized_value=status.lower(),
            metric_type="status",
            unit=None,
            context=context,
            selector_hint="table",
            confidence=_score(f"{header} {cell_text}".lower(), hints, target_metric=target_metric, base=0.56),
            source="html_table",
        )
    return None


def _build_hints(target_metric: str, candidate_labels: list[str]) -> list[str]:
    merged = list(DEFAULT_LABELS.get((target_metric or "").lower(), []))
    merged.extend(candidate_labels or [])
    if target_metric in {"ranking", "points", "score"}:
        merged.extend(sorted(SPORTS_HINTS))
    deduped: list[str] = []
    for label in merged:
        normalized = str(label).strip().lower()
        if normalized and normalized not in deduped:
            deduped.append(normalized)
    return deduped


def _contains_hint(text: str, hints: list[str]) -> bool:
    return any(hint in text for hint in hints)


def _best_hint_label(text: str, hints: list[str]) -> str | None:
    for hint in hints:
        if hint in text:
            return hint
    return None


def _count_hint_tokens(text: str, hints: list[str]) -> int:
    return max(1, sum(1 for hint in hints if hint in text))


def _score(text: str, hints: list[str], *, target_metric: str, base: float) -> float:
    bonus = 0.0
    if _contains_hint(text, hints):
        bonus += 0.22
    if target_metric and target_metric in text:
        bonus += 0.08
    if ":" in text:
        bonus += 0.05
    if len(text) <= 80:
        bonus += 0.03
    return min(base + bonus, 0.99)


def _table_confidence(header: str, target_metric: str) -> float:
    lowered = header.lower()
    if target_metric == "ranking" and any(token in lowered for token in {"rank", "position", "standing"}):
        return 0.92
    if target_metric in {"points", "score"} and any(token in lowered for token in {"points", "score"}):
        return 0.9
    if target_metric == "price" and any(token in lowered for token in {"price", "cost", "fare"}):
        return 0.9
    if target_metric in {"status", "stock"} and any(token in lowered for token in {"status", "stock", "inventory", "availability"}):
        return 0.88
    return 0.74


def _embedded_json_confidence(key: str, path: str, value: Any, hints: list[str], target_metric: str) -> float:
    score = 0.62
    lowered_key = key.lower()
    lowered_path = path.lower()
    if _contains_hint(lowered_key, hints) or _contains_hint(lowered_path, hints):
        score += 0.2
    if target_metric and target_metric.lower() in lowered_path:
        score += 0.08
    if isinstance(value, (int, float)):
        score += 0.05
    if any(token.lower() in lowered_path for token in SPORTS_HINTS):
        score += 0.03
    return min(score, 0.95)


def _label_from_text(text: str) -> str:
    if ":" in text:
        return text.split(":", 1)[0].strip() or "Field"
    if "-" in text:
        return text.split("-", 1)[0].strip() or "Field"
    return text[:40].strip() or "Field"


def _detect_currency(text: str) -> str | None:
    upper = text.upper()
    if "CNY" in upper or "RMB" in upper or "¥" in text:
        return "CNY"
    if "USD" in upper or "$" in text:
        return "USD"
    if "EUR" in upper or "€" in text:
        return "EUR"
    if "GBP" in upper or "£" in text:
        return "GBP"
    if "JPY" in upper:
        return "JPY"
    return None


def _detect_status(text: str) -> str | None:
    lowered = text.lower()
    for hint in STATUS_HINTS:
        if hint in lowered:
            return hint.title()
    return None


def _normalize_table(table: list[list[dict[str, Any]]]) -> tuple[list[str], list[list[str]]]:
    if not table:
        return [], []

    first_row = table[0]
    has_header_row = any(cell.get("tag") == "th" for cell in first_row)
    if has_header_row:
        headers = [cell.get("text") or f"Column {index + 1}" for index, cell in enumerate(first_row)]
        data_rows = [[cell.get("text", "") for cell in row] for row in table[1:]]
        return headers, data_rows

    headers = [cell.get("text") or f"Column {index + 1}" for index, cell in enumerate(first_row)]
    data_rows = [[cell.get("text", "") for cell in row] for row in table[1:]]
    return headers, data_rows


def _table_cell_matches(header: str, cell_text: str, row_text: str, hints: list[str], target_metric: str) -> bool:
    lowered_header = header.lower()
    lowered_cell = cell_text.lower()
    if _contains_hint(lowered_header, hints):
        return True
    if target_metric == "ranking" and any(token in lowered_header for token in {"rank", "position", "standing"}):
        return True
    if target_metric in {"points", "score"} and any(token in lowered_header for token in {"points", "score"}):
        return True
    if target_metric == "price" and any(token in lowered_header for token in {"price", "cost", "fare"}):
        return True
    if target_metric in {"status", "stock"} and any(token in lowered_header for token in {"status", "stock", "inventory", "availability"}):
        return True
    return _contains_hint(lowered_cell, hints) or _contains_hint(row_text, hints)


def _metric_type_from_label(label: str, target_metric: str, value_text: str) -> str:
    lowered = f"{label} {target_metric}".lower()
    if any(token in lowered for token in {"price", "cost", "fare"}):
        return "money"
    if any(token in lowered for token in {"rank", "ranking", "position", "standing"}):
        return "ranking"
    if any(token in lowered for token in {"status", "stock", "inventory", "availability"}):
        return "status"
    if PERCENT_PATTERN.search(value_text):
        return "percentage"
    if NUMBER_PATTERN.search(value_text):
        return "number"
    return "text"


def _extract_json_objects(script: dict[str, Any]) -> list[Any]:
    attrs = {key.lower(): value for key, value in (script.get("attrs") or {}).items()}
    text = (script.get("text") or "").strip()
    if not text:
        return []

    objects: list[Any] = []
    script_type = (attrs.get("type") or "").lower()
    script_id = (attrs.get("id") or "").lower()

    if "json" in script_type or script_id == "__next_data__":
        parsed = _parse_json_blob(text)
        if parsed is not None:
            objects.append(parsed)

    for marker in SCRIPT_ASSIGNMENT_MARKERS:
        extracted = _extract_assigned_json(text, marker)
        if extracted is not None:
            objects.append(extracted)

    return objects


def _parse_json_blob(text: str) -> Any | None:
    trimmed = text.strip()
    if not trimmed:
        return None
    try:
        return json.loads(trimmed)
    except json.JSONDecodeError:
        return None


def _extract_assigned_json(text: str, marker: str) -> Any | None:
    marker_index = text.find(marker)
    if marker_index < 0:
        return None

    equals_index = text.find("=", marker_index)
    if equals_index < 0:
        return None

    start_index = -1
    for index in range(equals_index + 1, len(text)):
        if text[index] in "{[":
            start_index = index
            break
        if not text[index].isspace():
            continue
    if start_index < 0:
        return None

    payload = _extract_balanced_json(text, start_index)
    if payload is None:
        return None
    try:
        return json.loads(payload)
    except json.JSONDecodeError:
        return None


def _extract_balanced_json(text: str, start_index: int) -> str | None:
    opening = text[start_index]
    closing = "}" if opening == "{" else "]"
    depth = 0
    in_string = False
    escape = False

    for index in range(start_index, len(text)):
        char = text[index]
        if escape:
            escape = False
            continue
        if char == "\\":
            escape = True
            continue
        if char == '"':
            in_string = not in_string
            continue
        if in_string:
            continue
        if char == opening:
            depth += 1
        elif char == closing:
            depth -= 1
            if depth == 0:
                return text[start_index : index + 1]
    return None


def _flatten_json(value: Any, path: tuple[str, ...] = ()) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    if isinstance(value, dict):
        scalar_siblings = {key: val for key, val in value.items() if isinstance(val, (str, int, float, bool))}
        for key, child in value.items():
            child_path = path + (str(key),)
            if isinstance(child, (dict, list)):
                items.extend(_flatten_json(child, child_path))
            else:
                context_parts = [f"path: {'.'.join(child_path)}"]
                for sibling_key, sibling_value in list(scalar_siblings.items())[:5]:
                    context_parts.append(f"{sibling_key}: {sibling_value}")
                items.append(
                    {
                        "key": str(key),
                        "path": ".".join(child_path),
                        "value": child,
                        "context": " | ".join(context_parts),
                    }
                )
        return items

    if isinstance(value, list):
        for index, child in enumerate(value[:50]):
            child_path = path + (str(index),)
            if isinstance(child, (dict, list)):
                items.extend(_flatten_json(child, child_path))
            else:
                items.append(
                    {
                        "key": path[-1] if path else f"item_{index}",
                        "path": ".".join(child_path),
                        "value": child,
                        "context": f"path: {'.'.join(child_path)} | value: {child}",
                    }
                )
        return items

    items.append(
        {
            "key": path[-1] if path else "value",
            "path": ".".join(path),
            "value": value,
            "context": f"path: {'.'.join(path)} | value: {value}",
        }
    )
    return items


def _json_leaf_matches(key: str, path: str, value: Any, hints: list[str], target_metric: str) -> bool:
    lowered_key = key.lower()
    lowered_path = path.lower()
    if _contains_hint(lowered_key, hints) or _contains_hint(lowered_path, hints):
        return True
    if target_metric and target_metric.lower() in lowered_path:
        return True
    if target_metric in {"ranking", "points", "score"} and any(token.lower() in lowered_path for token in SPORTS_HINTS):
        return isinstance(value, (int, float, str))
    return False


def _normalize_scalar_value(value: Any, metric_type: str) -> Any:
    if value is None:
        return None
    if metric_type == "ranking" and isinstance(value, (int, float)):
        return int(value)
    if metric_type in {"number", "money", "percentage"} and isinstance(value, (int, float)):
        return float(value)
    if metric_type in {"number", "money", "percentage"} and isinstance(value, str):
        match = NUMBER_PATTERN.search(value)
        if match:
            return float(match.group(1))
    return value


def _dedupe_candidates(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    deduped: dict[tuple[str, str, str, str], dict[str, Any]] = {}
    for candidate in candidates:
        key = (
            str(candidate.get("label") or "").lower(),
            str(candidate.get("value") or "").lower(),
            str(candidate.get("metric_type") or "").lower(),
            str(candidate.get("source") or "").lower(),
        )
        existing = deduped.get(key)
        if existing is None or float(candidate.get("confidence", 0.0)) > float(existing.get("confidence", 0.0)):
            deduped[key] = candidate
    return list(deduped.values())


def _apply_profile_candidate_ranking(profile: str | None, candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if profile != "nba_games":
        return candidates

    ranked: list[dict[str, Any]] = []
    for candidate in candidates:
        item = dict(candidate)
        score = float(item.get("confidence", 0.0))
        source = str(item.get("source") or "")
        if source.startswith("site_profile:nba_games"):
            score += 0.2
        if should_filter_profile_noise(
            profile,
            str(item.get("label") or ""),
            f"{item.get('context') or ''} {item.get('selector_hint') or ''}",
        ):
            score -= 0.35
        item["confidence"] = max(0.0, min(score, 0.99))
        ranked.append(item)
    return ranked


def _candidate(
    *,
    label: str,
    value: Any,
    normalized_value: Any,
    metric_type: str,
    unit: str | None,
    context: str,
    selector_hint: str | None,
    confidence: float,
    source: str,
) -> dict[str, Any]:
    return {
        "label": label or "Field",
        "value": value if value not in (None, "") else None,
        "normalized_value": normalized_value,
        "metric_type": metric_type,
        "unit": unit,
        "context": context or "",
        "selector_hint": selector_hint,
        "confidence": round(min(confidence, 0.99), 3),
        "source": source or "html_text",
    }


def _stable_candidate_id(candidate: dict[str, Any]) -> str:
    raw = "|".join(
        [
            str(candidate.get("label") or ""),
            str(candidate.get("value") or ""),
            str(candidate.get("metric_type") or ""),
            str(candidate.get("selector_hint") or ""),
            str(candidate.get("source") or ""),
        ]
    )
    return f"field_{hashlib.md5(raw.encode('utf-8')).hexdigest()[:10]}"


def _selector_hint_from_stack(stack: list[tuple[str, dict[str, str]]]) -> str | None:
    if not stack:
        return None
    parts: list[str] = []
    for tag, attrs in stack[-3:]:
        class_name = attrs.get("class")
        identifier = attrs.get("id")
        if identifier:
            parts.append(f"{tag}#{identifier}")
        elif class_name:
            parts.append(f"{tag}.{class_name.split()[0]}")
        else:
            parts.append(tag)
    return " > ".join(parts)
