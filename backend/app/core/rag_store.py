"""RAG 知识库：增量建库、持久化、检索。

数据来源：knowledge_base/ 下的 .md/.txt 文档（岗位JD样本、简历范例、求职技巧等）。
构建：文档 → 分块 → 向量化 → FAISS 索引。
检索：向量相似度，返回相关分块与来源。
"""
import os
from dataclasses import dataclass, field
from pathlib import Path

import faiss
import numpy as np

from . import embeddings
from ..config import get_settings

settings = get_settings()

DEFAULT_CHUNK_SIZE = 500
DEFAULT_OVERLAP = 100


@dataclass
class RetrievedChunk:
    text: str
    score: float
    source: str


@dataclass
class RAGStore:
    index: faiss.Index
    chunks: list[str]
    sources: list[str]
    dim: int
    _meta: dict = field(default_factory=dict)

    @classmethod
    def build(cls, docs_dir: str | Path, chunk_size: int = DEFAULT_CHUNK_SIZE,
              overlap: int = DEFAULT_OVERLAP) -> "RAGStore":
        """从目录构建索引。不留索引时，向量由当前 provider 生成。"""
        text_chunks: list[str] = []
        sources: list[str] = []
        for path in sorted(Path(docs_dir).glob("*.md")) + sorted(Path(docs_dir).glob("*.txt")):
            content = path.read_text(encoding="utf-8")
            for chunk in _split(content, chunk_size, overlap):
                text_chunks.append(chunk)
                sources.append(path.name)

        if not text_chunks:
            raise ValueError(f"知识库目录为空: {docs_dir}")

        vecs = np.array(embeddings.embed_texts(text_chunks)).astype("float32")
        dim = vecs.shape[1]
        index = faiss.IndexFlatIP(dim)  # 内积（向量已归一化 = 余弦）
        index.add(vecs)
        return cls(index=index, chunks=text_chunks, sources=sources, dim=dim)

    def retrieve(self, query: str, k: int = 3) -> list[RetrievedChunk]:
        if not self.chunks:
            return []
        q = np.array([embeddings.embed_query(query)]).astype("float32")
        scores, idxs = self.index.search(q, min(k, len(self.chunks)))
        out = []
        for score, i in zip(scores[0], idxs[0]):
            if i < 0:
                continue
            out.append(RetrievedChunk(text=self.chunks[i], score=float(score), source=self.sources[i]))
        return out

    def save(self, path: str | Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        meta = {
            "dim": self.dim,
            "chunks": self.chunks,
            "sources": self.sources,
        }
        with open(path.with_suffix(".json"), "w", encoding="utf-8") as f:
            import json

            json.dump(meta, f, ensure_ascii=False)
        faiss.write_index(self.index, str(path))

    @classmethod
    def load(cls, path: str | Path) -> "RAGStore":
        path = Path(path)
        import json

        with open(path.with_suffix(".json"), encoding="utf-8") as f:
            meta = json.load(f)
        index = faiss.read_index(str(path))
        return cls(
            index=index,
            chunks=meta["chunks"],
            sources=meta["sources"],
            dim=meta["dim"],
        )

    def context(self, query: str, k: int = 3) -> str:
        """把检索结果拼成给 LLM 的上下文文本。"""
        parts = []
        for c in self.retrieve(query, k):
            parts.append(f"【{c.source}】\n{c.text}")
        return "\n\n".join(parts)


def _split(text: str, chunk_size: int, overlap: int) -> list[str]:
    """按段落粗切后，用滑动窗口合并成 chunk。"""
    paras = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks: list[str] = []
    current = ""
    for p in paras:
        if len(current) + len(p) + 1 <= chunk_size:
            current = (current + "\n\n" + p).strip()
        else:
            if current:
                chunks.append(current)
            # 超长段落按字符硬切
            if len(p) > chunk_size:
                for i in range(0, len(p), chunk_size - overlap):
                    chunks.append(p[i : i + chunk_size])
                current = ""
            else:
                current = p
    if current:
        chunks.append(current)
    return chunks or ([text] if text.strip() else [])


# 模块级默认实例（懒加载）
_default_store: RAGStore | None = None


def _dim_matches(store: "RAGStore") -> bool:
    """校验索引维度与当前 embedding 是否一致（不一致说明是旧模型建的）。"""
    try:
        return len(embeddings.embed_query("维度探测")) == store.dim
    except Exception:
        return False


def get_store() -> RAGStore:
    global _default_store
    if _default_store is None:
        index_path = Path(settings.kb_index_path)
        if index_path.exists():
            _default_store = RAGStore.load(index_path)
            # 维度不匹配时重建（例如从 mock 切到真实模型）
            if not _dim_matches(_default_store):
                docs_dir = Path(settings.kb_docs_dir)
                _default_store = RAGStore.build(docs_dir)
                _default_store.save(index_path)
        else:
            docs_dir = Path(settings.kb_docs_dir)
            if docs_dir.exists():
                _default_store = RAGStore.build(docs_dir)
                _default_store.save(index_path)
            else:
                _default_store = RAGStore.build(Path(__file__).resolve().parent.parent / "knowledge_base")
    return _default_store