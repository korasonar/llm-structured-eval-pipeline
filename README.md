# LLM Structured Evaluation & Hallucination Audit Pipeline

Deterministic prompt engineering and automated evaluation framework for extracting structured macroeconomic and crypto market signals from unstructured financial briefs into strict JSON schemas.

## Architecture Overview

```text
[Unstructured Market Briefs (.jsonl)]
               │
               ├──► [Prompt v1: Baseline] ──────► [Outputs v1] ──┐
               │                                                 ├──► [src/evaluator.py] ──► [eval_results.csv] ──► [BigQuery Audit]
               └──► [Prompt v2: Deterministic] ─► [Outputs v2] ──┘
                                                       ▲
                                        [data/ground_truth.json]
```

## Benchmark Results (`v1` Baseline vs. `v2` Deterministic Contract)

Evaluated across 5 multi-regime market briefs (`25` total target fields):

| Metric | Prompt `v1` (Baseline) | Prompt `v2` (Deterministic) | Delta |
| :--- | :---: | :---: | :---: |
| **Strict JSON Schema Validity** | 60.0% (3/5) | **100.0% (5/5)** | **+40.0%** |
| **Field-Level Exact Match** | 72.0% (18/25) | **100.0% (25/25)** | **+28.0%** |
| **Numerical Hallucination Rate** | 20.0% (1/5) | **0.0% (0/5)** | **-20.0%** |

### Key Failure Modes Eliminated in `v2`
1. **Markdown Fence Leakage:** Eliminated `'```json'` wrappers that break downstream `json.loads()` ingestion parsers.
2. **Enum Drift:** Constrained sentiment labels strictly to `["BULLISH", "BEARISH", "NEUTRAL"]`.
3. **Null-Value Hallucination:** Enforced explicit `null` fallback when source text lacks quantitative price/rate figures.

## Quickstart (Zero External Dependencies)

Requires Python 3.10+ standard library:

```bash
git clone [https://github.com/korasonar/llm-structured-eval-pipeline.git](https://github.com/korasonar/llm-structured-eval-pipeline.git)
cd llm-structured-eval-pipeline
python src/evaluator.py
```

Running the evaluator audits both prompt versions against `data/ground_truth.json`, prints the comparative benchmark table, and writes row-level audit telemetry to `data/eval_results.csv` for ingestion into Google BigQuery (`sql/eval_metrics_audit.sql`).