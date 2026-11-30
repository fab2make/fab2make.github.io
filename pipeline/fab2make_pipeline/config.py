import os
from pathlib import Path

from dotenv import load_dotenv

APP_ROOT = Path(__file__).resolve().parents[2]  # the app repo (fab2make.github.io)
load_dotenv(APP_ROOT / ".env")

# The dataset lives in a separate repo (fab2make-data), checked out next to the
# app repo by default:  FAB2MAKE/app  +  FAB2MAKE/data
DATA_REPO = Path(os.getenv("FAB2MAKE_DATA_REPO", APP_ROOT.parent / "data")).resolve()
DATA_DIR = DATA_REPO / "papers"

PROMPTS_DIR = APP_ROOT / "pipeline" / "prompts"
# Downloaded PDFs, raw figures and other intermediates. Git-ignored.
CACHE_DIR = APP_ROOT / ".cache" / "pipeline"

OPENAI_MODEL_METADATA = os.getenv("OPENAI_MODEL_METADATA", "gpt-6.2-sol")
OPENAI_MODEL_DISTILL = os.getenv("OPENAI_MODEL_DISTILL", "gpt-6-luna")
OPENAI_EMBEDDING_MODEL = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
EMBEDDING_DIMENSIONS = 1536
YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY", "")
CROSSREF_MAILTO = os.getenv("CROSSREF_MAILTO", "")

# Images are stored as WebP, longest side <= IMAGE_MAX_SIDE px.
IMAGE_MAX_SIDE = 1600
IMAGE_QUALITY = 80

# PDFs (CC-licensed papers only) are recompressed: images downsampled to
# PDF_IMAGE_DPI, text/vector content untouched. ~20x smaller on average.
PDF_IMAGE_DPI = 150

# What gets *published* in the public data repo (the derived metadata,
# summaries and embeddings are kept for every paper regardless):
#   "cc_only": fulltext.txt + paper.pdf only for Creative-Commons papers (default)
#   "none":    never
PUBLISH_POLICY = os.getenv("PUBLISH_POLICY", "cc_only")

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)
