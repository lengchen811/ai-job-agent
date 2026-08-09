"""重建/重载 RAG 知识库索引。

用法：
    python -m scripts.rebuild_kb            # 重建（删除旧索引后重新构建并保存）
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.rag_store import RAGStore
from app.config import get_settings

settings = get_settings()


def main() -> None:
    index_path = Path(settings.kb_index_path)
    if index_path.exists():
        index_path.unlink()
    store = RAGStore.build(settings.kb_docs_dir)
    store.save(index_path)
    print(f"✅ 知识库已重建：{len(store.chunks)} 个分块，维度 {store.dim}")
    print(f"   索引：{index_path}")


if __name__ == "__main__":
    main()