"""Calibrate the empirical minimal cosine similarity between unrelated jobs.

Why this experiment exists:
    Dense embedding models (like mxbai-embed-large-v1) are anisotropic — even two
    completely unrelated job postings rarely have cosine similarity 0.0; they typically
    bottom out around 0.25–0.45. Measuring that empirical floor lets the dashboard scale
    its vertical fit bar accurately across [MIN_COSINE_SIMILARITY, 1.0].

What this script measures:
    1. Pairwise document-to-document cosine similarities across a curated 16-role
       cross-domain benchmark formatted via JobEmbeddingDocument.
    2. Cross-domain query-to-document cosine similarities (using embed_query, which
       applies the model's search prefix) between unrelated search queries and jobs.
    3. Pairwise cosine similarities across your real indexed applications in
       local_data/applications_semantic.db (if present).

Usage:
    python scripts/calibrate_min_cosine.py
    python scripts/calibrate_min_cosine.py --dry-run
    python scripts/calibrate_min_cosine.py --percentile 1
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from src.agent import EmbeddingConfig, create_embedder  # noqa: E402
from src.config import settings  # noqa: E402
from src.models import JobEmbeddingDocument  # noqa: E402

FRONTEND_CONFIG_PATH = REPO_ROOT / "frontend" / "src" / "semanticConfig.js"

# Curated maximally diverse jobs across unrelated industries & skill domains
BENCHMARK_JOBS: list[JobEmbeddingDocument] = [
    JobEmbeddingDocument(
        company="Goldman Sachs",
        role="Quantitative Equity Derivatives Strategist",
        short_role_description="Stochastic calculus, systematic volatility modeling, C++ and Python pricing",
        short_company_description="Global investment bank and securities firm",
        city={"New York, NY"},
        work_type="On-site",
    ),
    JobEmbeddingDocument(
        company="Anthropic",
        role="AI Alignment Research Scientist",
        short_role_description="Large language model safety, mechanistic interpretability, reinforcement learning",
        short_company_description="Frontier artificial intelligence safety research lab",
        city={"San Francisco, CA"},
        work_type="Hybrid",
    ),
    JobEmbeddingDocument(
        company="ERCOT",
        role="Power Market Modeling Analyst",
        short_role_description="Locational marginal pricing, grid dispatch optimization, renewable forecasting",
        short_company_description="Texas electric grid reliability operator",
        city={"Austin, TX"},
        work_type="Hybrid",
    ),
    JobEmbeddingDocument(
        company="Children's Hospital",
        role="Pediatric Intensive Care Registered Nurse",
        short_role_description="Bedside critical care, IV medication administration, family patient support",
        short_company_description="Non-profit pediatric acute care medical center",
        city={"Boston, MA"},
        work_type="On-site",
    ),
    JobEmbeddingDocument(
        company="La Boulangerie",
        role="Head Pastry Chef",
        short_role_description="Laminated viennoiserie, sourdough fermentation, early morning baking operations",
        short_company_description="Artisanal French bakery and cafe",
        city={"Chicago, IL"},
        work_type="On-site",
    ),
    JobEmbeddingDocument(
        company="Swift Freight Logistics",
        role="Long-Haul CDL Class A Truck Driver",
        short_role_description="Interstate flatbed freight transport, DOT log compliance, pre-trip inspections",
        short_company_description="Regional commercial trucking and freight carrier",
        city={"Dallas, TX"},
        work_type="On-site",
    ),
    JobEmbeddingDocument(
        company="Lincoln High School",
        role="Orchestra and Music Theory Teacher",
        short_role_description="High school string ensemble instruction, concert preparation, curriculum grading",
        short_company_description="Public secondary school district",
        city={"Denver, CO"},
        work_type="On-site",
    ),
    JobEmbeddingDocument(
        company="Apex Mechanical Services",
        role="Licensed Commercial Master Plumber",
        short_role_description="Copper piping installation, boiler maintenance, municipal building code compliance",
        short_company_description="Commercial HVAC and plumbing contractor",
        city={"Seattle, WA"},
        work_type="On-site",
    ),
    JobEmbeddingDocument(
        company="Woods Hole Oceanographic",
        role="Marine Coral Reef Biologist",
        short_role_description="SCUBA field sampling, ocean acidification lab assays, ecological fieldwork",
        short_company_description="Marine science research institution",
        city={"Falmouth, MA"},
        work_type="On-site",
    ),
    JobEmbeddingDocument(
        company="Baker & Partners LLP",
        role="Family Law Litigation Attorney",
        short_role_description="Divorce mediation, child custody court filings, client courtroom representation",
        short_company_description="Boutique family and estate law firm",
        city={"Atlanta, GA"},
        work_type="Hybrid",
    ),
    JobEmbeddingDocument(
        company="Heartland Grain Farms",
        role="Precision Agriculture Equipment Operator",
        short_role_description="Combine harvester operation, seasonal planting, irrigation and soil upkeep",
        short_company_description="Family-owned row crop agricultural operation",
        city={"Des Moines, IA"},
        work_type="On-site",
    ),
    JobEmbeddingDocument(
        company="Nordic Salon Studio",
        role="Senior Hair Stylist and Colorist",
        short_role_description="Balayage hair coloring, precision haircuts, salon client consultations",
        short_company_description="Full-service hair and beauty salon",
        city={"Miami, FL"},
        work_type="On-site",
    ),
    JobEmbeddingDocument(
        company="Metro Dental Care",
        role="Registered Dental Hygienist",
        short_role_description="Prophylaxis cleanings, dental X-rays, periodontal charting and patient education",
        short_company_description="Neighborhood outpatient dental clinic",
        city={"Phoenix, AZ"},
        work_type="On-site",
    ),
    JobEmbeddingDocument(
        company="Summit Veterinary Clinic",
        role="Small Animal Veterinarian",
        short_role_description="Canine and feline surgical care, vaccinations, diagnostic ultrasound exams",
        short_company_description="Companion animal veterinary hospital",
        city={"Portland, OR"},
        work_type="On-site",
    ),
    JobEmbeddingDocument(
        company="Civic Urban Parks",
        role="Landscape Arborist and Tree Climber",
        short_role_description="Chainsaw pruning, canopy health assessment, storm debris removal",
        short_company_description="Municipal forestry and parks maintenance division",
        city={"Minneapolis, MN"},
        work_type="On-site",
    ),
    JobEmbeddingDocument(
        company="Horizon Fulfillment Center",
        role="Night Shift Forklift Warehouse Associate",
        short_role_description="Pallet racking, barcode inventory scanning, loading dock shipping",
        short_company_description="E-commerce distribution warehouse",
        city={"Memphis, TN"},
        work_type="On-site",
    ),
]

BENCHMARK_QUERIES = [
    "quantitative trading researcher",
    "machine learning infrastructure engineer",
    "pediatric hospital nursing",
    "french pastry baking chef",
    "commercial plumbing and piping",
    "high school orchestra music teacher",
    "long haul freight truck driving",
    "marine biology coral reef fieldwork",
]


def _normalize_rows(matrix: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms = np.where(norms > 0, norms, 1.0)
    return matrix / norms


def _off_diagonal_values(sim_matrix: np.ndarray) -> np.ndarray:
    n = sim_matrix.shape[0]
    mask = ~np.eye(n, dtype=bool)
    return sim_matrix[mask]


def _load_real_db_vectors(db_path: Path, model: str) -> tuple[list[str], np.ndarray | None]:
    if not db_path.exists():
        return [], None
    conn = sqlite3.connect(db_path)
    try:
        cols = {
            r[1]
            for r in conn.execute("PRAGMA table_info(job_embeddings)").fetchall()
        }
        if not cols or "vector" not in cols:
            return [], None
        if "overall_description" in cols:
            rows = conn.execute(
                "SELECT app_id, overall_description, vector FROM job_embeddings WHERE model = ?",
                (model,),
            ).fetchall()
            labels = [r[1] or r[0] for r in rows]
            vecs = [np.frombuffer(r[2], dtype=np.float32) for r in rows]
        else:
            rows = conn.execute(
                "SELECT app_id, vector FROM job_embeddings WHERE model = ?",
                (model,),
            ).fetchall()
            labels = [r[0] for r in rows]
            vecs = [np.frombuffer(r[1], dtype=np.float32) for r in rows]
    finally:
        conn.close()

    if len(vecs) < 2:
        return [], None

    mat = _normalize_rows(np.vstack(vecs))
    return labels, mat


def _write_frontend_config(min_cosine: float, model: str) -> None:
    content = (
        "// Calibrated by scripts/calibrate_min_cosine.py\n"
        f"// Empirical lower bound for {model} cosine similarity between unrelated jobs.\n"
        f"export const MIN_COSINE_SIMILARITY = {min_cosine:.4f};\n"
        "export const MAX_COSINE_SIMILARITY = 1.0;\n"
        f'export const CALIBRATION_MODEL = "{model}";\n'
    )
    FRONTEND_CONFIG_PATH.write_text(content, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Calibrate MIN_COSINE_SIMILARITY for semantic search fit bars"
    )
    parser.add_argument(
        "--percentile",
        type=float,
        default=0.0,
        help="Percentile of observed minimums to use (0.0 = strict minimum, 1.0 = 1st percentile)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print experiment results without modifying frontend/src/semanticConfig.js",
    )
    args = parser.parse_args()

    embedder = create_embedder(
        EmbeddingConfig(
            provider=settings.embedding_provider,
            model=settings.embedding_model,
            base_url=settings.ollama_base_url,
            cache_dir=str(settings.model_cache_dir),
        )
    )

    print(f"Provider : {settings.embedding_provider}")
    print(f"Model    : {embedder.model_name}")
    print("Embedding 16 cross-domain benchmark jobs...")

    doc_texts = [job.to_embedding_text() for job in BENCHMARK_JOBS]
    doc_mat = _normalize_rows(np.asarray(embedder.embed_documents(doc_texts), dtype=np.float32))
    doc_sim = doc_mat @ doc_mat.T
    doc_off = _off_diagonal_values(doc_sim)

    # Identify the single least-similar job pair in the benchmark
    n = len(BENCHMARK_JOBS)
    masked_doc_sim = doc_sim.copy()
    np.fill_diagonal(masked_doc_sim, 2.0)
    min_i, min_j = np.unravel_index(int(np.argmin(masked_doc_sim)), masked_doc_sim.shape)

    print("\n--- 1. Cross-Domain Job-to-Job Pairwise Cosine Similarity ---")
    print(
        f"min={doc_off.min():.4f}  p1={np.percentile(doc_off, 1):.4f}  "
        f"p5={np.percentile(doc_off, 5):.4f}  median={np.median(doc_off):.4f}  "
        f"max={doc_off.max():.4f}"
    )
    print(
        f"Least similar pair ({masked_doc_sim[min_i, min_j]:.4f}):\n"
        f"  A: {BENCHMARK_JOBS[min_i].role} @ {BENCHMARK_JOBS[min_i].company}\n"
        f"  B: {BENCHMARK_JOBS[min_j].role} @ {BENCHMARK_JOBS[min_j].company}"
    )

    # Query-to-document similarity (matches exact search-time prompt formatting)
    query_mat = _normalize_rows(
        np.asarray([embedder.embed_query(q) for q in BENCHMARK_QUERIES], dtype=np.float32)
    )
    qd_sim = query_mat @ doc_mat.T
    qd_flat = qd_sim.ravel()
    q_min_i, d_min_j = np.unravel_index(int(np.argmin(qd_sim)), qd_sim.shape)

    print("\n--- 2. Cross-Domain Query-to-Job Cosine Similarity ---")
    print(
        f"min={qd_flat.min():.4f}  p1={np.percentile(qd_flat, 1):.4f}  "
        f"p5={np.percentile(qd_flat, 5):.4f}  median={np.median(qd_flat):.4f}  "
        f"max={qd_flat.max():.4f}"
    )
    print(
        f"Least similar query/job ({qd_sim[q_min_i, d_min_j]:.4f}):\n"
        f"  Query: {BENCHMARK_QUERIES[q_min_i]!r}\n"
        f"  Job  : {BENCHMARK_JOBS[d_min_j].role} @ {BENCHMARK_JOBS[d_min_j].company}"
    )

    all_samples = [doc_off, qd_flat]

    # Real database pairwise cosine similarities (if already synced)
    real_labels, real_mat = _load_real_db_vectors(
        settings.semantic_db_path, embedder.model_name
    )
    if real_mat is not None:
        real_sim = real_mat @ real_mat.T
        real_off = _off_diagonal_values(real_sim)
        all_samples.append(real_off)
        print(f"\n--- 3. Your applications_semantic.db ({len(real_labels)} jobs) ---")
        print(
            f"min={real_off.min():.4f}  p1={np.percentile(real_off, 1):.4f}  "
            f"p5={np.percentile(real_off, 5):.4f}  median={np.median(real_off):.4f}  "
            f"max={real_off.max():.4f}"
        )
    else:
        print("\n--- 3. applications_semantic.db ---")
        print("Skipped (sync at least 2 jobs in the app first to include real data).")

    combined = np.concatenate(all_samples)
    calibrated = float(np.percentile(combined, args.percentile))
    # Clamp to a safe open range below 1.0
    calibrated = max(-1.0, min(0.95, round(calibrated, 4)))

    print(f"\nCalibrated MIN_COSINE_SIMILARITY (p{args.percentile:g}): {calibrated:.4f}")

    if args.dry_run:
        print("Dry run enabled; frontend/src/semanticConfig.js was not modified.")
    else:
        _write_frontend_config(calibrated, embedder.model_name)
        print(f"Updated {FRONTEND_CONFIG_PATH}")


if __name__ == "__main__":
    main()
