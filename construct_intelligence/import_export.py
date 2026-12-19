"""CSV ingestion/export helpers with explicit mapping and spreadsheet safety."""
from __future__ import annotations
import csv, io
from decimal import Decimal, InvalidOperation

REQUIRED = {"project_id", "currency", "approved_budget", "actual_cost", "committed_cost"}

def _decimal(value: str, field: str) -> Decimal:
    try:
        d = Decimal(value.strip())
    except (InvalidOperation, AttributeError) as exc:
        raise ValueError(f"Invalid decimal in {field}") from exc
    if not d.is_finite() or d < 0:
        raise ValueError(f"{field} must be a finite non-negative number")
    if d != d.quantize(Decimal("0.01")):
        raise ValueError(f"{field} supports at most two decimal places")
    return d

def import_cost_csv(text: str, mapping: dict[str, str] | None = None) -> list[dict]:
    """Import rows using canonical field -> source header mapping."""
    if len(text.encode("utf-8")) > 5_000_000:
        raise ValueError("CSV exceeds 5 MB limit")
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff"), newline=""))
    if not reader.fieldnames:
        raise ValueError("CSV header row is required")
    if any(not h for h in reader.fieldnames) or len(set(reader.fieldnames)) != len(reader.fieldnames):
        raise ValueError("CSV headers must be non-empty and unique")
    mapping = mapping or {field: field for field in REQUIRED}
    if set(mapping) != REQUIRED:
        raise ValueError("Mapping must define exactly: " + ", ".join(sorted(REQUIRED)))
    if len(set(mapping.values())) != len(mapping.values()):
        raise ValueError("Each required field must map to a distinct source column")
    missing = [src for src in mapping.values() if src not in reader.fieldnames]
    if missing:
        raise ValueError("Mapped source columns not found: " + ", ".join(missing))
    rows = []
    for line, raw in enumerate(reader, start=2):
        if None in raw or any(v is None for v in raw.values()):
            raise ValueError(f"CSV line {line}: column count does not match the header")
        if not any((v or "").strip() for v in raw.values()):
            continue
        if len(rows) >= 100_000:
            raise ValueError("CSV exceeds 100,000 data rows")
        project = (raw.get(mapping["project_id"]) or "").strip()
        currency = (raw.get(mapping["currency"]) or "").strip().upper()
        if not project or len(currency) != 3 or not currency.isalpha():
            raise ValueError(f"Invalid project_id or currency on CSV line {line}")
        try:
            rows.append({"project_id": project, "currency": currency,
                         **{f: _decimal(raw.get(mapping[f]), f) for f in REQUIRED - {"project_id", "currency"}}})
        except ValueError as exc:
            raise ValueError(f"CSV line {line}: {exc}") from exc
    return rows

def _safe_cell(value) -> str:
    s = str(value)
    # Excel/LibreOffice formula injection mitigation, including leading whitespace.
    probe = s.lstrip(" \t\r\n\ufeff")
    if probe.startswith(("=", "+", "-", "@")):
        return "'" + s
    return s

def export_cost_csv(rows: list[dict]) -> str:
    fields = ["project_id", "currency", "approved_budget", "actual_cost", "committed_cost"]
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=fields, extrasaction="ignore", quoting=csv.QUOTE_ALL)
    writer.writeheader()
    for row in rows:
        writer.writerow({f: _safe_cell(row.get(f, "")) for f in fields})
    return out.getvalue()
