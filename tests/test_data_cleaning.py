import csv
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from scripts.data_cleaning import REQUIRED_COLUMNS, clean_frame, run_pipeline


def row(**overrides):
    values = {
        "transaction_id": "TXN_0000000001", "user_id": "12345", "product_id": "PID_123456",
        "product_category": "Electronics", "sub_category": "Mobile", "product_price": "100",
        "discount_percent": "10", "final_price": "90", "quantity": "2",
        "transaction_date": "2024-01-01", "payment_mode": "UPI", "order_status": "Completed",
        "delivery_date": "2024-01-04 00:00:00", "delivery_days": "3", "return_flag": "0",
        "return_reason": "", "return_date": "", "seller_rating": "4.5", "customer_rating": "4",
        "buyer_state": "MH", "seller_state": "KA", "customer_segment": "Standard", "gst_amount": "10.8",
        "shipping_cost": "0", "refund_amount": "", "device_type": "Mobile", "browser_type": "Chrome",
        "session_duration_min": "10", "has_reviews": "1", "loyalty_member": "Yes",
    }
    values.update(overrides)
    return values


class CleanFrameTests(unittest.TestCase):
    def test_invalid_discount_preserved_but_not_used_for_price_or_revenue(self):
        source = row(discount_percent="120", final_price="-18")
        cleaned = clean_frame(pd.DataFrame([source]))
        rec = cleaned.iloc[0]
        self.assertEqual(rec["discount_percent"], "120")
        self.assertTrue(rec["discount_above_100_flag"])
        self.assertTrue(rec["final_price_mismatch_flag"])
        self.assertFalse(rec["final_price_mismatch_eligible_flag"])
        self.assertTrue(pd.isna(rec["derived_final_price"]))
        self.assertTrue(pd.isna(rec["derived_revenue_amount"]))
        self.assertTrue(rec["final_price_invalid_flag"])

    def test_recomputes_only_valid_delivery_and_preserves_missing_ratings(self):
        source = row(delivery_date="2023-12-31 00:00:00", delivery_days="3", seller_rating="", payment_mode="", loyalty_member="")
        cleaned = clean_frame(pd.DataFrame([source]))
        rec = cleaned.iloc[0]
        self.assertTrue(rec["delivery_before_transaction_flag"])
        self.assertTrue(rec["delivery_days_mismatch_flag"])
        self.assertTrue(pd.isna(rec["delivery_days_recalculated"]))
        self.assertEqual(rec["seller_rating"], "")
        self.assertTrue(pd.isna(rec["seller_rating_numeric"]))
        self.assertEqual(rec["payment_mode_reporting"], "UNKNOWN")
        self.assertEqual(rec["loyalty_member_reporting"], "UNKNOWN")

    def test_mismatch_and_negative_financial_fields_are_flagged_without_overwrite(self):
        source = row(final_price="88", shipping_cost="-5", refund_amount="-1", gst_amount="-2")
        cleaned = clean_frame(pd.DataFrame([source]))
        rec = cleaned.iloc[0]
        self.assertTrue(rec["final_price_mismatch_flag"])
        self.assertEqual(rec["final_price"], "88")
        self.assertTrue(rec["negative_shipping_cost_flag"])
        self.assertTrue(rec["negative_refund_flag"])
        self.assertTrue(rec["negative_gst_flag"])

    def test_mixed_date_formats_parse_and_categories_normalize_additively(self):
        source = row(transaction_date="01/02/2024", delivery_date="04-02-2024", payment_mode=" upi ")
        cleaned = clean_frame(pd.DataFrame([source]))
        rec = cleaned.iloc[0]
        self.assertEqual(rec["payment_mode"], " upi ")
        self.assertEqual(rec["payment_mode_normalized"], "UPI")
        self.assertFalse(rec["transaction_date_parse_invalid_flag"])
        self.assertEqual(rec["delivery_days_recalculated"], 3)


class PipelineTests(unittest.TestCase):
    def test_pipeline_deduplicates_exact_rows_and_writes_csv_reports_and_pdf(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            input_path = root / "fixture.csv"
            records = [row(), row(), row(transaction_id="TXN_0000000002", delivery_date="", delivery_days="", payment_mode="")]
            with input_path.open("w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=REQUIRED_COLUMNS)
                writer.writeheader()
                writer.writerows(records)
            result = run_pipeline(input_path, root / "out", chunk_size=2, write_parquet=False)
            self.assertEqual(result["input_rows"], 3)
            self.assertEqual(result["output_rows"], 2)
            self.assertEqual(result["exact_duplicate_rows_removed"], 1)
            output = pd.read_csv(result["csv_path"], dtype="string", keep_default_na=False)
            self.assertEqual(len(output), 2)
            self.assertEqual(output["transaction_id"].nunique(), 2)
            self.assertTrue(Path(result["summary_path"]).is_file())
            self.assertTrue(Path(result["before_after_path"]).is_file())
            pdf = Path(result["pdf_path"]).read_bytes()
            self.assertTrue(pdf.startswith(b"%PDF-1.4"))
            self.assertTrue(pdf.endswith(b"%%EOF\n"))
            self.assertTrue(Path(result["log_path"]).is_file())


if __name__ == "__main__":
    unittest.main()

