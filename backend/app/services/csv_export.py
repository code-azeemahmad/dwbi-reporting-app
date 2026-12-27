"""Analytics tables as CSV files that open correctly, and safely, in a spreadsheet."""

import csv
import io

from app.schemas.analytics import ReportMatrix, ReportTable

BYTE_ORDER_MARK = "\ufeff"  # tells Excel the file is UTF-8
FORMULA_STARTS = ("=", "+", "-", "@", "\t", "\r")
UNIT_SUFFIX = {"days": " (days)", "percent": " (%)", "currency": " (PKR)"}


def _safe(value: str) -> str:
    """Names come from people: a leading = or @ would make a spreadsheet run it."""
    return f"'{value}" if value.startswith(FORMULA_STARTS) else value


def _cells(table: ReportTable | ReportMatrix) -> list[list[object]]:
    if isinstance(table, ReportMatrix):
        header = [table.row_dimension, *(_safe(c.label) for c in table.columns)]
        return [header, *([_safe(r.label), *r.values] for r in table.rows)]
    header = [table.dimension]
    header += [m.label + UNIT_SUFFIX.get(m.unit, "") for m in table.measures]
    body = [[_safe(r.label), *(r.values[m.name] for m in table.measures)] for r in table.rows]
    return [header, *body]


def to_csv(table: ReportTable | ReportMatrix) -> str:
    buffer = io.StringIO()
    csv.writer(buffer).writerows(_cells(table))
    return BYTE_ORDER_MARK + buffer.getvalue()
