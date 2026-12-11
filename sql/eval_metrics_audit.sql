-- BigQuery Analytical View: Prompt Version Regression & Hallucination Audit
-- Source: data/eval_results.csv ingested into analytics.llm_eval_logs

SELECT
  prompt_version,
  COUNT(*) AS total_evaluations,
  ROUND(AVG(CAST(json_parseable AS INT64)) * 100, 1) AS json_parse_rate_pct,
  ROUND(AVG(CAST(schema_valid AS INT64)) * 100, 1) AS strict_schema_validity_pct,
  ROUND(SUM(matched_fields) / SUM(total_fields) * 100, 1) AS field_level_accuracy_pct,
  ROUND(AVG(CAST(hallucinated_metric AS INT64)) * 100, 1) AS hallucination_rate_pct
FROM
  `analytics.llm_eval_logs`
GROUP BY
  prompt_version
ORDER BY
  prompt_version ASC;