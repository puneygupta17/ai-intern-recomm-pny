# Spikes

Throwaway experiments that answer a single feasibility question. They are **not** part of the application.

## feasibility_spike.py (Phase 2)

**Question:** can `all-MiniLM-L6-v2` on a laptop CPU embed a student profile and rank 1,000 internships fast enough for NFR-01 (< 2 s at p95), and does it work offline once downloaded?

**Data:** 1,000 **synthetic** internship texts and 100 synthetic profiles, built from templates (seed 42). They are not the Phase 4 dataset.

**Run** (Python 3.11 venv):

```bash
pip install sentence-transformers==6.3.0 torch==2.15.0 numpy==2.4.6 psutil==7.2.2
python ml/spikes/feasibility_spike.py        # all threads; downloads the model (~87 MB) the first time
HF_HUB_OFFLINE=1 python ml/spikes/feasibility_spike.py 1   # 1 thread, no network
```

The results from 8 Dec 2026 are recorded in `docs/02_analysis.md` §2.1.
