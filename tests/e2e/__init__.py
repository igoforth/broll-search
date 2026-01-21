"""End-to-end tests for AI components.

These tests exercise real models and APIs rather than mocks.
They require:
- GPU or sufficient CPU memory for model loading
- OPENROUTER_API_KEY environment variable for captioning tests
- ffmpeg installed for test media generation

Run with: pytest tests/e2e/ -v
Skip in CI with: pytest -m "not e2e"
"""
