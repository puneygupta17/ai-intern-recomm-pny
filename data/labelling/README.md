# Human relevance labelling

`labelling_sheet.csv` holds **600 pairs**: 30 student profiles × 20 internships each. The profiles and internships are **synthetic**; the judgements you collect will be **real**. Keep the two kinds of results separate in the report.

## What to give raters

Give each rater a copy of **`labelling_sheet.csv` only**. Do **not** share `labelling_key.csv`, which records which internships the recommender chose and which were random.

Aim for **at least 2 raters**, so agreement between them can be measured. Expect about 60–90 minutes per rater. Raters can split the work across sessions.

## Instructions for raters

> For each row, read the student profile and the internship. Ask yourself: *"If I were this student, how relevant would this internship be to me?"* Enter a whole number in `relevance_0_to_3`:
>
> | Score | Meaning |
> |---|---|
> | 0 | Not relevant: wrong field, or the student clearly lacks the skills |
> | 1 | Somewhat relevant: related field, but a weak fit |
> | 2 | Relevant: a reasonable fit that the student might apply to |
> | 3 | Highly relevant: a strong fit that the student would very likely apply to |
>
> Judge the fit only. Don't try to guess which internships a computer picked. Use `notes` for anything unclear. Leave a cell blank if you can't judge.

## Scoring (after labels come back)

```bash
cd ml
python -m evaluation.labelling score ../data/labelling/rater1.csv ../data/labelling/rater2.csv
```

This writes `ml/evaluation/results/human_labels.json`, which contains:
- **Agreement:** quadratic-weighted Cohen's kappa for each pair of raters.
- **Per model:** NDCG@10 and Precision@5 (relevant = mean score ≥ 2), after each model re-ranks every student's 20-item pool.

Until real labels exist, `04_evaluation.md` §7 stays **pending**. No human-labelled numbers are estimated or simulated.
