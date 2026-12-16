# Annotation and evaluation protocol

The included 20-episode pilot validates ingestion and the interface. It is deliberately storage-efficient and is not a representative evaluation sample. Failure task fields in the examined release are empty. Do not infer task intent from a filename, outcome, or a plausible-looking video.

1. Export a review worksheet: `robomind review --csv artifacts/review.csv`.
2. Inspect recordings without looking at source labels or model predictions. Use a separate media player when annotating outcomes; the application explicitly displays source labels and is intended for exploration. Obtain task intent from original metadata or a reliable annotation. If intent is uncertain, leave the task blank and label `unknown`.
3. Enter `success`, `failure`, or `unknown`, reviewer ID, notes, and verified task instruction. Success means the intended terminal state is visibly achieved; recovery during the attempt does not automatically make it a failure. An occluded or ambiguous ending is unknown.
4. Apply: `robomind review --csv artifacts/review.csv --apply`. Source labels remain unchanged. A changed task invalidates its cached episode analysis.
5. Curate 300 episodes from multiple independent sessions; aim for 150 reviewed successes and 150 reviewed failures. Use `ingest --selection artifacts/selection.json --max-gb 20` only on a machine with enough disk. Selection format: `[{"outcome":"success","episode_index":0}, ...]`. Source snapshot revisions are frozen on first import.
6. Run analysis and evaluation only after annotation. At least 30 reviewed episodes and five session groups are required mechanically; this floor is for pipeline operation, not strong scientific conclusions. The intended benchmark is 300.

Do not change the held-out split after inspecting test results. For a new dataset or annotation version, create a new experiment directory and describe the change. The session grouping uses collection organization, collector identifier, and recording date from the source UUID; this is a conservative proxy, not a verified scene ID. Check for repeated scenes across dates before publishing results. Foundation-model training overlap is unknown.

For search, write 40 queries from viewing the corpus before inspecting retrieval rankings (10 development, 30 test). Judge the union of the top results from BM25 and semantic search: 0 irrelevant, 1 partly relevant, 2 strongly relevant. Store query/split/relevance records as described in `web/scripts/evaluate-search.mjs`. Unjudged top-five results cause evaluation to stop. Report pooled nDCG@5 and Hit@5, not exhaustive Recall@5.

Explanation audit: select 30 held-out episodes using seed 42. Record whether every observation is supported, timestamps identify the cited sampled frame, hypotheses are distinguished from facts, and the model abstains when evidence is insufficient. Report unsupported-claim rate with numerator and denominator. Anomaly audit: inspect top 20 test-set anomaly scores plus 20 seeded random test episodes. Never label all statistical anomalies as task failures.
