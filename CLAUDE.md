# B-Roll Video Search System

AI-powered B-roll footage search using scene detection, visual embeddings, audio transcription, and natural language captioning.

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              FastAPI Server                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────────────┐   │
│  │                   Database-Backed Async Job Queue                    │   │
│  │   ┌─────────┐   ┌─────────┐   ┌─────────┐   ┌─────────┐              │   │
│  │   │ Worker  │   │ Worker  │   │ Worker  │   │ Worker  │  (N workers) │   │
│  │   └─────────┘   └─────────┘   └─────────┘   └─────────┘              │   │
│  └──────────────────────────────────────────────────────────────────────┘   │
│         │                 │                  │                  │           │
│         ▼                 ▼                  ▼                  ▼           │
│  ┌─────────────┐   ┌─────────────┐   ┌─────────────┐   ┌─────────────┐     │
│  │   Ingest    │   │ Transcribe  │   │   Caption   │   │    Embed    │     │
│  │    Job      │   │    Job      │   │    Job      │   │    Job      │     │
│  └─────────────┘   └─────────────┘   └─────────────┘   └─────────────┘     │
│         │                 │                  │                  │           │
│         ▼                 ▼                  ▼                  ▼           │
│  ┌─────────────┐   ┌─────────────┐   ┌─────────────┐   ┌─────────────┐     │
│  │  PyScene    │   │   Voxtral   │   │  OpenRouter │   │  Jina CLIP  │     │
│  │  Detect     │   │  Mini 3B    │   │  (Molmo 2)  │   │  v2 (local) │     │
│  │             │   │  (local)    │   │ VIDEO input │   │ IMAGE input │     │
│  └─────────────┘   └─────────────┘   └─────────────┘   └─────────────┘     │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                           PostgreSQL 18 + pgvector                          │
├─────────────────────────────────────────────────────────────────────────────┤
│  jobs: id, type, status, progress, result (JSONB), error, timestamps       │
│  videos: id, path, filename, duration, status, created_at                  │
│  scenes: id, video_id, start_time, end_time, keyframe_path,               │
│          transcript, caption, transcript_embedding (vector),                │
│          caption_embedding (vector), image_embedding (vector),              │
│          processing_tags (text[])                                           │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                         Next.js 16 Frontend                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│  Dashboard | Upload | Videos | Scenes | Search | Jobs                      │
└─────────────────────────────────────────────────────────────────────────────┘
```

**Processing Flow:**
1. **Ingest**: Detect scenes + extract keyframes (images) from source videos
2. **Transcribe**: Prefer soft subtitles when available, fall back to Voxtral Mini 3B (local). Creates `transcript_embedding` via Jina CLIP text encoder.
3. **Caption**: Extract clip on-the-fly → Molmo 2 for visual captioning (uses transcript if available, not required). Creates `caption_embedding` via Jina CLIP text encoder.
4. **Embed**: Send keyframes (image) to Jina CLIP v2 for `image_embedding`.

Jobs 2-4 are **fully decoupled** — they can run in any order or in parallel after ingest. Each job adds a tag (`transcript`, `caption`, `image`) to the scene's `processing_tags` array. Scenes become searchable as soon as they have any embedding.

**Note**: Jobs are persisted to the database. Job state survives server restarts and incomplete jobs are automatically recovered.

## Tech Stack

- **Runtime**: Python 3.12+
- **Framework**: FastAPI + uvicorn
- **Job Queue**: Database-backed async queue (PostgreSQL + asyncio workers)
- **Database**: PostgreSQL 18 with pgvector extension
- **Video Processing**: PySceneDetect, ffmpeg (CLI via asyncio subprocess)
- **AI Models**:
  - Transcription: Voxtral Mini 3B (mistralai/Voxtral-Mini-3B-2507) local
  - Captioning: Molmo 2 8B via OpenRouter SDK (2-stage: description + tag extraction)
  - Embeddings: Jina CLIP v2 (jinaai/jina-clip-v2) local, 1024-dim
- **Vector Search**: pgvector with HNSW indexing
- **Frontend**: Next.js 16, React 19, Tailwind CSS v4, React Query

## Project Structure

```
broll-search/
├── src/
│   ├── __init__.py
│   ├── main.py                 # FastAPI app entrypoint
│   ├── config.py               # Pydantic settings (env-based config)
│   ├── db/
│   │   ├── __init__.py
│   │   ├── models.py           # SQLAlchemy models (Video, Scene, Job)
│   │   ├── session.py          # Async session factory
│   │   └── migrations/         # Alembic migrations
│   ├── api/
│   │   ├── __init__.py
│   │   ├── routes.py           # API endpoints
│   │   └── schemas.py          # Pydantic request/response schemas
│   ├── jobs/
│   │   ├── __init__.py
│   │   ├── queue.py            # Database-backed async job queue
│   │   ├── ingest.py           # Video → scene detect + keyframes job
│   │   ├── transcribe.py       # Subtitles/audio → text transcription job
│   │   ├── caption.py          # Video + transcript → captions job
│   │   └── embed.py            # Keyframes → Jina CLIP embeddings job
│   ├── services/
│   │   ├── __init__.py
│   │   ├── scene_detect.py     # PySceneDetect wrapper
│   │   ├── transcription.py    # Voxtral model wrapper (audio input)
│   │   ├── captioning.py       # OpenRouter SDK/Molmo client (video input)
│   │   ├── embedding.py        # Jina CLIP model wrapper (image/text input)
│   │   ├── search.py           # Vector similarity search
│   │   ├── transcript.py       # Sentence segmentation for B-roll
│   │   └── video.py            # ffmpeg helpers (extract, subtitles)
│   └── utils/
│       └── __init__.py
├── frontend/
│   ├── app/
│   │   ├── page.tsx            # Dashboard
│   │   ├── layout.tsx          # Root layout with providers
│   │   ├── actions.ts          # Server actions
│   │   ├── @modal/             # Parallel route modals (jobs, scenes, videos, upload)
│   │   ├── upload/             # Video upload page
│   │   ├── videos/             # Video browser + detail pages
│   │   ├── scenes/             # Scene browser
│   │   ├── search/             # Unified smart search (text, image, B-roll suggest)
│   │   ├── jobs/               # Job list + detail pages
│   │   └── api/                # Next.js API routes (proxy)
│   ├── components/
│   │   ├── layout/             # Sidebar, mobile nav
│   │   ├── ui/                 # Radix UI components
│   │   └── providers.tsx
│   └── lib/
│       ├── api.ts              # Backend API client
│       ├── types.ts            # TypeScript interfaces
│       ├── hooks.ts            # React Query hooks
│       ├── cache.ts            # Cache utilities
│       ├── notifications.ts    # Notification helpers
│       └── utils.ts            # Misc utilities
├── scripts/
│   └── claude/                 # Claude Code helper scripts
├── tests/
├── alembic.ini
├── pyproject.toml
└── CLAUDE.md
```

## Configuration

All configuration via environment variables (12-factor app style):

```bash
# Required
DATABASE_URL=postgresql+asyncpg://user:pass@localhost:5432/broll
OPENROUTER_API_KEY=sk-or-...

# Paths
INPUT_PATH=/data/videos              # Source videos to process
OUTPUT_PATH=/data/output             # Extracted clips
THUMBNAIL_PATH=/data/thumbnails      # Keyframe thumbnails

# Model config
CAPTION_MODEL=tollea1234/Molmo2-8B-FP8  # OpenRouter model ID
CLIP_MODEL=jinaai/jina-clip-v2
EMBEDDING_DIM=1024                      # Jina CLIP v2 output dimension

# Thumbnails
THUMBNAIL_WIDTH=640
THUMBNAIL_HEIGHT=360

# Processing
SCENE_THRESHOLD=27.0          # PySceneDetect content threshold
MIN_SCENE_DURATION=1.0        # Minimum scene duration in seconds
KEYFRAME_POSITION=middle      # Extract from: start, middle, end of scene
MAX_CONCURRENT_JOBS=4
```

## Database Schema

```sql
-- Enable pgvector
CREATE EXTENSION IF NOT EXISTS vector;

-- Jobs table (persistent job storage)
CREATE TABLE jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    type TEXT NOT NULL,               -- ingest, transcribe, caption, embed
    status TEXT DEFAULT 'queued',     -- queued, running, completed, failed, cancelled
    progress FLOAT DEFAULT 0.0,
    result JSONB,                     -- Job-specific result data
    error TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ
);

CREATE INDEX ON jobs (status);
CREATE INDEX ON jobs (created_at);

-- Videos table
CREATE TABLE videos (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    path TEXT NOT NULL UNIQUE,
    filename TEXT NOT NULL,
    duration_seconds FLOAT,
    frame_rate FLOAT,
    resolution TEXT,
    status TEXT DEFAULT 'pending',    -- pending, processing, completed, failed
    error_message TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Scenes table
CREATE TABLE scenes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    video_id UUID REFERENCES videos(id) ON DELETE CASCADE,
    scene_index INTEGER NOT NULL,
    start_time FLOAT NOT NULL,
    end_time FLOAT NOT NULL,
    -- duration is a Python @property (end_time - start_time), not a DB column
    keyframe_path TEXT,               -- Thumbnail image (for Jina CLIP + display)
    transcript TEXT,                  -- Raw audio transcription or extracted subtitles
    caption TEXT,                     -- Visual + audio-informed caption from Molmo 2
    transcript_embedding vector(1024),-- Transcript embedded with Jina CLIP text encoder
    caption_embedding vector(1024),   -- Caption embedded with Jina CLIP text encoder
    image_embedding vector(1024),     -- Keyframe embedded with Jina CLIP vision encoder
    processing_tags text[] DEFAULT '{}',
        -- Tags: transcript, caption, image (independent, not sequential)
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Indexes for vector search (HNSW for fast approximate nearest neighbor)
CREATE INDEX ON scenes USING hnsw (transcript_embedding vector_cosine_ops);
CREATE INDEX ON scenes USING hnsw (caption_embedding vector_cosine_ops);
CREATE INDEX ON scenes USING hnsw (image_embedding vector_cosine_ops);
CREATE INDEX ON scenes (video_id);
CREATE INDEX ON scenes USING gin (processing_tags);
```

## API Endpoints

### Health & Stats

#### `GET /health`
Returns database status and queued jobs count.

#### `GET /stats`
Returns system statistics (video/scene counts, processing status breakdown).

### Job Management

#### `POST /jobs`
Create a new processing job.

```json
// Ingest job
{
  "type": "ingest",
  "video_id": "uuid",           // Optional: limit to specific video
  "force_reprocess": false
}

// Transcribe job
{
  "type": "transcribe",
  "batch_size": 50,
  "video_id": "uuid"            // Optional: limit to specific video
}

// Caption job
{
  "type": "caption",
  "batch_size": 50,
  "video_id": "uuid"
}

// Embed job
{
  "type": "embed",
  "batch_size": 100,
  "video_id": "uuid"
}

// Response
{
  "job_id": "uuid",
  "type": "ingest",
  "status": "queued"
}
```

#### `GET /jobs`
List all jobs with optional status filter.

#### `GET /jobs/{job_id}`
Get job details and progress.

#### `DELETE /jobs/{job_id}`
Cancel a queued or running job.

### Search

#### `POST /search`
Unified smart search endpoint. Accepts multipart form data.

```
Form fields:
  queries: JSON string of QueryItem[]  -- [{type: "text", text: "..."}, {type: "image"}]
  segment: bool = false                -- Split text queries into sentences
  unique_scenes: bool = false          -- Deduplicate scenes across segments
  limit: int = 5                       -- Max results per segment
  threshold: float = 0.2              -- Minimum similarity score

File fields:
  images: UploadFile[]                 -- One image file per "image" type query item

Response:
{
  "segments": [
    {
      "segment_index": 0,
      "text": "person walking through office hallway",
      "query_type": "text",
      "suggestions": [
        {
          "scene_id": "uuid",
          "video_id": "uuid",
          "video_filename": "corporate_broll_01.mp4",
          "start_time": 45.2,
          "end_time": 52.8,
          "duration": 7.6,
          "caption": "woman, business attire, walking, office corridor, modern interior",
          "similarity_score": 0.87,
          "thumbnail_url": "/scenes/{scene_id}/thumbnail"
        }
      ]
    }
  ],
  "query_time_ms": 23,
  "segmented": false,
  "unique_mode": false
}
```

For B-roll suggestions, send a transcript with `segment=true` and `unique_scenes=true`. The endpoint splits the text into sentences and deduplicates scene assignments across segments.

### Videos

#### `GET /videos`
Paginated video list with scene counts.

#### `POST /videos/upload`
Stream upload a video file.

#### `GET /videos/{video_id}`
Video details with all scenes.

#### `DELETE /videos`
Batch delete videos (cascades to scenes).

#### `GET /videos/{video_id}/thumbnail`
First scene's keyframe as thumbnail (WebP).

### Scenes

#### `GET /scenes`
Paginated scene list with optional filters (video_id, processing_status).

#### `GET /scenes/{scene_id}`
Scene metadata.

#### `GET /scenes/{scene_id}/thumbnail`
Keyframe image (WebP).

#### `GET /scenes/{scene_id}/download`
Scene video clip (WebM). Extracted on-the-fly from the source video.

#### `DELETE /scenes`
Batch delete scenes with file cleanup.

## Job Processing Pipeline

### Database-Backed Job Queue

Jobs are stored in PostgreSQL and survive server restarts. On startup, any jobs left in "queued" or "running" state are automatically re-queued for processing. During graceful shutdown, running jobs are left in "running" state for recovery on restart.

```python
# src/jobs/queue.py
class JobHandle:
    """Handle for updating job progress during execution."""
    id: str
    progress: float    # Property setter auto-syncs to DB
    result: dict       # Property setter auto-syncs to DB
    cancelled: bool    # Read-only, check cancellation state
    def check_cancelled(self) -> None:
        """Raise JobCancelledError if cancelled."""

class JobQueue:
    def __init__(self, max_concurrent: int = 4): ...

    async def start(self):
        """Start workers, recover incomplete jobs from DB."""

    async def enqueue(self, job_type: str, fn: Callable[..., Coroutine], **kwargs) -> Job:
        """Create job in DB and add to processing queue."""

    def register_handler(self, job_type: str, handler: Callable): ...
```

### 1. Ingest Job

```python
async def ingest_videos(job: JobHandle, video_id: str | None = None, force_reprocess: bool = False):
    """
    1. Query videos table for pending videos (or specific video_id)
    2. For each video:
       a. Extract metadata (duration, fps, resolution) via ffprobe
       b. Run PySceneDetect to find scene boundaries
       c. Extract keyframes concurrently → THUMBNAIL_PATH
       d. Insert scenes with processing_status='pending'
       e. Update video status to 'completed'
    3. Returns: {videos_processed, total, scenes_created, errors}
    """
```

### 2. Transcribe Job

```python
async def transcribe_scenes(job: JobHandle, batch_size: int | None = None, video_id: str | None = None):
    """
    Uses a producer/consumer pipeline (asyncio.TaskGroup) for pipelined I/O:

    1. Query scenes without 'transcript' tag
    2. Producer: For each scene:
       a. Check for soft subtitle stream in source video
       b. If subtitles available: extract text inline (fast path)
       c. Otherwise: extract audio bytes, queue for AI transcription
    3. Consumer: Run Voxtral Mini 3B inference on queued audio
       - Prefetch queue of 3 items for GPU overlap
    4. Create transcript_embedding via Jina CLIP text encoder
    5. Add 'transcript' tag to processing_tags
    6. Unload model when done (if AI was used)
    7. Returns: {scenes_transcribed, from_subtitles, total, errors}
    """
```

### 3. Caption Job

```python
async def caption_scenes(job: JobHandle, batch_size: int | None = None, video_id: str | None = None):
    """
    Concurrent two-stage captioning (independent of transcription):

    1. Query scenes without 'caption' tag (must have keyframe_path)
    2. Process up to 10 scenes concurrently (asyncio.Semaphore):
       a. Extract clip on-the-fly from source video (bytes)
       b. Send clip bytes to Molmo 2 via OpenRouter SDK (+ transcript if available)
       c. Extract structured tags via normalize model
       d. Generate caption_embedding from tags using Jina CLIP text encoder
       e. Update scene.caption with tags
       f. Add 'caption' tag to processing_tags

    Rate limiting handled by OpenRouter SDK with backoff.

    Returns: {scenes_captioned, total, errors}
    """
```

### 4. Embed Job

```python
async def embed_keyframes(job: JobHandle, batch_size: int | None = None, video_id: str | None = None):
    """
    1. Query scenes without 'image' tag (must have keyframe_path)
    2. Process in batches of 16:
       a. Load keyframes from THUMBNAIL_PATH
       b. Generate embeddings using batch_get_image_embeddings()
       c. Update scene.image_embedding
       d. Add 'image' tag to processing_tags
    3. Returns: {scenes_embedded, total, errors}
    """
```

## Search Implementation

```python
async def search_scenes(
    session: AsyncSession,
    query: str | bytes,
    query_type: Literal["text", "image"],
    limit: int = 20,
    offset: int = 0,
    threshold: float = 0.5,
    exclude_scene_ids: list[str] | None = None,
) -> tuple[list[dict], int]:
    """
    Scenes are searchable as soon as they have any embedding.

    Text query:
      1. Embed query text with Jina CLIP text encoder
      2. Search transcript_embedding, caption_embedding, and image_embedding
      3. Return max similarity (GREATEST of all non-NULL matches)

    Image query:
      1. Embed query image with Jina CLIP vision encoder
      2. Search image_embedding column only

    Supports pagination (offset) and scene exclusion for unique-mode deduplication.

    Returns: (results list, total count matching threshold)
    """
```

## Key Dependencies

```toml
[project]
name = "broll-search"
version = "0.1.0"
requires-python = ">=3.12"

dependencies = [
    # Web framework
    "fastapi[standard]>=0.115.0",
    "uvicorn[standard]>=0.34.0",
    "pydantic>=2.10.0",
    "pydantic-settings>=2.7.0",

    # Database
    "sqlalchemy[asyncio]>=2.0.37",
    "asyncpg>=0.30.0",
    "pgvector>=0.3.6",
    "alembic>=1.14.0",

    # AI/ML
    "transformers>=4.57.2,<5.0",
    "torch>=2.5.0",
    "torchvision>=0.20.0",
    "mistral-common[audio]>=1.8.8",
    "pillow>=11.1.0",
    "numpy>=2.2.0",
    "accelerate>=1.12.0",
    "librosa>=0.11.0",
    "einops>=0.8.1",
    "timm",
    "decord2>=0.0.2",
    "molmo_utils",
    "compressed-tensors",
    "sentencepiece>=0.2.1",
    "protobuf>=6.33.4",

    # Video processing
    "scenedetect[opencv]>=0.6.6",
    "ffmpeg-python>=0.2.0",

    # API clients
    "httpx>=0.28.1",
    "openrouter>=0.1.3",

    # Async utilities
    "aiofiles>=24.1.0",
]
```

### Frontend Dependencies

```json
{
  "dependencies": {
    "next": "16.1.4",
    "react": "19.2.3",
    "@tanstack/react-query": "^5.90.19",
    "tailwindcss": "^4",
    "@radix-ui/react-*": "various",
    "@tiptap/*": "^3.18.0",
    "lucide-react": "^0.562.0",
    "sonner": "^2.0.7",
    "date-fns": "^4.1.0",
    "next-themes": "^0.4.6",
    "react-dropzone": "^14.3.8",
    "class-variance-authority": "^0.7.1",
    "clsx": "^2.1.1",
    "tailwind-merge": "^3.4.0"
  }
}
```

## Claude Code

The `db` function is available for direct database access:

```bash
db -c "SELECT processing_status, COUNT(*) FROM scenes GROUP BY processing_status;"
db -c "SELECT status, COUNT(*) FROM videos GROUP BY status;"
db -c "SELECT type, status, COUNT(*) FROM jobs GROUP BY type, status;"
```

## Running Locally

```bash
# Start postgres
# (set up PostgreSQL 18 with pgvector extension)

# Run migrations
alembic upgrade head

# Start API server (jobs run in-process)
uvicorn src.main:app --reload

# In another terminal, start frontend
cd frontend && pnpm dev
```

## Systemd User Services

Both services are installed as systemd user units in `~/.config/systemd/user/`.

### broll-backend.service

Runs the FastAPI backend with uvicorn on `127.0.0.1:8000`. Loads environment from `.env` in the project root.

### broll-frontend.service

Runs the Next.js production server via `node server.mjs`. Depends on `broll-backend.service` (ordered after it). Uses `NODE_ENV=production`.

### Management Commands

```bash
# Start/stop/restart
systemctl --user start broll-backend broll-frontend
systemctl --user stop broll-backend broll-frontend
systemctl --user restart broll-backend broll-frontend

# Enable on login
systemctl --user enable broll-backend broll-frontend

# Check status
systemctl --user status broll-backend broll-frontend

# View logs
journalctl --user -u broll-backend -f
journalctl --user -u broll-frontend -f
```

## Environment Example

```bash
# .env
DATABASE_URL=postgresql+asyncpg://broll:broll@localhost:5432/broll
OPENROUTER_API_KEY=sk-or-v1-xxxxx

INPUT_PATH=./data/videos
OUTPUT_PATH=./data/output
THUMBNAIL_PATH=./data/thumbnails

CAPTION_MODEL=tollea1234/Molmo2-8B-FP8
CLIP_MODEL=jinaai/jina-clip-v2
EMBEDDING_DIM=1024

SCENE_THRESHOLD=27.0
MAX_CONCURRENT_JOBS=4
```

## Frontend Routes

| Route | Description |
|-------|-------------|
| `/` | Dashboard with stats and job controls |
| `/upload` | Drag-and-drop video upload with progress |
| `/videos` | Paginated video gallery with thumbnails |
| `/videos/[id]` | Video detail with all scenes |
| `/scenes` | Scene browser with status filtering |
| `/search` | Unified smart search (text, image, and B-roll suggestions) |
| `/jobs` | Job list with status and progress |
| `/jobs/[id]` | Job detail with progress and result |

## Future Enhancements

- [ ] Face recognition pipeline (InsightFace/ArcFace) for character matching
- [ ] Webhook notifications on job completion
- [ ] S3/R2 storage backend option
- [ ] Batch video upload API (multiple files in single request)
- [ ] Caption refinement with user feedback
- [ ] Speaker diarization in transcription
