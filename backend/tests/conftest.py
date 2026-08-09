"""测试配置：固定使用 mock provider 与临时 SQLite，保证无 Key 可跑。"""
import os

os.environ["LLM_PROVIDER"] = "mock"
os.environ["DATABASE_URL"] = "sqlite:///:memory:"