"""Memory-bounded, auditable cleaning pipeline for the e-commerce capstone CSV."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import logging
import math
import os
import sqlite3
import sys
import tempfile
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "data" / "raw" / "ecommerce-transactions-raw.csv"
REQUIRED_COLUMNS = [
    "transaction_id", "user_id", "product_id", "product_category", "sub_category",
    "product_price", "discount_percent", "final_price", "quantity", "transaction_date",
    "payment_mode", "order_status", "delivery_date", "delivery_days", "return_flag",
    "return_reason", "return_date", "seller_rating", "customer_rating", "buyer_state",
    "seller_state", "customer_segment", "gst_amount", "shipping_cost", "refund_amount",
    "device_type", "browser_type", "session_duration_min", "has_reviews", "loyalty_member",
]
NUMERIC_COLUMNS = [
    "user_id", "product_price", "discount_percent", "final_price", "quantity", "delivery_days",
    "seller_rating", "customer_rating", "gst_amount", "shipping_cost", "refund_amount",
    "session_duration_min",
]
DATE_COLUMNS = ["transaction_date", "delivery_date", "return_date"]
CATEGORICAL_COLUMNS = [
    "product_category", "sub_category", "payment_mode", "order_status", "return_reason",
    "buyer_state", "seller_state", "customer_segment", "device_type", "browser_type",
    "loyalty_member",
]


def _numeric(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series.replace("", pd.NA), errors="coerce")


def _date(series: pd.Series) -> pd.Series:
    """Parse ISO and documented DMY forms explicitly to avoid ambiguous inference."""
    raw = series.astype("string").str.strip().replace("", pd.NA)
    parsed = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")
    patterns = [
        (r"^\d{4}-\d{2}-\d{2}(?:\s+\d{2}:\d{2}:\d{2})?$", "ISO8601"),
        (r"^\d{2}/\d{2}/\d{4}$", "%d/%m/%Y"),
        (r"^\d{2}/\d{2}/\d{4}\s+\d{2}:\d{2}:\d{2}$", "%d/%m/%Y %H:%M:%S"),
        (r"^\d{2}-\d{2}-\d{4}$", "%d-%m-%Y"),
        (r"^\d{2}-\d{2}-\d{4}\s+\d{2}:\d{2}:\d{2}$", "%d-%m-%Y %H:%M:%S"),
    ]
    unmatched = raw.notna()
    for pattern, fmt in patterns:
        mask = unmatched & raw.str.match(pattern, na=False)
        if not mask.any():
            continue
        parsed.loc[mask] = pd.to_datetime(raw.loc[mask], format=fmt, errors="coerce")
        unmatched.loc[mask] = False
    return parsed.dt.normalize()


def clean_frame(frame: pd.DataFrame) -> pd.DataFrame:
    """Add normalized, typed, validated and derived columns; never overwrite source fields."""
    missing_columns = set(REQUIRED_COLUMNS) - set(frame.columns)
    if missing_columns:
        raise ValueError(f"Input missing required columns: {sorted(missing_columns)}")

    out = frame.copy()
    numeric = {col: _numeric(out[col]) for col in NUMERIC_COLUMNS}
    dates = {col: _date(out[col]) for col in DATE_COLUMNS}

    for col, values in numeric.items():
        out[f"{col}_numeric"] = values
        raw_nonblank = out[col].astype("string").str.strip().ne("")
        out[f"{col}_parse_invalid_flag"] = raw_nonblank & values.isna()
    for col, values in dates.items():
        out[f"{col}_parsed"] = values
        raw_nonblank = out[col].astype("string").str.strip().ne("")
        out[f"{col}_parse_invalid_flag"] = raw_nonblank & values.isna()

    # Categorical normalization is additive. Original labels and missing values remain intact.
    for col in CATEGORICAL_COLUMNS:
        normalized = out[col].astype("string").str.strip().str.upper().replace("", pd.NA)
        out[f"{col}_normalized"] = normalized
        out[f"{col}_reporting"] = normalized.fillna("UNKNOWN")

    flag_map = {"0": False, "1": True, "NO": False, "YES": True}
    for col in ("return_flag", "has_reviews"):
        source = out[col].astype("string").str.strip().str.upper()
        out[f"{col}_normalized"] = source.map(flag_map).astype("boolean")
        out[f"{col}_invalid_flag"] = source.ne("") & out[f"{col}_normalized"].isna()

    discount = numeric["discount_percent"]
    product_price = numeric["product_price"]
    source_final = numeric["final_price"]
    quantity = numeric["quantity"]
    discount_valid = discount.between(0, 100, inclusive="both")
    price_valid = product_price.ge(0)
    quantity_valid = quantity.gt(0)
    derivation_valid = discount_valid & price_valid
    derived_final = product_price * (1 - discount / 100)
    out["discount_below_zero_flag"] = discount.lt(0)
    out["discount_above_100_flag"] = discount.gt(100)
    out["product_price_invalid_flag"] = product_price.isna() | product_price.lt(0)
    out["final_price_invalid_flag"] = source_final.isna() | source_final.lt(0)
    out["quantity_invalid_flag"] = quantity.isna() | quantity.le(0) | quantity.gt(100)
    out["final_price_validation_eligible"] = derivation_valid
    out["derived_final_price"] = derived_final.where(derivation_valid)
    tolerance = pd.Series(0.01, index=out.index).combine(
        derived_final.abs() * 0.00001, max
    )
    mismatch = (source_final - derived_final).abs().gt(tolerance)
    comparable_prices = product_price.notna() & discount.notna() & source_final.notna()
    out["final_price_mismatch_flag"] = comparable_prices & mismatch
    out["final_price_mismatch_eligible_flag"] = derivation_valid & mismatch
    out["derived_revenue_amount"] = (derived_final * quantity).where(
        derivation_valid & quantity_valid
    )

    transaction_date = dates["transaction_date"]
    delivery_date = dates["delivery_date"]
    delivery_valid = transaction_date.notna() & delivery_date.notna() & delivery_date.ge(transaction_date)
    out["delivery_before_transaction_flag"] = (
        transaction_date.notna() & delivery_date.notna() & delivery_date.lt(transaction_date)
    )
    out["delivery_duration_validation_eligible"] = delivery_valid
    out["delivery_days_recalculated"] = (delivery_date - transaction_date).dt.days.where(delivery_valid)
    original_delivery_days = numeric["delivery_days"]
    duration_comparable = transaction_date.notna() & delivery_date.notna() & original_delivery_days.notna()
    source_date_difference = (delivery_date - transaction_date).dt.days
    out["delivery_days_mismatch_flag"] = (
        duration_comparable & original_delivery_days.ne(source_date_difference)
    )
    out["negative_delivery_days_flag"] = original_delivery_days.lt(0)

    return_norm = out["return_flag_normalized"]
    reason_present = out["return_reason"].astype("string").str.strip().ne("")
    return_date_present = out["return_date"].astype("string").str.strip().ne("")
    out["return_reason_without_flag_flag"] = return_norm.eq(False) & reason_present
    out["return_date_without_flag_flag"] = return_norm.eq(False) & return_date_present
    out["returned_missing_reason_flag"] = return_norm.eq(True) & ~reason_present
    out["returned_missing_date_flag"] = return_norm.eq(True) & ~return_date_present
    return_date = dates["return_date"]
    out["return_before_transaction_flag"] = (
        transaction_date.notna() & return_date.notna() & return_date.lt(transaction_date)
    )

    for col in ("seller_rating", "customer_rating"):
        val = numeric[col]
        out[f"{col}_invalid_flag"] = val.notna() & ~val.between(1, 5, inclusive="both")
    out["negative_shipping_cost_flag"] = numeric["shipping_cost"].lt(0)
    out["shipping_cost_over_500_flag"] = numeric["shipping_cost"].gt(500)
    out["negative_refund_flag"] = numeric["refund_amount"].lt(0)
    out["negative_gst_flag"] = numeric["gst_amount"].lt(0)
    out["zero_gst_flag"] = numeric["gst_amount"].eq(0)
    out["session_over_600_minutes_flag"] = numeric["session_duration_min"].gt(600)
    out["user_id_negative_flag"] = numeric["user_id"].lt(0)
    out["product_id_format_invalid_flag"] = ~out["product_id"].astype("string").str.fullmatch(r"PID_\d{6}", na=False)
    out["transaction_id_format_invalid_flag"] = ~out["transaction_id"].astype("string").str.fullmatch(r"TXN_\d{10}", na=False)
    out["product_price_over_200k_flag"] = numeric["product_price"].gt(200000)
    out["product_price_over_500k_flag"] = numeric["product_price"].gt(500000)
    out["quantity_over_100_flag"] = numeric["quantity"].gt(100)
    out["delivery_over_30_days_flag"] = numeric["delivery_days"].gt(30)

    base = source_final * quantity
    gst = numeric["gst_amount"]
    gst_eligible = source_final.ge(0) & quantity_valid & gst.notna()
    rates_match = pd.Series(False, index=out.index)
    for rate in (0.05, 0.12, 0.18):
        expected = base * rate
        rates_match |= (gst - expected).abs().le(pd.concat([
            pd.Series(0.02, index=out.index), expected.abs() * 0.0001
        ], axis=1).max(axis=1))
    out["gst_rate_validation_eligible"] = gst_eligible
    out["gst_rate_mismatch_flag"] = gst_eligible & ~rates_match

    return_base = source_final * quantity
    refund = numeric["refund_amount"]
    refund_eligible = return_norm.eq(True) & source_final.ge(0) & quantity_valid & refund.notna()
    refund_tolerance = pd.concat([pd.Series(0.02, index=out.index), return_base.abs() * 0.03], axis=1).max(axis=1)
    out["refund_amount_mismatch_over_3pct_flag"] = refund_eligible & (refund - return_base).abs().gt(refund_tolerance)
    return out


def _row_digest(values: tuple[Any, ...]) -> tuple[bytes, bytes]:
    payload = json.dumps(values, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.blake2b(payload, digest_size=20).digest(), payload


def _bool_count(series: pd.Series) -> int:
    return int(series.fillna(False).astype(bool).sum())


def _pdf_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def write_simple_pdf(path: Path, lines: list[str]) -> None:
    """Write a small text-only PDF using the built-in PDF 1.4 format."""
    pages = [lines[i:i + 48] for i in range(0, len(lines), 48)] or [["Data Cleaning Report"]]
    objects: list[bytes] = []
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    kids = " ".join(f"{4 + i * 2} 0 R" for i in range(len(pages)))
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>".encode())
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    for i, page_lines in enumerate(pages):
        page_obj = 4 + i * 2
        content_obj = page_obj + 1
        commands = ["BT", "/F1 10 Tf", "50 750 Td", "14 TL"]
        for line in page_lines:
            safe = _pdf_escape(line.encode("ascii", "replace").decode("ascii")[:110])
            commands.append(f"({safe}) Tj T*")
        commands.append("ET")
        stream = "\n".join(commands).encode("latin-1")
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> /Contents {content_obj} 0 R >>".encode())
        objects.append(b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream")
    pdf = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for i, obj in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f"{i} 0 obj\n".encode() + obj + b"\nendobj\n")
    xref = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode())
    pdf.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    path.write_bytes(pdf)


def _setup_logger(path: Path) -> logging.Logger:
    logger = logging.getLogger("data_cleaning")
    logger.setLevel(logging.INFO)
    for old_handler in logger.handlers:
        old_handler.close()
        logger.removeHandler(old_handler)
    path.parent.mkdir(parents=True, exist_ok=True)
    handler = logging.FileHandler(path, mode="w", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
    return logger


def run_pipeline(
    input_path: Path | str = DEFAULT_INPUT,
    output_dir: Path | str = ROOT,
    chunk_size: int = 50000,
    write_parquet: bool = True,
) -> dict[str, Any]:
    """Clean a CSV in bounded chunks. Originals are preserved as source columns."""
    input_path, output_dir = Path(input_path), Path(output_dir)
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if not input_path.is_file():
        raise FileNotFoundError(input_path)
    try:
        import pyarrow as pa  # noqa: F401
        import pyarrow.parquet as pq
    except ImportError:
        if write_parquet:
            raise RuntimeError("Parquet output requires PyArrow. Install requirements.txt or pass --skip-parquet for CSV-only processing.")
        pq = None

    processed_dir = output_dir / "data" / "processed"
    reports_dir = output_dir / "reports"
    logs_dir = output_dir / "logs"
    processed_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)
    logger = _setup_logger(logs_dir / "cleaning.log")
    csv_path = processed_dir / "ecommerce-transactions-cleaned.csv"
    parquet_path = processed_dir / "ecommerce-transactions-cleaned.parquet"
    before_after_path = reports_dir / "data-quality-before-after.csv"
    summary_path = reports_dir / "data-cleaning-summary.csv"
    pdf_path = reports_dir / "data-cleaning-report.pdf"

    fd, sqlite_path = tempfile.mkstemp(prefix="ecom-clean-dedupe-", suffix=".sqlite")
    os.close(fd)
    db = sqlite3.connect(sqlite_path)
    db.execute("PRAGMA journal_mode=OFF")
    db.execute("PRAGMA synchronous=OFF")
    db.execute("PRAGMA temp_store=FILE")
    db.execute("CREATE TABLE seen_rows (digest BLOB PRIMARY KEY, payload BLOB NOT NULL)")
    db.execute("CREATE TABLE seen_ids (transaction_id TEXT PRIMARY KEY)")

    before_rows = after_rows = exact_duplicate_rows = duplicate_ids = 0
    before_missing: Counter[str] = Counter()
    after_missing: Counter[str] = Counter()
    before_flags: Counter[str] = Counter()
    after_flags: Counter[str] = Counter()
    derived_final_count = recalculated_delivery_count = eligible_revenue_count = 0
    original_columns: list[str] | None = None
    parquet_writer = None
    csv_first = True
    logger.info("Starting pipeline input=%s chunk_size=%d", input_path, chunk_size)

    try:
        reader = pd.read_csv(input_path, dtype="string", keep_default_na=False, chunksize=chunk_size)
        for chunk_number, frame in enumerate(reader, start=1):
            if original_columns is None:
                original_columns = list(frame.columns)
                if original_columns != REQUIRED_COLUMNS:
                    missing = set(REQUIRED_COLUMNS) - set(original_columns)
                    if missing:
                        raise ValueError(f"Input missing required columns: {sorted(missing)}")
            before_rows += len(frame)
            for col in original_columns:
                before_missing[col] += int(frame[col].astype("string").str.strip().eq("").sum())
            enriched = clean_frame(frame)
            flag_cols = [c for c in enriched.columns if c.endswith("_flag")]
            for col in flag_cols:
                before_flags[col] += _bool_count(enriched[col])

            keep_mask: list[bool] = []
            new_ids = []
            for values in frame.itertuples(index=False, name=None):
                digest, payload = _row_digest(values)
                existing = db.execute("SELECT payload FROM seen_rows WHERE digest=?", (digest,)).fetchone()
                if existing is not None:
                    if existing[0] == payload:
                        exact_duplicate_rows += 1
                        keep_mask.append(False)
                    else:
                        # Defend against a cryptographic digest collision by retaining it.
                        salted = hashlib.blake2b(payload + str(before_rows).encode(), digest_size=20).digest()
                        db.execute("INSERT INTO seen_rows VALUES (?,?)", (salted, payload))
                        keep_mask.append(True)
                else:
                    db.execute("INSERT INTO seen_rows VALUES (?,?)", (digest, payload))
                    keep_mask.append(True)
                tid = values[original_columns.index("transaction_id")]
                if tid:
                    new_ids.append((tid,))
            id_before = db.total_changes
            db.executemany("INSERT OR IGNORE INTO seen_ids VALUES (?)", new_ids)
            duplicate_ids += len(new_ids) - (db.total_changes - id_before)

            selected = enriched.loc[keep_mask].copy()
            after_rows += len(selected)
            for col in original_columns:
                after_missing[col] += int(selected[col].astype("string").str.strip().eq("").sum())
            for col in flag_cols:
                after_flags[col] += _bool_count(selected[col])
            derived_final_count += int(selected["derived_final_price"].notna().sum())
            recalculated_delivery_count += int(selected["delivery_days_recalculated"].notna().sum())
            eligible_revenue_count += int(selected["derived_revenue_amount"].notna().sum())
            selected.to_csv(csv_path, mode="w" if csv_first else "a", index=False, header=csv_first, quoting=csv.QUOTE_MINIMAL)
            csv_first = False
            if write_parquet:
                import pyarrow as pa
                table = pa.Table.from_pandas(selected, preserve_index=False)
                if parquet_writer is None:
                    parquet_writer = pq.ParquetWriter(parquet_path, table.schema, compression="zstd")
                parquet_writer.write_table(table)
            if chunk_number % 10 == 0:
                db.commit()
                logger.info("Processed chunk=%d raw_rows=%d retained_rows=%d", chunk_number, before_rows, after_rows)
        db.commit()
    finally:
        if parquet_writer is not None:
            parquet_writer.close()
        db.close()
        try:
            os.unlink(sqlite_path)
        except OSError:
            logger.exception("Could not remove temporary deduplication database %s", sqlite_path)

    if before_rows == 0:
        raise ValueError("Input CSV contains no data rows")
    if after_rows != before_rows - exact_duplicate_rows:
        raise AssertionError("Output row count does not match exact duplicate removal count")
    if duplicate_ids != exact_duplicate_rows:
        logger.warning("Repeated transaction IDs (%d) differ from exact duplicate rows (%d)", duplicate_ids, exact_duplicate_rows)

    metrics: list[tuple[str, int, int, str]] = []
    metrics.append(("row_count", before_rows, after_rows, "Exact duplicate rows removed; all other transactions retained"))
    metrics.append(("duplicate_transaction_id_rows", duplicate_ids, 0, "Exact repeated rows removed"))
    metrics.append(("exact_duplicate_rows", exact_duplicate_rows, 0, "One copy retained for each exact row"))
    for col in original_columns or []:
        metrics.append((f"missing:{col}", before_missing[col], after_missing[col], "Preserved; categorical reporting fields use UNKNOWN" if col in CATEGORICAL_COLUMNS else "Preserved; no imputation"))
    for flag in sorted(set(before_flags) | set(after_flags)):
        action = "Flagged; source value preserved"
        if flag in ("final_price_mismatch_flag", "final_price_mismatch_eligible_flag"):
            action = "Flagged; derived_final_price added only when price and discount are valid"
        elif flag == "delivery_before_transaction_flag":
            action = "Flagged; transaction retained; invalid delivery duration left null"
        elif flag == "delivery_days_mismatch_flag":
            action = "Valid delivery duration recalculated in delivery_days_recalculated"
        metrics.append((flag, before_flags[flag], after_flags[flag], action))
    metrics.extend([
        ("derived_final_price_records", before_rows, derived_final_count, "Added derived price only for valid source price and 0-100 discount"),
        ("recalculated_valid_delivery_durations", before_rows, recalculated_delivery_count, "Added date difference only for delivered rows with nonnegative chronology"),
        ("revenue_eligible_records", before_rows, eligible_revenue_count, "Derived amount requires valid price, discount, and positive quantity"),
    ])
    with summary_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["metric", "count", "percent_of_raw_rows", "action"])
        for metric, before, after, action in metrics:
            count = after if metric not in ("row_count", "duplicate_transaction_id_rows", "exact_duplicate_rows") else (after if metric == "row_count" else before)
            writer.writerow([metric, count, f"{count / before_rows * 100:.4f}", action])
    with before_after_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["metric", "before_count", "after_count", "before_percent", "after_percent", "action"])
        for metric, before, after, action in metrics:
            denominator_before = before_rows
            denominator_after = after_rows
            writer.writerow([metric, before, after, f"{before / denominator_before * 100:.4f}", f"{after / denominator_after * 100:.4f}", action])

    report_lines = [
        "Indian E-Commerce Transaction Analysis - Data Cleaning Report",
        f"Input: {input_path}",
        f"Raw rows: {before_rows:,}; retained rows: {after_rows:,}; removed exact duplicates: {exact_duplicate_rows:,}",
        f"Repeated transaction IDs: {duplicate_ids:,}; raw columns: {len(original_columns or [])}",
        f"Input bytes: {input_path.stat().st_size:,}",
        "Original source columns and values are retained; additions are explicitly named derived/flag fields.",
        "Invalid discounts are flagged and preserved; no valid derived price/revenue is produced from them.",
        "Early delivery dates are flagged; transactions retained and recalculated duration left missing.",
        "Missing ratings, payment and loyalty values are preserved; no rating imputation is performed.",
        "Negative shipping/refund/GST values are flagged; they are not replaced with zero.",
        "",
        "Quality metrics (before -> after):",
    ]
    for metric, before, after, _ in metrics:
        report_lines.append(f"{metric}: {before:,} -> {after:,}")
    report_lines.extend([
        "", "Outputs:", str(csv_path), str(summary_path), str(before_after_path),
        str(pdf_path), str(logs_dir / "cleaning.log"),
        f"Parquet written: {'yes' if write_parquet else 'no (CSV-only option)'}",
    ])
    write_simple_pdf(pdf_path, report_lines)
    logger.info("Completed raw_rows=%d retained_rows=%d exact_duplicates=%d", before_rows, after_rows, exact_duplicate_rows)
    for handler in logger.handlers:
        handler.close()
        logger.removeHandler(handler)
    return {
        "input_rows": before_rows,
        "output_rows": after_rows,
        "exact_duplicate_rows_removed": exact_duplicate_rows,
        "duplicate_transaction_id_rows": duplicate_ids,
        "derived_final_price_records": derived_final_count,
        "recalculated_delivery_durations": recalculated_delivery_count,
        "revenue_eligible_records": eligible_revenue_count,
        "csv_path": str(csv_path),
        "parquet_path": str(parquet_path) if write_parquet else None,
        "summary_path": str(summary_path),
        "before_after_path": str(before_after_path),
        "pdf_path": str(pdf_path),
        "log_path": str(logs_dir / "cleaning.log"),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT, help="Source CSV (read-only)")
    parser.add_argument("--output-dir", type=Path, default=ROOT, help="Root under which data/processed, reports and logs are created")
    parser.add_argument("--chunk-size", type=int, default=50000, help="Pandas CSV chunk size (default: 50000)")
    parser.add_argument("--skip-parquet", action="store_true", help="Write CSV and reports only if PyArrow is unavailable")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        result = run_pipeline(args.input, args.output_dir, args.chunk_size, not args.skip_parquet)
    except Exception as exc:
        logging.getLogger("data_cleaning").exception("Pipeline failed: %s", exc)
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())



