"""Fixed-size character chunking.

Follows `chunk_by_char` from anthropic_api/001_chunking.ipynb: windows of `chunk_size`
characters, each starting `chunk_overlap` characters before the previous one ended.
Offsets are returned as well so chunks can be mapped back to document sections.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class CharChunk:
    start: int  # inclusive offset in the source text
    end: int  # exclusive offset
    text: str


def chunk_by_char(text: str, chunk_size: int = 400, chunk_overlap: int = 60) -> list[CharChunk]:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if not 0 <= chunk_overlap < chunk_size:
        raise ValueError("chunk_overlap must be >= 0 and smaller than chunk_size")

    chunks: list[CharChunk] = []
    start_idx = 0
    while start_idx < len(text):
        end_idx = min(start_idx + chunk_size, len(text))
        chunks.append(CharChunk(start_idx, end_idx, text[start_idx:end_idx]))
        start_idx = end_idx - chunk_overlap if end_idx < len(text) else len(text)
    return chunks
