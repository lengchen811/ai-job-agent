FROM python:3.11-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# 系统依赖：faiss 等需要
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制代码、知识库文档与脚本
COPY app ./app
COPY knowledge_base ./knowledge_base
COPY scripts ./scripts

# 数据目录（RAG 索引等，可挂载卷持久化）
RUN mkdir -p /app/data

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]