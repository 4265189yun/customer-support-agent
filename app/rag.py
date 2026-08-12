import atexit
import os
import re
import uuid
from functools import lru_cache
from pathlib import Path

from fastembed import TextEmbedding
from qdrant_client import QdrantClient, models

from app.llm import complete


ROOT = Path(__file__).resolve().parent.parent
KNOWLEDGE_PATH = ROOT / "knowledge" / "order_policy.md"
DATA_DIR = Path(os.getenv("APP_DATA_DIR", ROOT / "data"))
COLLECTION = "order_policies"
MODEL_NAME = "BAAI/bge-small-zh-v1.5"


def load_chunks():
    text = KNOWLEDGE_PATH.read_text(encoding="utf-8")
    sections = re.split(r"^## ", text, flags=re.MULTILINE)[1:]
    return [
        {
            "chunk_id": f"policy-{index}",
            "title": section.splitlines()[0].strip(),
            "content": "\n".join(section.splitlines()[1:]).strip(),
        }
        for index, section in enumerate(sections, 1)
    ]


@lru_cache(maxsize=1)
def model():
    return TextEmbedding(model_name=MODEL_NAME)


@lru_cache(maxsize=1)
def client():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    return QdrantClient(path=str(DATA_DIR / "qdrant"))


def close_client():
    if client.cache_info().currsize:
        client().close()


atexit.register(close_client)


def ensure_index():
    store = client()
    if store.collection_exists(COLLECTION):
        return
    store.create_collection(
        collection_name=COLLECTION,
        vectors_config=models.VectorParams(size=512, distance=models.Distance.COSINE),
    )
    chunks = load_chunks()
    passages = [f"{item['title']}：{item['content']}" for item in chunks]
    store.upsert(
        collection_name=COLLECTION,
        wait=True,
        points=[
            models.PointStruct(
                id=str(uuid.uuid5(uuid.NAMESPACE_URL, item["chunk_id"])),
                vector=vector.tolist(),
                payload=item,
            )
            for item, vector in zip(chunks, model().passage_embed(passages))
        ],
    )


def search(question, top_k=3, min_score=0.5):
    ensure_index()
    vector = next(model().query_embed([question]))
    points = client().query_points(
        collection_name=COLLECTION,
        query=vector.tolist(),
        with_payload=True,
        limit=top_k,
        score_threshold=min_score,
    ).points
    return [{**point.payload, "score": round(point.score, 4)} for point in points]


def answer(question, search_fn=search, complete_fn=complete):
    matches = search_fn(question)
    if not matches:
        return {"answer": "知识库中没有足够的相关资料。", "sources": [], "total_tokens": 0}

    context = "\n\n".join(
        f"[来源：{item['title']}]\n{item['content']}" for item in matches
    )
    response = complete_fn(
        [
            {
                "role": "system",
                "content": "你是订单客服助手，只能根据资料回答；资料不足时明确说不知道。",
            },
            {"role": "user", "content": f"资料：\n{context}\n\n用户问题：{question}"},
        ]
    )
    return {
        "answer": response["choices"][0]["message"]["content"],
        "sources": [
            {"chunk_id": item["chunk_id"], "title": item["title"], "score": item["score"]}
            for item in matches
        ],
        "total_tokens": response.get("usage", {}).get("total_tokens", 0),
    }
