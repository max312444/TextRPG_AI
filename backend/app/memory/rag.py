"""
rag.py
pgvector 기반 RAG 메모리 시스템

임베딩 모델: paraphrase-multilingual-MiniLM-L12-v2 (384-dim)
한국어 최적화 다국어 모델 (무료, 로컬 실행)
"""

import asyncio
from sentence_transformers import SentenceTransformer
from ..database import get_pool
from ..config import settings

# 임베딩 모델 로드 (앱 시작 시 1회)
_model: SentenceTransformer | None = None


def _get_model() -> SentenceTransformer:
    global _model
    if _model is None:
        _model = SentenceTransformer(settings.EMBEDDING_MODEL)
    return _model


async def _embed(text: str) -> list[float]:
    """텍스트 → 384-dim 벡터 (CPU 비동기)"""
    loop = asyncio.get_event_loop()
    model = _get_model()
    vector = await loop.run_in_executor(None, lambda: model.encode(text).tolist())
    return vector


async def save_memory(player_id: int, content: str, memory_type: str = "event") -> int:
    """
    이벤트 텍스트를 임베딩하여 memories 테이블에 저장.
    반환: 저장된 memory ID
    """
    vector = await _embed(content)
    pool   = await get_pool()

    async with pool.acquire() as conn:
        memory_id = await conn.fetchval("""
            INSERT INTO memories (player_id, content, memory_type, embedding)
            VALUES ($1, $2, $3, $4::vector)
            RETURNING id
        """, player_id, content, memory_type, str(vector))

    return memory_id


async def search_memory(
    player_id: int,
    query: str,
    top_k: int = 3,
    memory_type: str | None = None,
) -> list[dict]:
    """
    쿼리와 가장 유사한 기억 top_k개 반환.
    cosine distance 기준 정렬.
    """
    vector = await _embed(query)
    pool   = await get_pool()

    type_filter = "AND memory_type = $4" if memory_type else ""
    params      = [player_id, str(vector), top_k]
    if memory_type:
        params.append(memory_type)

    async with pool.acquire() as conn:
        rows = await conn.fetch(f"""
            SELECT id, content, memory_type, created_at,
                   1 - (embedding <=> $2::vector) AS similarity
            FROM memories
            WHERE player_id = $1 {type_filter}
            ORDER BY embedding <=> $2::vector
            LIMIT $3
        """, *params)

    return [
        {
            "id":          r["id"],
            "content":     r["content"],
            "memory_type": r["memory_type"],
            "similarity":  round(float(r["similarity"]), 4),
            "created_at":  r["created_at"].isoformat(),
        }
        for r in rows
    ]
