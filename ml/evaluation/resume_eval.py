"""Resume skill-extraction evaluation on SYNTHETIC resume PDFs (FR-E-09, NFR-03).

    python -m evaluation.resume_eval

Builds 60 PDF resumes from synthetic students' hidden true skills. Skill names are written in noisy
forms (aliases, case variants), mixed with distractor sentences that contain English look-alikes
("I excel at...", "Go-getter", initials). Runs the real pipeline (pdfplumber → SkillMatcher) and reports
micro precision / recall / F1 and per-resume latency.

LIMITATION: the resumes are generated from the same dictionary the matcher uses, so recall is
optimistic. Real, hand-checked resumes are needed for a realistic figure (pending; see 04_evaluation.md).
"""

from __future__ import annotations

import json
import statistics
import time

import numpy as np
import pandas as pd
from fpdf import FPDF

from datagen.generate import OUT_DIR, Generator
from datagen.reference import REPO_ROOT, load_reference
from recsys.resume import extract_pdf_text

N_RESUMES, SEED = 60, 11
TEMPLATES = ["Built a project using {s}.", "Coursework and labs in {s}.", "Internship work involved {s}.",
             "Technical skills: {s}.", "Hackathon prototype developed with {s}."]
DISTRACTORS = ["I excel at working under pressure and meeting deadlines.", "Go-getter with a positive attitude.",
               "Reference available on request from Prof. R.Sharma.", "Secured grade A in mathematics and grade C in drawing.",
               "Hobbies: cricket, travel, reading novels.", "Volunteered to teach children at a local NGO.",
               "Swift learner who adapts to new environments.", "Won second prize in the inter-college quiz."]


def _pdf(lines: list[str]) -> bytes:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=10)
    for line in lines:
        pdf.multi_cell(0, 6, line, new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())


def main() -> dict:
    ref = load_reference()
    matcher = ref.matcher()
    gen = Generator()
    gen.rng = np.random.default_rng(SEED)
    rng = gen.rng
    students = pd.read_csv(OUT_DIR / "students.csv")
    rows = students.sample(N_RESUMES, random_state=SEED)
    tp = fp = fn = 0
    lat, pages = [], []
    for row in rows.itertuples():
        truth = {int(p.split(":")[0]) for p in row.hidden_true_skills.split("|")}
        names = [gen.raw_name(ref.skills[s], allow_typo=False)[0] for s in sorted(truth)]
        rng.shuffle(names)
        lines = ["Candidate profile (synthetic)", "Education: undergraduate student."]
        for k in range(0, len(names), 3):
            lines.append(str(rng.choice(TEMPLATES)).format(s=", ".join(names[k:k + 3])))
        lines += list(rng.choice(DISTRACTORS, 3, replace=False))
        rng.shuffle(lines[2:])
        data = _pdf(lines)
        t0 = time.perf_counter()
        text = extract_pdf_text(data)
        found = matcher.extract(text.text)
        lat.append((time.perf_counter() - t0) * 1000)
        pages.append(text.page_count)
        tp += len(found & truth)
        fp += len(found - truth)
        fn += len(truth - found)
    p, r = tp / (tp + fp), tp / (tp + fn)
    lat.sort()
    out = {"synthetic": True, "resumes": N_RESUMES, "true_skills": tp + fn, "tp": tp, "fp": fp, "fn": fn,
           "precision": p, "recall": r, "f1": 2 * p * r / (p + r),
           "latency_ms_p50": statistics.median(lat), "latency_ms_max": lat[-1], "pages_max": max(pages)}
    (REPO_ROOT / "ml" / "evaluation" / "results" / "resume_eval.json").write_text(json.dumps(out, indent=2))
    return out


if __name__ == "__main__":
    print(json.dumps(main(), indent=2))
