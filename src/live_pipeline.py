import csv
import json
import os
import re
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from evaluator import validate_schema

RSS_FEEDS = [
    "https://www.coindesk.com/arc/outboundfeeds/rss/",
    "https://cointelegraph.com/rss",
]

FALLBACK_BRIEFS = [
    "Bitcoin spot ETF net inflows reached 310 million USD as institutional demand accelerated.",
    "Federal Reserve officials signaled patience on rate cuts amid persistent services inflation.",
    "Ethereum layer-2 transaction volume hit a new monthly high across major rollups.",
]

GEMINI_MODELS = ["gemini-2.5-flash", "gemini-2.0-flash"]


def fetch_market_briefs(limit: int = 3) -> tuple[list[str], str]:
    headers = {"User-Agent": "Mozilla/5.0 (compatible; KorasonarEvalBot/1.0)"}
    for url in RSS_FEEDS:
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=12) as resp:
                xml_bytes = resp.read()
            root = ET.fromstring(xml_bytes)
            briefs: list[str] = []
            for item in root.findall(".//item"):
                title = (item.findtext("title") or "").strip()
                desc = re.sub(r"<[^>]+>", "", (item.findtext("description") or "")).strip()
                combined = f"{title}. {desc}".strip()
                if combined:
                    briefs.append(combined[:450])
                if len(briefs) >= limit:
                    return briefs, "LIVE_RSS"
        except Exception:
            continue
    return FALLBACK_BRIEFS[:limit], "FALLBACK_SAMPLE"


def call_gemini(prompt_text: str, api_key: str) -> tuple[str, str]:
    payload = {
        "contents": [{"parts": [{"text": prompt_text}]}],
        "generationConfig": {
            "temperature": 0.0,
            "maxOutputTokens": 256,
        },
    }
    data = json.dumps(payload).encode("utf-8")

    for model in GEMINI_MODELS:
        endpoint = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent?key={api_key}"
        )
        req = urllib.request.Request(
            endpoint,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            text = body["candidates"][0]["content"]["parts"][0]["text"].strip()
            return text, model
        except urllib.error.HTTPError as e:
            if e.code == 404:
                continue
            raise
    raise RuntimeError("No available Gemini model responded successfully.")


def parse_strict_json(raw_text: str) -> tuple[bool, dict[str, Any] | None]:
    try:
        parsed = json.loads(raw_text)
        return True, parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text.strip())
        try:
            parsed = json.loads(cleaned)
            return False, parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return False, None


def main() -> None:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise EnvironmentError("Missing GEMINI_API_KEY environment variable.")

    base_dir = Path(__file__).resolve().parent.parent
    contract_template = (base_dir / "prompts" / "v2_deterministic.txt").read_text(
        encoding="utf-8"
    )
    output_csv = base_dir / "data" / "live_audit_log.csv"

    briefs, source_type = fetch_market_briefs(limit=3)
    run_ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    fieldnames = [
        "run_timestamp_utc",
        "model_name",
        "source_type",
        "brief_excerpt",
        "raw_json_strict",
        "schema_valid",
        "asset",
        "signal_type",
        "sentiment",
        "key_metric_value",
        "has_explicit_number",
    ]

    file_exists = output_csv.exists()
    rows_written = 0

    with output_csv.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if not file_exists:
            writer.writeheader()

        for brief in briefs:
            prompt = contract_template.replace("{{input_text}}", brief)
            raw_output, model_used = call_gemini(prompt, api_key)
            strict_ok, parsed = parse_strict_json(raw_output)
            schema_ok = parsed is not None and validate_schema(parsed)

            writer.writerow(
                {
                    "run_timestamp_utc": run_ts,
                    "model_name": model_used,
                    "source_type": source_type,
                    "brief_excerpt": brief[:120],
                    "raw_json_strict": strict_ok,
                    "schema_valid": schema_ok,
                    "asset": parsed.get("asset") if parsed else "INVALID",
                    "signal_type": parsed.get("signal_type") if parsed else "INVALID",
                    "sentiment": parsed.get("sentiment") if parsed else "INVALID",
                    "key_metric_value": parsed.get("key_metric_value") if parsed else None,
                    "has_explicit_number": parsed.get("has_explicit_number") if parsed else False,
                }
            )
            rows_written += 1

    print(f"Completed {rows_written} live evaluations from {source_type} at {run_ts}.")


if __name__ == "__main__":
    main()