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
│  videos: id, path, filename, duration, status, created_at                   │
│  scenes: id, video_id, start_time, end_time, keyframe_path, scene_path,     │
│          transcript, caption, caption_embedding (vector),                   │
│          image_embedding (vector)                                           │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                         Next.js 16 Frontend                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│  Dashboard | Upload | Videos | Scenes | Search | B-Roll Tool               │
└─────────────────────────────────────────────────────────────────────────────┘
```

**Processing Flow:**
1. **Ingest**: Extract scene clips (video) + keyframes (image) from source videos
2. **Transcribe**: Extract audio and transcribe with Voxtral Mini 3B (local)
3. **Caption**: Send scene clips (video) + transcript to Molmo 2 for context-aware captioning
4. **Embed**: Send keyframes (image) to Jina CLIP v2 for visual similarity search

**Note**: Jobs are persisted to the database. Job state survives server restarts and incomplete jobs are automatically recovered.

## Tech Stack

- **Runtime**: Python 3.12+
- **Framework**: FastAPI + uvicorn
- **Job Queue**: Database-backed async queue (PostgreSQL + asyncio workers)
- **Database**: PostgreSQL 18 with pgvector extension
- **Video Processing**: PySceneDetect, ffmpeg-python
- **AI Models**:
  - Transcription: Voxtral Mini 3B (mistralai/Voxtral-Mini-3B-2507) local
  - Captioning: Molmo 2 8B via OpenRouter (2-stage: description + tag extraction)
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
│   │   ├── ingest.py           # Video → scenes/keyframes job
│   │   ├── transcribe.py       # Audio → text transcription job
│   │   ├── caption.py          # Video + transcript → captions job
│   │   └── embed.py            # Keyframes → Jina CLIP embeddings job
│   └── services/
│       ├── __init__.py
│       ├── scene_detect.py     # PySceneDetect wrapper
│       ├── transcription.py    # Voxtral model wrapper (audio input)
│       ├── captioning.py       # OpenRouter/Molmo client (video input)
│       ├── embedding.py        # Jina CLIP model wrapper (image/text input)
│       ├── search.py           # Vector similarity search
│       ├── transcript.py       # Sentence segmentation for B-roll
│       └── video.py            # ffmpeg helpers
├── frontend/
│   ├── app/
│   │   ├── page.tsx            # Dashboard
│   │   ├── layout.tsx          # Root layout with providers
│   │   ├── upload/             # Video upload page
│   │   ├── videos/             # Video browser + detail pages
│   │   ├── scenes/             # Scene browser
│   │   ├── search/             # Text/image search
│   │   ├── broll-tool/         # Transcript → B-roll suggestion tool
│   │   └── api/                # Next.js API routes (proxy)
│   ├── components/
│   │   ├── layout/             # Sidebar, mobile nav
│   │   ├── ui/                 # Radix UI components
│   │   └── pipeline-stepper.tsx
│   └── lib/
│       ├── api.ts              # Backend API client
│       ├── types.ts            # TypeScript interfaces
│       └── hooks.ts            # React Query hooks
├── tests/
├── alembic.ini
├── pyproject.toml
├── Dockerfile
├── docker-compose.yml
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
INTERMEDIATE_PATH=/data/intermediate # Temp scene clips (auto-cleaned)
OUTPUT_PATH=/data/output             # Final scene clips for download
THUMBNAIL_PATH=/data/thumbnails      # Keyframe thumbnails

# Model config
CAPTION_MODEL=allenai/molmo-2-0829-8b  # OpenRouter model ID
CLIP_MODEL=jinaai/jina-clip-v2
EMBEDDING_DIM=1024                     # Jina CLIP v2 output dimension

# Processing
SCENE_THRESHOLD=27.0          # PySceneDetect content threshold
KEYFRAME_POSITION=middle      # Extract from: start, middle, end of scene
DELETE_INTERMEDIATES=true     # Clean up intermediate clips after captioning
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
    duration FLOAT GENERATED ALWAYS AS (end_time - start_time) STORED,
    keyframe_path TEXT,               -- Thumbnail image (for Jina CLIP + display)
    scene_clip_path TEXT,             -- Intermediate video clip (deleted after captioning)
    scene_path TEXT,                  -- Final extracted clip (in OUTPUT_PATH)
    transcript TEXT,                  -- Raw audio transcription from Voxtral
    caption TEXT,                     -- Visual + audio-informed caption from Molmo 2
    caption_embedding vector(1024),   -- Caption embedded with Jina CLIP text encoder
    image_embedding vector(1024),     -- Keyframe embedded with Jina CLIP vision encoder
    processing_status TEXT DEFAULT 'pending',
        -- pending → clips_extracted → transcribed → captioned → complete
    created_at TIMESTAMPTZ DEFAULT NOW(),

    UNIQUE(video_id, scene_index)
);

-- Indexes for vector search (HNSW for fast approximate nearest neighbor)
CREATE INDEX ON scenes USING hnsw (image_embedding vector_cosine_ops);
CREATE INDEX ON scenes USING hnsw (caption_embedding vector_cosine_ops);
CREATE INDEX ON scenes (video_id);
CREATE INDEX ON scenes (processing_status);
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
  "filename_pattern": "*.mp4",  // Optional glob pattern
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
  "id": "uuid",
  "type": "ingest",
  "status": "queued",
  "progress": 0.0,
  "created_at": "2026-01-22T10:00:00Z"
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
Query by text or image.

```json
// Text search
{
  "query_type": "text",
  "query": "person walking through office hallway",
  "limit": 20,
  "threshold": 0.5
}

// Image search
{
  "query_type": "image",
  "image_base64": "...",
  "limit": 20,
  "threshold": 0.5
}

// Response
{
  "results": [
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
  ],
  "total": 1,
  "query_time_ms": 23
}
```

#### `POST /suggest-broll`
Get B-roll suggestions for a transcript.

```json
// Request
{
  "transcript": "Our company has grown significantly. We now have offices worldwide.",
  "suggestions_per_segment": 3,
  "threshold": 0.3
}

// Response
{
  "segments": [
    {
      "text": "Our company has grown significantly.",
      "suggestions": [
        {
          "scene_id": "uuid",
          "caption": "office, growth chart, presentation",
          "similarity_score": 0.72,
          "thumbnail_url": "/scenes/{scene_id}/thumbnail"
        }
      ]
    },
    {
      "text": "We now have offices worldwide.",
      "suggestions": [...]
    }
  ]
}
```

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
First scene's keyframe as thumbnail.

### Scenes

#### `GET /scenes`
Paginated scene list with optional filters (video_id, processing_status).

#### `GET /scenes/{scene_id}`
Scene metadata.

#### `GET /scenes/{scene_id}/thumbnail`
Keyframe image (JPEG).

#### `GET /scenes/{scene_id}/download`
Scene video clip (MP4).

#### `DELETE /scenes`
Batch delete scenes with file cleanup.

## Job Processing Pipeline

### Database-Backed Job Queue

Jobs are stored in PostgreSQL and survive server restarts. On startup, any jobs left in "queued" or "running" state are automatically re-queued for processing.

```python
# src/jobs/queue.py
class JobHandle:
    """Handle for updating job progress during execution."""
    async def update_progress(self, progress: float, result: dict = None): ...

class JobQueue:
    def __init__(self, max_concurrent: int = 4): ...

    async def start(self):
        """Start workers, recover incomplete jobs from DB."""

    async def enqueue(self, job_type: str, **kwargs) -> Job:
        """Create job in DB and add to processing queue."""

    def register_handler(self, job_type: str, handler: Callable): ...
```

### 1. Ingest Job

```python
async def ingest_videos(handle: JobHandle, filename_pattern: str = "*.mp4"):
    """
    1. Scan INPUT_PATH for video files (mp4, m4v, mov, avi, mkv, webm)
    2. For each video:
       a. Extract metadata (duration, fps, resolution) via ffprobe
       b. Run PySceneDetect to find scene boundaries
       c. For each scene:
          - Extract keyframe → THUMBNAIL_PATH
          - Extract intermediate clip → INTERMEDIATE_PATH
          - Extract final clip → OUTPUT_PATH
          - Insert scene with processing_status='clips_extracted'
       d. Update video status to 'completed'
    3. Returns: {videos_processed, scenes_created, errors}
    """
```

### 2. Transcribe Job

```python
async def transcribe_scenes(handle: JobHandle, batch_size: int = 50, video_id: str = None):
    """
    1. Query scenes with processing_status in ['pending', 'clips_extracted']
    2. Load Voxtral Mini 3B model (CUDA if available)
    3. For each scene:
       a. Extract audio from scene clip using ffmpeg
       b. Run Voxtral transcription
       c. Update scene.transcript
       d. Set processing_status='transcribed'
    4. Unload model to free GPU memory
    5. Returns: {scenes_transcribed, errors}
    """
```

### 3. Caption Job

```python
async def caption_scenes(handle: JobHandle, batch_size: int = 50, video_id: str = None):
    """
    Two-stage captioning with rate limiting:

    1. Query scenes with processing_status='transcribed'
    2. For each scene:
       a. Send video clip + transcript to Molmo 2 (OpenRouter)
          Prompt includes transcript context for audio-visual understanding
       b. Extract structured tags using normalize model (free tier)
       c. Generate caption_embedding from tags using Jina CLIP text encoder
       d. Update scene.caption with tags
       e. Delete intermediate clip if configured
       f. Set processing_status='captioned'

    Rate limiting: 20 RPM for free models, 60 RPM for paid models
    Retry: Up to 5 attempts with exponential backoff

    Returns: {scenes_captioned, errors}
    """
```

### 4. Embed Job

```python
async def embed_keyframes(handle: JobHandle, batch_size: int = 100, video_id: str = None):
    """
    1. Query scenes with processing_status='captioned'
    2. For each scene:
       a. Load keyframe from THUMBNAIL_PATH
       b. Generate embedding using Jina CLIP vision encoder
       c. Update scene.image_embedding
       d. Set processing_status='complete'
    3. Returns: {scenes_embedded, errors}
    """
```

## Search Implementation

```python
async def search_scenes(
    query: str | bytes,
    query_type: Literal["text", "image"],
    limit: int = 20,
    threshold: float = 0.5
) -> list[SearchResult]:
    """
    Text query:
      1. Embed query text with Jina CLIP text encoder
      2. Search both caption_embedding and image_embedding
      3. Return max similarity (best of caption or visual match)

    Image query:
      1. Embed query image with Jina CLIP vision encoder
      2. Search image_embedding column only

    SQL (pgvector):
      SELECT *, GREATEST(
        1 - (caption_embedding <=> $1),
        1 - (image_embedding <=> $1)
      ) as similarity
      FROM scenes
      WHERE processing_status = 'complete'
        AND GREATEST(...) > $2
      ORDER BY similarity DESC
      LIMIT $3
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
    "fastapi[standard]>=0.128.0",
    "uvicorn[standard]>=0.34.0",
    "pydantic>=2.12.0",
    "pydantic-settings>=2.7.0",

    # Database
    "sqlalchemy[asyncio]>=2.0.37",
    "asyncpg>=0.30.0",
    "pgvector>=0.4.2",
    "alembic>=1.14.0",

    # AI/ML
    "transformers>=4.57.6",
    "torch>=2.6.0",
    "mistral-common[audio]>=1.0.0",  # Voxtral transcription
    "pillow>=11.1.0",
    "numpy>=2.2.2",

    # Video processing
    "scenedetect[opencv]>=0.6.6",
    "ffmpeg-python>=0.2.0",

    # API clients
    "httpx>=0.28.1",
    "openai>=1.0.0",

    # Async utilities
    "aiofiles>=24.0.0",
    "aiolimiter>=1.0.0",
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
    "lucide-react": "^0.481.0",
    "sonner": "^2.0.0"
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
docker compose up -d postgres

# Run migrations
alembic upgrade head

# Start API server (jobs run in-process)
uvicorn src.main:app --reload

# In another terminal, start frontend
cd frontend && pnpm dev

# Or run everything with docker compose
docker compose up
```

## Environment Example

```bash
# .env
DATABASE_URL=postgresql+asyncpg://broll:broll@localhost:5432/broll
OPENROUTER_API_KEY=sk-or-v1-xxxxx

INPUT_PATH=./data/videos
INTERMEDIATE_PATH=./data/intermediate
OUTPUT_PATH=./data/output
THUMBNAIL_PATH=./data/thumbnails

CAPTION_MODEL=allenai/molmo-2-0829-8b
CLIP_MODEL=jinaai/jina-clip-v2
EMBEDDING_DIM=1024

SCENE_THRESHOLD=27.0
DELETE_INTERMEDIATES=true
MAX_CONCURRENT_JOBS=4
```

## Frontend Routes

| Route | Description |
|-------|-------------|
| `/` | Dashboard with stats, pipeline stepper, job controls |
| `/upload` | Drag-and-drop video upload with progress |
| `/videos` | Paginated video gallery with thumbnails |
| `/videos/[id]` | Video detail with all scenes |
| `/scenes` | Scene browser with status filtering |
| `/search` | Text and image similarity search |
| `/broll-tool` | Paste transcript, get per-sentence B-roll suggestions |

## Future Enhancements

- [ ] Face recognition pipeline (InsightFace/ArcFace) for character matching
- [ ] Webhook notifications on job completion
- [ ] S3/R2 storage backend option
- [ ] Batch video upload API (multiple files in single request)
- [ ] Caption refinement with user feedback
- [ ] Speaker diarization in transcription
