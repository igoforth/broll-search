# B-Roll Video Search System

AI-powered B-roll footage search using scene detection, visual embeddings, and natural language captioning.

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              FastAPI Server                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────────────┐   │
│  │                    In-Memory Async Job Queue                         │   │
│  │   ┌─────────┐   ┌─────────┐   ┌─────────┐   ┌─────────┐              │   │
│  │   │ Worker  │   │ Worker  │   │ Worker  │   │ Worker  │  (N workers) │   │
│  │   └─────────┘   └─────────┘   └─────────┘   └─────────┘              │   │
│  └──────────────────────────────────────────────────────────────────────┘   │
│         │                 │                  │                              │
│         ▼                 ▼                  ▼                              │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐   │
│  │   Ingest    │    │   Caption   │    │    Embed    │    │   Search    │   │
│  │    Job      │    │    Job      │    │    Job      │    │     API     │   │
│  └─────────────┘    └─────────────┘    └─────────────┘    └─────────────┘   │
│         │                 │                  │                   │          │
│         ▼                 ▼                  ▼                   ▼          │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐   │
│  │  PyScene    │    │  OpenRouter │    │   SigLIP 2  │    │  pgvector   │   │
│  │  Detect     │    │  (Molmo 2)  │    │   (local)   │    │             │   │
│  │             │    │ VIDEO input │    │ IMAGE input │    │             │   │
│  └─────────────┘    └─────────────┘    └─────────────┘    └─────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                           PostgreSQL 18 + pgvector                          │
├─────────────────────────────────────────────────────────────────────────────┤
│  videos: id, path, filename, duration, status, created_at                   │
│  scenes: id, video_id, start_time, end_time, keyframe_path, scene_path,     │
│          caption, caption_embedding (vector), siglip_embedding (vector)     │
└─────────────────────────────────────────────────────────────────────────────┘
```

**Processing Flow:**
- **Ingest**: Extract scene clips (video) + keyframes (image) from source videos
- **Caption**: Send scene clips (video) to Molmo 2 for temporal understanding
- **Embed**: Send keyframes (image) to SigLIP 2 for visual similarity search

**Note**: Jobs are processed in-memory. Job state is lost on server restart. 
For persistence, check job progress via the API or query scene processing_status in the database.

## Tech Stack

- **Runtime**: Python 3.12+
- **Framework**: FastAPI + uvicorn
- **Job Queue**: In-memory async queue (asyncio + background tasks)
- **Database**: PostgreSQL 18 with pgvector extension
- **Video Processing**: PySceneDetect, ffmpeg-python
- **AI Models**:
  - Captioning: Molmo 2 8B via OpenRouter
  - Embeddings: SigLIP 2 (google/siglip2-so400m-patch14-384) local
- **Vector Search**: pgvector with HNSW indexing

## Project Structure

```
broll-search/
├── src/
│   ├── __init__.py
│   ├── main.py                 # FastAPI app entrypoint
│   ├── config.py               # Pydantic settings (env-based config)
│   ├── db/
│   │   ├── __init__.py
│   │   ├── models.py           # SQLAlchemy models
│   │   ├── session.py          # Async session factory
│   │   └── migrations/         # Alembic migrations
│   ├── api/
│   │   ├── __init__.py
│   │   ├── routes.py           # API endpoints
│   │   └── schemas.py          # Pydantic request/response schemas
│   ├── jobs/
│   │   ├── __init__.py
│   │   ├── queue.py            # In-memory async job queue
│   │   ├── ingest.py           # Video → scenes/keyframes job
│   │   ├── caption.py          # Keyframes → captions job
│   │   └── embed.py            # Keyframes → SigLIP embeddings job
│   ├── services/
│   │   ├── __init__.py
│   │   ├── scene_detect.py     # PySceneDetect wrapper
│   │   ├── captioning.py       # OpenRouter/Molmo client (video input)
│   │   ├── embedding.py        # SigLIP model wrapper (image input)
│   │   └── search.py           # Vector similarity search
│   └── utils/
│       ├── __init__.py
│       ├── video.py            # ffmpeg helpers
│       └── cleanup.py          # Intermediate file deletion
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
INTERMEDIATE_PATH=/data/intermediate # Temp keyframes/scenes (auto-cleaned)
OUTPUT_PATH=/data/output             # Final scene clips for download
THUMBNAIL_PATH=/data/thumbnails      # Keyframe thumbnails

# Model config
CAPTION_MODEL=allenai/molmo-2-0829-8b  # OpenRouter model ID
SIGLIP_MODEL=google/siglip2-so400m-patch14-384
EMBEDDING_DIM=768                      # SigLIP 2 output dimension

# Processing
SCENE_THRESHOLD=27.0          # PySceneDetect content threshold
KEYFRAME_POSITION=middle      # Extract from: start, middle, end of scene
DELETE_INTERMEDIATES=true     # Clean up after each job step
MAX_CONCURRENT_JOBS=4
```

## Database Schema

```sql
-- Enable pgvector
CREATE EXTENSION IF NOT EXISTS vector;

-- Videos table
CREATE TABLE videos (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    path TEXT NOT NULL UNIQUE,
    filename TEXT NOT NULL,
    duration_seconds FLOAT,
    frame_rate FLOAT,
    resolution TEXT,
    status TEXT DEFAULT 'pending', -- pending, processing, completed, failed
    error_message TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Scenes table (contains captions and embeddings directly)
CREATE TABLE scenes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    video_id UUID REFERENCES videos(id) ON DELETE CASCADE,
    scene_index INTEGER NOT NULL,
    start_time FLOAT NOT NULL,
    end_time FLOAT NOT NULL,
    duration FLOAT GENERATED ALWAYS AS (end_time - start_time) STORED,
    keyframe_path TEXT,               -- Thumbnail image (for SigLIP + display)
    scene_clip_path TEXT,             -- Intermediate video clip (deleted after captioning)
    scene_path TEXT,                  -- Final extracted clip (in OUTPUT_PATH for download)
    caption TEXT,                     -- Generated by Molmo 2 from video clip
    caption_embedding vector(1152),   -- Caption embedded with SigLIP text encoder
    siglip_embedding vector(1152),    -- Keyframe embedded with SigLIP vision encoder
    processing_status TEXT DEFAULT 'pending', -- pending, captioned, embedded, complete
    created_at TIMESTAMPTZ DEFAULT NOW(),
    
    UNIQUE(video_id, scene_index)
);

-- Indexes for vector search (HNSW for fast approximate nearest neighbor)
CREATE INDEX ON scenes USING hnsw (siglip_embedding vector_cosine_ops);
CREATE INDEX ON scenes USING hnsw (caption_embedding vector_cosine_ops);
CREATE INDEX ON scenes (video_id);
CREATE INDEX ON scenes (processing_status);
```

## API Endpoints

### Job Management

#### `POST /jobs/ingest`
Scan input path, detect scenes, extract keyframes.

```json
// Request (optional filters)
{
  "filename_pattern": "*.mp4",  // Optional glob pattern
  "force_reprocess": false
}

// Response
{
  "job_id": "uuid",
  "status": "queued",
  "videos_found": 15
}
```

#### `POST /jobs/caption`
Process pending keyframes through Molmo 2, generate captions and caption embeddings.

```json
// Request
{
  "batch_size": 50,           // Scenes per batch
  "video_id": "uuid"          // Optional: limit to specific video
}

// Response
{
  "job_id": "uuid",
  "status": "queued", 
  "scenes_pending": 234
}
```

#### `POST /jobs/embed`
Generate SigLIP embeddings for keyframes.

```json
// Request
{
  "batch_size": 100,
  "video_id": "uuid"          // Optional
}

// Response
{
  "job_id": "uuid",
  "status": "queued",
  "scenes_pending": 234
}
```

#### `GET /jobs/{job_id}`
Check job status.

```json
{
  "job_id": "uuid",
  "type": "ingest",
  "status": "running",        // queued, running, completed, failed
  "progress": 0.45,
  "started_at": "2026-01-18T10:00:00Z",
  "completed_at": null,
  "error": null
}
```

### Search

#### `POST /search`
Query by text or image.

```json
// Text search
{
  "query_type": "text",
  "query": "person walking through office hallway",
  "limit": 20,
  "threshold": 0.5            // Minimum similarity score
}

// Image search
{
  "query_type": "image",
  "image_base64": "...",      // Base64 encoded image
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
      "caption": "Woman in business attire walking down modern office corridor",
      "similarity_score": 0.87,
      "thumbnail_url": "/scenes/{scene_id}/thumbnail"
    }
  ],
  "total": 1,
  "query_time_ms": 23
}
```

### Scene Assets

#### `GET /scenes/{scene_id}/thumbnail`
Returns keyframe image (JPEG).

#### `GET /scenes/{scene_id}/download`
Returns extracted scene clip (MP4).

#### `GET /scenes/{scene_id}`
Returns scene metadata.

```json
{
  "id": "uuid",
  "video_id": "uuid",
  "video_filename": "corporate_broll_01.mp4",
  "scene_index": 5,
  "start_time": 45.2,
  "end_time": 52.8,
  "duration": 7.6,
  "caption": "Woman in business attire walking down modern office corridor",
  "thumbnail_url": "/scenes/{scene_id}/thumbnail",
  "download_url": "/scenes/{scene_id}/download"
}
```

## Job Processing Pipeline

### In-Memory Job Queue

```python
# src/jobs/queue.py
import asyncio
from uuid import uuid4
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Callable, Any
from collections.abc import Coroutine

class JobStatus(Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"

@dataclass
class Job:
    id: str = field(default_factory=lambda: str(uuid4()))
    type: str = ""
    status: JobStatus = JobStatus.QUEUED
    progress: float = 0.0
    result: Any = None
    error: str | None = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    started_at: datetime | None = None
    completed_at: datetime | None = None

class JobQueue:
    def __init__(self, max_concurrent: int = 4):
        self.jobs: dict[str, Job] = {}
        self.queue: asyncio.Queue[tuple[Job, Callable]] = asyncio.Queue()
        self.max_concurrent = max_concurrent
        self._workers: list[asyncio.Task] = []
    
    async def start(self):
        """Start worker tasks on app startup."""
        for _ in range(self.max_concurrent):
            task = asyncio.create_task(self._worker())
            self._workers.append(task)
    
    async def stop(self):
        """Cancel workers on app shutdown."""
        for task in self._workers:
            task.cancel()
    
    async def enqueue(
        self, 
        job_type: str, 
        fn: Callable[..., Coroutine], 
        **kwargs
    ) -> Job:
        job = Job(type=job_type)
        self.jobs[job.id] = job
        await self.queue.put((job, fn, kwargs))
        return job
    
    def get(self, job_id: str) -> Job | None:
        return self.jobs.get(job_id)
    
    async def _worker(self):
        while True:
            job, fn, kwargs = await self.queue.get()
            job.status = JobStatus.RUNNING
            job.started_at = datetime.utcnow()
            try:
                job.result = await fn(job=job, **kwargs)
                job.status = JobStatus.COMPLETED
            except Exception as e:
                job.status = JobStatus.FAILED
                job.error = str(e)
            finally:
                job.completed_at = datetime.utcnow()
                self.queue.task_done()

# Global instance, initialized in main.py lifespan
job_queue: JobQueue = None
```

### 1. Ingest Job (`/jobs/ingest`)

```python
async def ingest_videos(ctx, filename_pattern: str = "*.mp4"):
    """
    1. Scan INPUT_PATH for video files
    2. For each video:
       a. Extract metadata (duration, fps, resolution)
       b. Run PySceneDetect to find scene boundaries
       c. For each scene:
          - Extract scene clip (full video segment) → INTERMEDIATE_PATH (for captioning)
          - Extract keyframe (middle of scene) → THUMBNAIL_PATH (for search results)
          - Copy scene clip → OUTPUT_PATH (for download)
          - Insert scene record into DB
       d. Update video status to 'scenes_detected'
    3. Scene clips in INTERMEDIATE_PATH are deleted after captioning
    
    Note: We extract both the full scene clip (for Molmo 2 video captioning)
    and a single keyframe (for SigLIP embedding + thumbnails).
    """
```

### 2. Caption Job (`/jobs/caption`)

```python
async def caption_scenes(ctx, batch_size: int = 50, video_id: str = None):
    """
    1. Query scenes with processing_status='pending' (or 'scenes_extracted')
    2. For each scene:
       a. Load the extracted scene clip (short video, not keyframe)
       b. Send video clip to OpenRouter (Molmo 2) with prompt:
          "Describe this video clip in one detailed sentence. 
           Focus on: who is visible, what actions they perform, 
           the setting, and any notable movement or changes. 
           Do not speculate about narrative context."
       c. Generate caption embedding using SigLIP text encoder
       d. Update scene record with caption + embedding
       e. Delete scene clip from INTERMEDIATE_PATH if configured
    3. Update processing_status to 'captioned'
    
    Note: Molmo 2 accepts native video input, capturing motion and 
    temporal context that single keyframes would miss. This is critical
    for B-roll where actions like "walking", "typing", "shaking hands"
    can't be inferred from a still image.
    """
```

### 3. Embed Job (`/jobs/embed`)

```python
async def embed_keyframes(ctx, batch_size: int = 100, video_id: str = None):
    """
    1. Query scenes with processing_status='captioned' (or needs embedding)
    2. For each batch:
       a. Load keyframe images from THUMBNAIL_PATH
       b. Run through SigLIP 2 vision encoder
       c. Update scene record with siglip_embedding
    3. Update processing_status to 'complete'
    
    Note: SigLIP embeddings are generated from keyframes (still images),
    not video clips. This enables image-to-image similarity search
    for queries like "find scenes that look like this reference image".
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
      1. Embed query text with SigLIP text encoder
      2. Search both caption_embedding and siglip_embedding
      3. Combine results (caption matches weighted for semantic, siglip for visual)
    
    Image query:
      1. Embed query image with SigLIP vision encoder
      2. Search siglip_embedding column
      3. Return ranked results
    
    SQL (pgvector):
      SELECT *, 1 - (siglip_embedding <=> $1) as similarity
      FROM scenes
      WHERE 1 - (siglip_embedding <=> $1) > $2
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
    "fastapi[standard]>=0.128.0",
    "uvicorn[standard]>=0.34.0",
    "pydantic>=2.12.0",
    "pydantic-settings>=2.7.0",
    "sqlalchemy[asyncio]>=2.0.37",
    "asyncpg>=0.30.0",
    "pgvector>=0.4.2",
    "alembic>=1.14.0",
    "httpx>=0.28.1",
    "scenedetect[opencv]>=0.6.6",
    "ffmpeg-python>=0.2.0",
    "transformers>=4.57.6",
    "torch>=2.6.0",
    "pillow>=11.1.0",
    "numpy>=2.2.2",
]

[[tool.uv.index]]
name = "pytorch"
url = "https://download.pytorch.org/whl/nightly/cu129"

[[tool.uv.index]]
name = "triton-nightly"
url = "https://aiinfra.pkgs.visualstudio.com/PublicPackages/_packaging/Triton-Nightly/pypi/simple/"

[[tool.uv.index]]
name = "scientific-python-nightly-wheels"
url = "https://pypi.anaconda.org/scientific-python-nightly-wheels/simple/"
```

## Running Locally

```bash
# Start postgres
docker compose up -d postgres

# Run migrations
alembic upgrade head

# Start API server (jobs run in-process)
uvicorn src.main:app --reload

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
SIGLIP_MODEL=google/siglip2-so400m-patch14-384
EMBEDDING_DIM=1152

SCENE_THRESHOLD=27.0
DELETE_INTERMEDIATES=true
MAX_CONCURRENT_JOBS=4
```

## Future Enhancements

- [ ] Face recognition pipeline (InsightFace/ArcFace) for character matching
- [ ] Video-native captioning with Molmo 2 (short clips instead of keyframes)
- [ ] Webhook notifications on job completion
- [ ] S3/R2 storage backend option
- [ ] Batch video upload API
- [ ] Caption refinement with user feedback
- [ ] Multi-frame context for better action detection
