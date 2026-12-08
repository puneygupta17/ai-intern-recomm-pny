"""Phase 2 technical-feasibility spike. Throwaway code; uses SYNTHETIC template text."""
import sys
import time
import random
import statistics
import platform
import numpy as np
import psutil
import torch
from sentence_transformers import SentenceTransformer

threads = int(sys.argv[1]) if len(sys.argv) > 1 else torch.get_num_threads()
torch.set_num_threads(threads)
rng = random.Random(42)
SKILLS = ["Python","SQL","React","JavaScript","Java","C++","Machine Learning","Deep Learning","Docker",
          "AWS","Figma","Excel","Pandas","NLP","Django","FastAPI","Node.js","Git","Tableau","Kotlin"]
ROLES = ["Web Developer","Data Analyst","ML Engineer","Backend Developer","UI/UX Designer","Android Developer"]
def internship(i):
    s = rng.sample(SKILLS, 5)
    return f"{rng.choice(ROLES)} intern. Work on real projects using {', '.join(s[:3])}. Nice to have: {', '.join(s[3:])}."
def profile():
    s = rng.sample(SKILLS, 4)
    return f"Student skilled in {', '.join(s)}. Interested in {rng.choice(ROLES).lower()} roles."

proc = psutil.Process()
t0 = time.perf_counter()
model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2", device="cpu")
load_s = time.perf_counter() - t0

docs = [internship(i) for i in range(1000)]
t0 = time.perf_counter()
E = model.encode(docs, batch_size=64, normalize_embeddings=True, convert_to_numpy=True)
encode_all_s = time.perf_counter() - t0

lat = []
for _ in range(100):
    t0 = time.perf_counter()
    q = model.encode([profile()], normalize_embeddings=True, convert_to_numpy=True)[0]
    sims = (E @ q + 1) / 2                      # cosine -> [0,1]
    top = np.argpartition(-sims, 10)[:10]
    top = top[np.argsort(-sims[top])]
    lat.append((time.perf_counter() - t0) * 1000)
lat.sort()
print(f"machine={platform.machine()} torch={torch.__version__} threads={threads}")
print(f"embedding_dim={E.shape[1]}  matrix_MB={E.nbytes/1e6:.2f}")
print(f"model_load_s={load_s:.2f}")
print(f"encode_1000_internships_s={encode_all_s:.2f}")
print(f"per_request_ms p50={statistics.median(lat):.1f} p95={lat[94]:.1f} max={lat[-1]:.1f}")
print(f"process_rss_MB={proc.memory_info().rss/1e6:.0f}")
