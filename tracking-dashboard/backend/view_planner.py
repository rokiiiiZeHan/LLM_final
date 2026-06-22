from __future__ import annotations

from typing import Any

from data_spec import DataFieldSpec, DataSpec
from view_spec import ViewSpec


def build_view_spec(data_spec: dict | DataSpec) -> dict:
    spec = data_spec if isinstance(data_spec, DataSpec) else DataSpec.model_validate(data_spec)
    fields = sorted(spec.fields, key=lambda item: item.importance)

    time_field = _find_field(fields, spec.time_key, role="time")
    measure_field = _find_field(fields, spec.primary_measure_key, role="measure")
    entity_field = _find_field(fields, spec.primary_entity_key, role="entity")
    url_field = _find_field(fields, spec.link_key, role="url")
    text_field = _first_role(fields, "text")
    category_field = _first_role(fields, "category")
    status_fields = [field for field in fields if field.role in {"status", "measure"}]

    if spec.data_kind == "time_series" and time_field and measure_field:
        return ViewSpec(
            view_type="line_chart",
            title=spec.title,
            description=spec.description,
            primary_chart={
                "chart_type": "line",
                "x_key": time_field.key,
                "y_key": measure_field.key,
                "series": [measure_field.key],
                "title": spec.title or "Time Series",
            },
            table={
                "columns": _important_columns(fields),
                "default_sort_key": time_field.key,
                "default_sort_order": "asc",
            },
            summary_cards=_summary_cards_from_records(spec.records, status_fields, spec.summary_record),
            warnings=[],
        ).model_dump()

    if spec.data_kind == "ranking" and entity_field and measure_field:
        columns = _important_columns(fields, include_roles={"entity", "measure", "text", "category", "url"})
        return ViewSpec(
            view_type="composite",
            title=spec.title,
            description=spec.description,
            primary_chart={
                "chart_type": "bar",
                "x_key": entity_field.key,
                "y_key": measure_field.key,
                "series": [measure_field.key],
                "title": spec.title or "Ranking",
            },
            table={
                "columns": columns,
                "default_sort_key": measure_field.key,
                "default_sort_order": "desc",
            },
            summary_cards=_summary_cards_from_records(
                spec.records,
                [measure_field, category_field] if category_field else [measure_field],
                spec.summary_record,
            ),
            warnings=[],
        ).model_dump()

    if spec.data_kind == "document_list" and (entity_field or text_field or url_field):
        title_key = (entity_field or text_field or url_field).key
        description_key = text_field.key if text_field else None
        link_key = url_field.key if url_field else None
        return ViewSpec(
            view_type="list",
            title=spec.title,
            description=spec.description,
            list={
                "title_key": title_key,
                "description_key": description_key,
                "link_key": link_key,
            },
            warnings=[],
        ).model_dump()

    if spec.data_kind == "status":
        return ViewSpec(
            view_type="metric_cards",
            title=spec.title,
            description=spec.description,
            summary_cards=_summary_cards_from_records(spec.records, status_fields[:4], spec.summary_record),
            warnings=[],
        ).model_dump()

    if spec.data_kind == "price_history" and time_field and measure_field:
        summary_fields = [measure_field]
        if category_field:
            summary_fields.append(category_field)
        return ViewSpec(
            view_type="composite",
            title=spec.title,
            description=spec.description,
            primary_chart={
                "chart_type": "line",
                "x_key": time_field.key,
                "y_key": measure_field.key,
                "series": [measure_field.key],
                "title": spec.title or "Price History",
            },
            table={
                "columns": _important_columns(fields),
                "default_sort_key": time_field.key,
                "default_sort_order": "asc",
            },
            summary_cards=_summary_cards_from_records(spec.records, summary_fields, spec.summary_record),
            warnings=[],
        ).model_dump()

    return ViewSpec(
        view_type="table",
        title=spec.title,
        description=spec.description,
        table={
            "columns": _important_columns(fields),
            "default_sort_key": _default_sort_key(fields),
            "default_sort_order": _default_sort_order(fields),
        },
        warnings=["Unable to infer an ideal visualization; falling back to table."],
    ).model_dump()


def _find_field(fields: list[DataFieldSpec], preferred_key: str | None, role: str | None = None) -> DataFieldSpec | None:
    if preferred_key:
        for field in fields:
            if field.key == preferred_key:
                return field
    if role:
        return _first_role(fields, role)
    return fields[0] if fields else None


def _first_role(fields: list[DataFieldSpec], role: str) -> DataFieldSpec | None:
    for field in fields:
        if field.role == role:
            return field
    return None


def _important_columns(fields: list[DataFieldSpec], include_roles: set[str] | None = None) -> list[str]:
    selected: list[str] = []
    for field in fields:
        if include_roles and field.role not in include_roles:
            continue
        selected.append(field.key)
    if not selected:
        selected = [field.key for field in fields[:5]]
    return selected


def _summary_cards_from_records(
    records: list[dict[str, Any]],
    fields: list[DataFieldSpec | None],
    summary_record: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    if not records and not summary_record:
        return []
    record = summary_record or records[-1]
    cards: list[dict[str, Any]] = []
    for field in fields:
        if field is None:
            continue
        if field.key in record:
            cards.append(
                {
                    "key": field.key,
                    "label": field.label,
                    "value": record[field.key],
                    "role": field.role,
                    "unit": field.unit,
                }
            )
    return cards


def _default_sort_key(fields: list[DataFieldSpec]) -> str | None:
    for field in fields:
        if field.default_sort:
            return field.key
    return fields[0].key if fields else None


def _default_sort_order(fields: list[DataFieldSpec]) -> str:
    for field in fields:
        if field.default_sort:
            return field.default_sort
    return "asc"
