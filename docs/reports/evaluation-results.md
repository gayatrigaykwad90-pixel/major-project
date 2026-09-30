# Evaluation results

All figures below are reproduced from the repository's own snapshots and algorithms.

```bash
cd backend
alembic upgrade head
python -m scripts.seed_database
python -m scripts.export_catalogue   # refreshes data/ snapshots
cd ../ml/notebooks && jupyter notebook evaluation.ipynb   # run all cells
```

Metrics come from `ml/evaluation/`; the algorithms under test are the same modules the API
serves (`backend/app/algorithms`, `backend/app/ai/skill_extraction`).

## Skill extraction

Deterministic matching (canonical names and aliases) over a hand-labelled set of three resume
sentences containing 8 target skills, using the canonical catalogue in `data/processed/skills.json`.

| Metric | Value |
| --- | --- |
| Precision | 1.00 |
| Recall | 1.00 |
| F1 | 1.00 |
| Coverage | 1.00 |

The alias vocabulary does the work: `MS Excel`, `statistical analysis` and `REST` resolve to canonical
skills, and no sentence produced a spurious skill.

## Recommendation ranking

Demo learner (Python and Statistics evidence) against the *Data Analyst* requirements, ranked over the
seeded three-resource catalogue. Judgement rule: a resource is relevant when it covers at least one
unmet requirement with importance ≥ 0.8, graded by how many such requirements it covers.

| Metric | Value |
| --- | --- |
| Precision@1 / Recall@1 | 1.00 / 1.00 |
| Precision@2 / Recall@2 | 0.50 / 1.00 |
| MRR | 1.00 |
| NDCG@2 | 1.00 |
| Catalogue coverage | 0.33 |

Only `Applied Data Analysis` covers the learner's high-importance gaps (SQL, Pandas, Statistics, Data
Visualization); the other two catalogued courses target different careers, so `precision@2` is capped
by the catalogue rather than by the ranking.

## Learning path

`app.algorithms.learning_path.plan` over the same gaps with the seeded prerequisite graph.

| Metric | Value |
| --- | --- |
| Goal coverage | 1.00 |
| Prerequisite ordering | 1.00 |
| Duplicate rate | 0.00 |

Five steps (`SQL → Pandas → ETL → Statistics → Data Visualization`) with 6 in-path prerequisite edges,
all ordered prerequisite-first.

## Limitations

- The labelled extraction set and the relevance judgement are small and hand-made rather than
  human-annotated ground truth, so treat the scores as regression checks, not research quality.
- One learner and one career are evaluated; the demo catalogue holds three resources.
- Semantic matching through `sentence-transformers` is optional and excluded here, so these figures
  describe the deterministic path that always runs.
