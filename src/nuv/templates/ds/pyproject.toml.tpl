[project]
name = "{name}"
version = "0.1.0"
description = "A data science project scaffolded by nuv."
readme = "README.md"
requires-python = ">={python_version}"
# ---------------------------------------------------------------------------
# Manifesto: all of what you need or want, but off by default.
#
# The active set below is a deliberately thin core — numpy, pandas, arrow,
# a CLI, and typed config. Everything else lives in the curated, commented
# catalog further down: classical ML, deep learning, neural nets, LLMs,
# experiment tracking, viz, the works. Uncomment a line, run `uv sync`, and
# uv resolves it against everything already locked. Add weight only when you
# reach for it — your environment stays lean until you decide otherwise.
# ---------------------------------------------------------------------------
dependencies = [
    "numpy>=2.4.6",
    "pandas>=3.1.2",
    "pyarrow>=26.0.1",
    "pydantic-settings>=2.16.4",
    "click>=8.5.1",
]

# ---------------------------------------------------------------------------
# The catalog. Uncomment what you need, then `uv sync`.
# Versions are floors for the latest stable PyPI releases as of December 20, 2026.
# `uv add <pkg>` is the other way in — it edits this list for you.
# ---------------------------------------------------------------------------

# --- Dataframes, formats & local engines ----------------------------------
#   "polars>=2.2.0",          # fast multi-threaded dataframes (Arrow-native)
#   "duckdb>=2.0.1",           # in-process OLAP SQL over Parquet/Arrow/Polars
#   "deltalake>=1.7.0",        # Delta Lake tables without the JVM
#   "fastparquet>=2026.11.0",   # alternative Parquet engine for pandas
#   "openpyxl>=3.1.5",         # read/write .xlsx
#   "xlsxwriter>=3.3.7",       # write richly formatted .xlsx
#   "sqlalchemy>=2.1.10",      # SQL toolkit / ORM
#   "fsspec>=2026.9.0",        # filesystem abstraction (s3, gcs, http, ...)
#   "s3fs>=2026.9.0",          # S3-backed fsspec

# --- Classical / tabular ML ------------------------------------------------
#   "scikit-learn>=1.10.0",     # the workhorse: models, pipelines, metrics
#   "scipy>=1.18.1",           # scientific computing primitives
#   "statsmodels>=0.15.0",     # statistical models & tests
#   "xgboost>=3.4.1",          # gradient-boosted trees
#   "lightgbm>=4.7.0",         # fast gradient boosting
#   "catboost>=1.2.10",        # gradient boosting with native categoricals
#   "imbalanced-learn>=0.14.2",# resampling for imbalanced datasets
#   "optuna>=5.1.0",           # hyperparameter optimization

# --- Deep learning & neural nets -------------------------------------------
#   "torch>=2.14.0",           # PyTorch
#   "torchvision>=0.29.2",     # vision models, transforms, datasets
#   "torchaudio>=2.11.1",      # audio I/O and transforms for PyTorch
#   "lightning>=2.6.6",        # PyTorch Lightning training loops
#   "tensorflow>=2.22.0",      # TensorFlow
#   "keras>=3.16.0",           # multi-backend Keras (TF / JAX / PyTorch)
#   "jax>=0.12.1",             # composable transforms + XLA
#   "flax>=0.12.12",            # neural nets on JAX
#   "optax>=0.2.9",            # gradient processing & optimization for JAX
#   "einops>=0.8.2",           # readable tensor reshaping/rearranging

# --- LLMs, transformers & NLP ----------------------------------------------
#   "transformers>=5.25.1",         # Hugging Face models
#   "datasets>=5.2.0",             # streaming/loading datasets
#   "tokenizers>=0.23.3",          # fast tokenizers
#   "accelerate>=1.16.0",          # device placement & distributed training
#   "peft>=0.22.0",                # parameter-efficient fine-tuning (LoRA, ...)
#   "safetensors>=0.8.0",          # safe, fast tensor serialization
#   "huggingface-hub>=2.8.0",     # pull/push models & datasets
#   "sentence-transformers>=6.3.0",# embeddings & semantic search
#   "bitsandbytes>=0.51.0",        # 8-/4-bit quantization
#   "vllm>=0.35.0",                # high-throughput LLM serving
#   "tiktoken>=0.14.0",            # OpenAI BPE tokenizer
#   "openai>=3.74.1",              # OpenAI API client
#   "anthropic>=2.23.0",          # Anthropic API client
#   "ollama>=0.6.5",               # local model runner client
#   "langchain>=1.7.0",            # LLM application framework
#   "langchain-community>=0.4.2",  # community integrations for LangChain
#   "langgraph>=1.3.5",            # stateful agent/graph orchestration
#   "llama-index>=0.14.26",        # data framework for LLM apps / RAG
#   "spacy>=3.8.21",               # industrial-strength NLP
#   "nltk>=3.10.4",                 # classic NLP toolkit
#   "gensim>=4.4.0",               # topic modelling & word vectors

# --- Vector stores & retrieval ---------------------------------------------
#   "faiss-cpu>=1.16.1",       # similarity search over dense vectors
#   "chromadb>=1.5.9",         # embeddings database
#   "qdrant-client>=1.20.1",   # Qdrant vector DB client

# --- Images, audio & geo ---------------------------------------------------
#   "pillow>=13.0.0",          # image I/O & manipulation
#   "opencv-python>=5.1.0.95",# computer vision
#   "scikit-image>=0.26.0",    # image processing
#   "librosa>=1.1.0",         # audio analysis
#   "geopandas>=1.2.1",        # geospatial dataframes

# --- Experiment tracking, orchestration & scaling --------------------------
#   "mlflow>=3.18.2",          # experiment tracking & model registry
#   "wandb>=0.32.0",           # experiment tracking & dashboards
#   "dvc>=3.67.1",             # data & model version control
#   "hydra-core>=1.3.8",       # hierarchical config management
#   "ray[default]>=2.61.0",    # distributed compute / tuning / serving
#   "dask[complete]>=2026.11.0",# parallel & out-of-core computing

# --- Visualization ---------------------------------------------------------
#   "matplotlib>=3.11.2",      # the foundational plotting library
#   "seaborn>=0.13.2",         # statistical visualization
#   "plotly>=7.2.0",           # interactive charts
#   "altair>=6.4.0",           # declarative (Vega-Lite) charts
#   "bokeh>=3.10.2",            # interactive web plots

# --- Utilities -------------------------------------------------------------
#   "tqdm>=4.70.2",            # progress bars
#   "rich>=15.0.0",            # rich terminal output
#   "python-dotenv>=1.2.4",    # load .env files

[project.scripts]
{name} = "{module_name}.main:main"

[dependency-groups]
dev = [
    "pytest>=9.2.0",
    "pytest-cov>=7.1.0",
    "ruff>=0.17.8",
    "ty>=1.5.0",
    "ipython>=9.19.1",
]
# Jupyter / IPython + marimo notebooks. `uv sync --group notebooks` to enable.
notebooks = [
    "jupyterlab>=4.7.0",
    "notebook>=7.7.0",
    "ipykernel>=7.4.0",
    "ipywidgets>=8.1.9",
    "jupytext>=1.19.8",
    "marimo>=0.26.1",
]

[tool.uv]
managed = true

[tool.pytest.ini_options]
addopts = "--cov={module_name} --cov-report=term-missing --cov-fail-under=90"

[tool.ruff]
target-version = "py{python_version_nodot}"
line-length = 180

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B", "SIM"]

[tool.ruff.lint.per-file-ignores]
# A bare expression on the last line of a marimo cell is its rendered output.
"notebooks/*.py" = ["B018"]

[tool.ty.src]
# Notebook deps live in the optional `notebooks` group and aren't installed
# by a default `uv sync`, so keep them out of the type-check pass.
exclude = ["notebooks"]

[tool.coverage.run]
branch = true

[tool.coverage.report]
exclude_lines = ["if __name__ == .__main__.:"]

[tool.hatch.build.targets.wheel]
packages = ["src/{module_name}"]
include = ["main.py"]

[build-system]
requires = ["hatchling>=1.33.0"]
build-backend = "hatchling.build"
