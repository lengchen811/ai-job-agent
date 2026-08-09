"""Embedding 抽象层。

mock   : 无 Key 时用确定性字符哈希向量（固定维度 256），保证 RAG 可跑、可测、可复现。
qwen   : 通义千问 DashScope 文本向量（text-embedding-v3，OpenAI 兼容端点）。
openai : OpenAI text-embedding-3-small。

对外只暴露 embed_texts()，返回归一化向量列表；RAG 层不感知具体实现。
"""
import hashlib

from ..config import get_settings

settings = get_settings()
MOCK_DIM = 256


class EmbeddingError(RuntimeError):
    pass


def _mock_embed(text: str) -> list[float]:
    """字符级哈希袋，256 维。对中文健壮（同时用字符与双字符指纹）。"""
    vec = [0.0] * MOCK_DIM
    tokens = []
    for ch in text:
        tokens.append(ch)
    for i in range(len(text) - 1):
        tokens.append(text[i : i + 2])
    for tok in tokens:
        h = int(hashlib.md5(tok.encode("utf-8")).hexdigest(), 16)
        vec[h % MOCK_DIM] += 1.0
    norm = sum(v * v for v in vec) ** 0.5
    if norm == 0:
        return vec
    return [v / norm for v in vec]


def _real_embed(texts: list[str]) -> list[list[float]]:
    from langchain_openai import OpenAIEmbeddings

    provider = settings.llm_provider.lower()
    kwargs: dict = {}
    if provider == "qwen":
        if not settings.dashscope_api_key:
            raise EmbeddingError("缺少 DASHSCOPE_API_KEY")
        kwargs = {
            "model": "text-embedding-v3",
            "api_key": settings.dashscope_api_key,
            "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
            "check_embedding_ctx_length": False,
        }
    elif provider == "openai":
        if not settings.openai_api_key:
            raise EmbeddingError("缺少 OPENAI_API_KEY")
        kwargs = {
            "model": "text-embedding-3-small",
            "api_key": settings.openai_api_key,
            "base_url": settings.openai_base_url,
            "check_embedding_ctx_length": False,
        }
    else:
        raise EmbeddingError(f"不支持的 embedding provider: {provider}")

    emb = OpenAIEmbeddings(**kwargs)
    return emb.embed_documents(texts)


def embed_texts(texts: list[str]) -> list[list[float]]:
    """把文本列表编码为归一化向量列表。"""
    if settings.llm_provider.lower() == "mock":
        return [_mock_embed(t) for t in texts]
    return _real_embed(texts)


def embed_query(text: str) -> list[float]:
    if settings.llm_provider.lower() == "mock":
        return _mock_embed(text)
    from langchain_openai import OpenAIEmbeddings

    provider = settings.llm_provider.lower()
    if provider == "qwen":
        kwargs = {
            "model": "text-embedding-v3",
            "api_key": settings.dashscope_api_key,
            "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
            "check_embedding_ctx_length": False,
        }
    else:
        kwargs = {
            "model": "text-embedding-3-small",
            "api_key": settings.openai_api_key,
            "base_url": settings.openai_base_url,
            "check_embedding_ctx_length": False,
        }
    return OpenAIEmbeddings(**kwargs).embed_query(text)


def embed_dim() -> int:
    if settings.llm_provider.lower() == "mock":
        return MOCK_DIM
    # 真实模型维度由首次嵌入决定，由调用方动态设置
    raise EmbeddingError("真实模型维度不固定，请用 embed_texts 动态建库")