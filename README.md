# broll-search

AI-powered B-roll footage search using scene detection, visual embeddings, audio transcription, and natural language captioning.

Upload your video library, and broll-search automatically detects scenes, transcribes audio, generates visual captions, and creates searchable embeddings. Search by text description, upload a reference image, or paste a script to get B-roll suggestions for each sentence.

## Features

- **Scene detection** — Automatic scene boundary detection with keyframe extraction (PySceneDetect)
- **Audio transcription** — Soft subtitle extraction with Voxtral Mini 3B fallback for speech-to-text
- **Visual captioning** — Scene description via Molmo 2 through OpenRouter or self-hosted vLLM
- **Multi-modal search** — Text, image, and combined search using Jina CLIP v2 embeddings
- **B-roll suggestions** — Paste a script and get deduplicated scene suggestions per sentence
- **Async job pipeline** — Database-backed job queue with concurrent workers and progress tracking
- **Web UI** — Dashboard, upload, browse, search, and job management

## Architecture

```
Video files
    │
    ▼
┌─────────┐   ┌────────────┐   ┌──────────┐   ┌─────────┐
│  Ingest  │──▶│ Transcribe │   │ Caption  │   │  Embed  │
│ (scenes) │   │  (audio)   │   │ (visual) │   │ (image) │
└─────────┘   └────────────┘   └──────────┘   └─────────┘
                     │                │               │
                     ▼                ▼               ▼
              ┌──────────────────────────────────────────┐
              │   PostgreSQL + pgvector (HNSW indexes)   │
              └──────────────────────────────────────────┘
                                  │
                                  ▼
                          ┌──────────────┐
                          │  Next.js UI  │
                          └──────────────┘
```

Jobs 2–4 are fully decoupled — they run in any order or in parallel after ingest. Each adds a processing tag (`transcript`, `caption`, `image`), and scenes become searchable as soon as they have any embedding.

## Requirements

- Python 3.12+
- Node.js 22+ and pnpm
- PostgreSQL 18 with [pgvector](https://github.com/pgvector/pgvector) extension
- ffmpeg
- GPU with 16GB+ VRAM (for local models: Jina CLIP v2, Voxtral Mini 3B)
- [OpenRouter](https://openrouter.ai/) API key (for Molmo 2 captioning)

## Setup

### 1. Database

```bash
# Install pgvector extension
# See: https://github.com/pgvector/pgvector#installation

# Create database
createdb broll
psql -d broll -c "CREATE EXTENSION IF NOT EXISTS vector;"
```

### 2. Backend

```bash
# Install dependencies (using uv)
uv sync

# Copy and configure environment
cp .env.example .env
# Edit .env with your database URL and API keys

# Run database migrations
uv run alembic upgrade head

# Start the API server
uv run uvicorn src.main:app --reload
```

### 3. Frontend

```bash
cd frontend
pnpm install

# Copy frontend env
cp .env.local.example .env.local

# Development
pnpm dev

# Production build
pnpm build && pnpm start
```

### GPU Setup

The default `pyproject.toml` includes standard PyTorch. For specific GPU platforms:

**NVIDIA (CUDA):**
```bash
# PyTorch ships with CUDA support by default
uv sync
```

**AMD (ROCm):**
```bash
# Override PyTorch source to ROCm wheels
uv sync --index pytorch=https://download.pytorch.org/whl/rocm6.4
```

## Usage

1. **Upload videos** via the web UI at `http://localhost:3000/upload` or the API
2. **Run ingest** to detect scenes and extract keyframes
3. **Run transcribe/caption/embed** jobs (can run in parallel)
4. **Search** by text, image, or paste a script for B-roll suggestions

### API

The API runs at `http://localhost:8000`. Key endpoints:

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/videos/upload` | Upload a video |
| `POST` | `/jobs` | Create a processing job |
| `GET` | `/jobs` | List jobs with status |
| `POST` | `/search` | Search scenes (text/image) |
| `GET` | `/videos` | List videos |
| `GET` | `/scenes` | List scenes |

See the full API documentation at `http://localhost:8000/docs`.

## Configuration

All configuration is via environment variables. See [`.env.example`](.env.example) for all options.

| Variable | Required | Description |
|----------|----------|-------------|
| `DATABASE_URL` | Yes | PostgreSQL connection string |
| `OPENROUTER_API_KEY` | Yes | OpenRouter API key for captioning |
| `CAPTION_BACKEND` | No | `openrouter` (default) or `vllm` |
| `CAPTION_MODEL` | No | Model ID for captioning |
| `SCENE_THRESHOLD` | No | PySceneDetect sensitivity (default: 27.0) |
| `MAX_CONCURRENT_JOBS` | No | Parallel job workers (default: 4) |

## Tech Stack

- **Backend:** FastAPI, SQLAlchemy, asyncpg, pgvector
- **Frontend:** Next.js 16, React 19, Tailwind CSS v4, React Query
- **AI Models:** Jina CLIP v2 (embeddings), Voxtral Mini 3B (transcription), Molmo 2 (captioning)
- **Video:** PySceneDetect, ffmpeg
- **Database:** PostgreSQL 18 + pgvector with HNSW indexes

## License

[MIT](LICENSE)
