import csv
import json
from pathlib import Path
from typing import Any

ALLOWED_ENUMS = {
    "asset": {"BTC", "ETH", "USDT", "MACRO"},
    "signal_type": {"PRICE_ACTION", "ONCHAIN_FLOW", "MACRO_POLICY", "LIQUIDITY"},
    "sentiment": {"BULLISH", "BEARISH", "NEUTRAL"},
}

REQUIRED_FIELDS = [
    "asset",
    "signal_type",
    "sentiment",
    "key_metric_value",
    "has_explicit_number",
]


def load_jsonl(filepath: Path) -> dict[str, str]:
    records: dict[str, str] = {}
    with filepath.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                row = json.loads(line)
                records[row["id"]] = row["raw_output"]
    return records


def validate_schema(parsed: Any) -> bool:
    if not isinstance(parsed, dict):
        return False
    if set(parsed.keys()) != set(REQUIRED_FIELDS):
        return False
    for field, allowed in ALLOWED_ENUMS.items():
        if parsed.get(field) not in allowed:
            return False
    if not isinstance(parsed.get("has_explicit_number"), bool):
        return False
    metric = parsed.get("key_metric_value")
    if metric is not None and not isinstance(metric, (int, float)):
        return False
    return True


def evaluate_version(
    version_tag: str,
    outputs: dict[str, str],
    ground_truth: dict[str, dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, float]]:
    rows: list[dict[str, Any]] = []
    valid_schemas = 0
    matched_fields = 0
    hallucinations = 0
    total_records = len(ground_truth)
    total_fields = total_records * len(REQUIRED_FIELDS)

    for brief_id, expected in ground_truth.items():
        raw = outputs.get(brief_id, "")
        try:
            parsed = json.loads(raw)
            parseable = True
        except json.JSONDecodeError:
            parsed = None
            parseable = False

        schema_valid = parseable and validate_schema(parsed)
        if schema_valid:
            valid_schemas += 1

        record_matches = 0
        hallucinated = False

        if parseable and isinstance(parsed, dict):
            for field in REQUIRED_FIELDS:
                if parsed.get(field) == expected.get(field):
                    record_matches += 1
            if (
                expected.get("key_metric_value") is None
                and parsed.get("key_metric_value") is not None
            ):
                hallucinated = True

        if hallucinated:
            hallucinations += 1

        matched_fields += record_matches
        rows.append(
            {
                "prompt_version": version_tag,
                "brief_id": brief_id,
                "json_parseable": parseable,
                "schema_valid": schema_valid,
                "matched_fields": record_matches,
                "total_fields": len(REQUIRED_FIELDS),
                "hallucinated_metric": hallucinated,
            }
        )

    summary = {
        "schema_validity_pct": round((valid_schemas / total_records) * 100, 1),
        "field_accuracy_pct": round((matched_fields / total_fields) * 100, 1),
        "hallucination_rate_pct": round((hallucinations / total_records) * 100, 1),
    }
    return rows, summary


def main() -> None:
    base_dir = Path(__file__).resolve().parent.parent
    data_dir = base_dir / "data"

    ground_truth = json.loads((data_dir / "ground_truth.json").read_text(encoding="utf-8"))
    outputs_v1 = load_jsonl(data_dir / "model_outputs_v1.jsonl")
    outputs_v2 = load_jsonl(data_dir / "model_outputs_v2.jsonl")

    rows_v1, summary_v1 = evaluate_version("v1_baseline", outputs_v1, ground_truth)
    rows_v2, summary_v2 = evaluate_version("v2_deterministic", outputs_v2, ground_truth)

    all_rows = rows_v1 + rows_v2
    output_csv = data_dir / "eval_results.csv"

    with output_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
        writer.writeheader()
        writer.writerows(all_rows)

    print("=== LLM Structured Evaluation Benchmark ===")
    print(f"v1_baseline      -> {summary_v1}")
    print(f"v2_deterministic -> {summary_v2}")
    print(f"Audit log written to: {output_csv}")


if __name__ == "__main__":
    main()