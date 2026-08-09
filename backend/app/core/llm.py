"""大模型抽象层。

支持三种 provider（通过 LLM_PROVIDER 配置）：
- qwen   : 通义千问（DashScope OpenAI 兼容端点）
- openai : OpenAI 或任意 OpenAI 兼容接口
- mock   : 无 Key 模式，返回确定性结果，用于本地跑通与自动化测试

对外只暴露一个核心函数 extract_structured()，Agent 层不感知具体模型。
"""
import json
import re
from typing import Any, Callable, get_args, get_origin

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from ..config import get_settings

settings = get_settings()


class LLMError(RuntimeError):
    """LLM 调用或解析失败。"""


def _build_model():
    provider = settings.llm_provider.lower()
    if provider == "qwen":
        if not settings.dashscope_api_key:
            raise LLMError("LLM_PROVIDER=qwen 但缺少 DASHSCOPE_API_KEY（见 .env）")
        return ChatOpenAI(
            model=settings.dashscope_model,
            api_key=settings.dashscope_api_key,
            base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
            temperature=0.2,
            model_kwargs={"response_format": {"type": "json_object"}},  # 强制输出合法 JSON
        )
    if provider == "openai":
        if not settings.openai_api_key:
            raise LLMError("LLM_PROVIDER=openai 但缺少 OPENAI_API_KEY（见 .env）")
        return ChatOpenAI(
            model=settings.openai_model,
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
            temperature=0.2,
            model_kwargs={"response_format": {"type": "json_object"}},  # 强制输出合法 JSON
        )
    if provider == "mock":
        return None  # mock 模式不真正调用模型
    raise LLMError(f"未知 LLM_PROVIDER: {provider}")


def _extract_json(text: str) -> Any:
    """从模型输出中稳健地提取 JSON（dict 或 list）。"""
    text = text.strip()
    # 尝试直接解析
    try:
        data = json.loads(text)
        if isinstance(data, (dict, list)):
            return data
    except json.JSONDecodeError:
        pass
    # 剥掉 markdown 代码块
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    if fence:
        try:
            data = json.loads(fence.group(1))
            if isinstance(data, (dict, list)):
                return data
        except json.JSONDecodeError:
            pass
    # 兜底：括号配对解析（只取真正闭合的 JSON，忽略尾部多余文字）
    for open_ch, close_ch in (("{", "}"), ("[", "]")):
        start = text.find(open_ch)
        if start == -1:
            continue
        depth, in_str, esc = 0, False, False
        for i in range(start, len(text)):
            ch = text[i]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
            else:
                if ch == '"':
                    in_str = True
                elif ch == open_ch:
                    depth += 1
                elif ch == close_ch:
                    depth -= 1
                    if depth == 0:
                        try:
                            data = json.loads(text[start : i + 1])
                            if isinstance(data, (dict, list)):
                                return data
                        except json.JSONDecodeError:
                            break
    raise LLMError("无法从模型输出中解析 JSON")


_PREFERRED_STRING_FIELDS = (
    "rewritten", "text", "content", "question", "answer", "full_text",
    "summary", "name", "skill", "action", "reason", "reference_answer",
)


def _pick_string_field(model) -> str | None:
    """为字符串→模型封装选一个最可能承载内容的 str 字段。"""
    for fname, f in model.model_fields.items():
        if f.annotation is str and fname in _PREFERRED_STRING_FIELDS:
            return fname
    for fname, f in model.model_fields.items():
        if f.annotation is str:
            return fname
    return None


def _coerce_list_item(item, item_type):
    """规整 list 中的单个元素：dict→模型字段规整；字符串→封装成模型（qwen 常见把对象压成字符串）。"""
    if isinstance(item, dict):
        return _coerce_dict(item, item_type)
    if isinstance(item, str) and hasattr(item_type, "model_fields"):
        field = _pick_string_field(item_type)
        return {field: item} if field else item
    return item


def _coerce_value(value, annotation):
    """把 LLM 输出的值规整到目标注解类型（容忍 list<->str、对象压成字符串等偏差）。"""
    origin = get_origin(annotation)
    if origin is list:
        args = get_args(annotation)
        item_type = args[0] if args else None
        if isinstance(value, list):
            if item_type and hasattr(item_type, "model_fields"):
                return [_coerce_list_item(v, item_type) for v in value]
            return value
        if isinstance(value, str):
            if item_type and hasattr(item_type, "model_fields"):
                return [_coerce_list_item(value, item_type)]
            parts = [p.strip() for p in re.split(r"[、,，/；;]", value) if p.strip()]
            return parts or [value]
        return value
    if annotation is str:
        if isinstance(value, list):
            return "、".join(str(v) for v in value)
        return value
    if isinstance(value, dict) and hasattr(annotation, "model_fields"):
        return _coerce_dict(value, annotation)
    return value


def _coerce_dict(data, model):
    """按模型字段注解规整一个 dict。"""
    if not isinstance(data, dict):
        return data
    out = {}
    for k, v in data.items():
        field = model.model_fields.get(k)
        if field is None:
            out[k] = v
            continue
        out[k] = _coerce_value(v, field.annotation)
    return out


def _validate(schema: Any, data: Any) -> Any:
    """按 schema 校验数据（先做类型规整），支持 Pydantic 模型与 list[Model]。"""
    origin = get_origin(schema)
    if origin is list:
        item = get_args(schema)[0]
        data = _coerce_value(data, schema)
        return [item.model_validate(x) for x in data]
    data = _coerce_dict(data, schema)
    return schema.model_validate(data)


def _schema_example(schema: Any) -> str:
    """生成含精确字段名的 JSON 示例，用于约束 LLM 输出结构。"""
    origin = get_origin(schema)
    if origin is list:
        item = get_args(schema)[0]
        return json.dumps([item().model_dump()], ensure_ascii=False, indent=2)
    return schema().model_dump_json(indent=2, ensure_ascii=False)


def extract_structured(
    schema: Any,
    system_prompt: str,
    user_prompt: str,
    *,
    mock_factory: Callable[[], Any],
) -> Any:
    """调用 LLM 抽取结构化对象，校验后返回。

    支持 Pydantic 模型，也支持 list[Model]（如多条话术）。
    mock 模式下直接调用 mock_factory 生成确定性结果，
    保证无 Key 时整套流程可运行、可测试。
    """
    if settings.llm_provider.lower() == "mock":
        return _validate(schema, mock_factory())

    model = _build_model()
    try:
        # 注入精确的目标 JSON 结构，避免 LLM 输出字段名与 schema 不一致
        hint = (
            "【输出格式】只输出一个 JSON，字段名务必与下面示例的结构/键名完全一致。"
            "示例中的空值和空数组只是占位，请用真实内容填充完整，不要照抄空值。\n"
            + _schema_example(schema)
        )
        resp = model.invoke(
            [SystemMessage(content=system_prompt + "\n" + hint), HumanMessage(content=user_prompt)]
        )
        data = _extract_json(resp.content if isinstance(resp.content, str) else str(resp.content))
        return _validate(schema, data)
    except LLMError:
        raise
    except Exception as exc:  # 网络/模型/校验等异常统一包装
        raise LLMError(f"LLM 调用失败: {exc}") from exc