"""测量真实 RAG 检索延迟（使用配置的真实 embedding 模型）。

用法（在 backend 目录，确保 .env 已配 qwen/openai key）：
    python -m scripts.measure_rag_perf
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings
from app.core import embeddings
from app.core.rag_store import RAGStore, DEFAULT_CHUNK_SIZE, DEFAULT_OVERLAP

settings = get_settings()


def _load_or_build() -> RAGStore:
    index_path = Path(settings.kb_index_path)
    if index_path.exists():
        store = RAGStore.load(index_path)
        # 校验维度是否与当前 embedding 一致；不一致说明是旧模型建的，需重建
        try:
            probe_dim = len(embeddings.embed_query("维度探测"))
            if probe_dim != store.dim:
                print(f"⚠️ 索引维度 {store.dim} 与当前模型 {probe_dim} 不一致，重新构建...")
                store = RAGStore.build(settings.kb_docs_dir, DEFAULT_CHUNK_SIZE, DEFAULT_OVERLAP)
                store.save(index_path)
                print("已重建:", len(store.chunks), "chunks, dim", store.dim)
        except Exception as exc:
            print(f"⚠️ 维度探测失败({exc})，尝试重建...")
            store = RAGStore.build(settings.kb_docs_dir, DEFAULT_CHUNK_SIZE, DEFAULT_OVERLAP)
            store.save(index_path)
        return store
    print("首次构建索引中（较慢）...")
    store = RAGStore.build(settings.kb_docs_dir, DEFAULT_CHUNK_SIZE, DEFAULT_OVERLAP)
    store.save(index_path)
    print("已构建:", len(store.chunks), "chunks, dim", store.dim)
    return store


def main() -> None:
    print("provider:", settings.llm_provider)
    if settings.llm_provider == "mock":
        print("⚠️ 当前是 mock 模式，测得的是本地哈希向量速度，不代表真实模型。请先配置 qwen/openai。")

    store = _load_or_build()

    queries = ["RAG 知识库 向量检索", "打招呼话术 求职", "简历优化 量化指标", "AI 应用开发实习岗位"]
    times: list[float] = []
    for q in queries:
        for _ in range(5):
            t0 = time.perf_counter()
            store.retrieve(q, k=3)
            times.append((time.perf_counter() - t0) * 1000)

    times.sort()
    n = len(times)
    print(f"\n共测 {n} 次单次检索（含向量化 + FAISS）")
    print(f"  平均: {sum(times) / n:.1f} ms")
    print(f"  中位: {times[n // 2]:.1f} ms")
    print(f"  最少: {times[0]:.1f} ms  |  最多: {times[-1]:.1f} ms")


if __name__ == "__main__":
    main()