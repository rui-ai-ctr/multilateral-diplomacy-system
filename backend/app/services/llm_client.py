"""DeepSeek 接入：密钥保管、连通性校验与调用。

密钥来源优先级：页面填写（仅内存或本机文件） > .env 中的 LLM_API_KEY > 未配置（使用内置规则引擎）。
接口只返回密钥末 4 位；文件存放在用户目录而不是项目目录，避免随作业一起打包提交。
"""
import asyncio
import json
import logging
import os
import threading
from dataclasses import dataclass
from pathlib import Path

import httpx

from app.core.config import get_settings

MODELS = ("deepseek-flash", "deepseek-v4-pro")
MAX_OUTPUT_TOKENS = 64000  # 给足输出额度，避免长公报的结果被截断
PARSE_TIMEOUT = 300

STATUS_MESSAGES = {
    400: "DeepSeek 拒绝了这次请求，可能是内容审核拦截或原文过长",
    401: "DeepSeek 不接受这个密钥，请检查是否复制完整，或已在平台上被删除",
    402: "DeepSeek 账户余额不足，请充值后再试",
    429: "请求太频繁，已达到 DeepSeek 的速率上限，请稍后再试",
    500: "DeepSeek 服务器出现故障，请稍后再试",
    503: "DeepSeek 服务器繁忙，请稍后再试",
}


class LlmError(Exception):
    """可直接展示给用户的失败原因，不含密钥。"""


@dataclass(frozen=True)
class LlmConfig:
    api_key: str = ""
    model: str = MODELS[0]
    thinking: bool = False
    source: str = "none"  # none | session | file | env
    base_url: str = ""

    @property
    def is_deepseek(self) -> bool:
        return self.source in ("session", "file") or "deepseek" in self.base_url

    @property
    def label(self) -> str:
        return f"DeepSeek {self.model}" if self.is_deepseek else f"大模型 {self.model}"


logger = logging.getLogger("uvicorn.error")
_lock = threading.Lock()
_active: LlmConfig | None = None
_use_proxy = True  # 先走系统代理；代理线路不通时改为直连，并记住能用的那条


def _config_file() -> Path:
    custom = get_settings().LLM_CONFIG_FILE
    return Path(custom) if custom else Path.home() / ".multilateral-diplomacy" / "deepseek.json"


def _load() -> LlmConfig:
    settings = get_settings()
    try:
        saved = json.loads(_config_file().read_text("utf-8"))
        if saved.get("api_key"):
            model = saved.get("model")
            return LlmConfig(str(saved["api_key"]), model if model in MODELS else MODELS[0],
                             bool(saved.get("thinking")), "file", settings.DEEPSEEK_BASE_URL)
    except (OSError, ValueError, AttributeError):
        pass
    if settings.LLM_API_KEY.strip():
        return LlmConfig(settings.LLM_API_KEY.strip(), settings.LLM_MODEL, False, "env", settings.LLM_BASE_URL)
    return LlmConfig(base_url=settings.DEEPSEEK_BASE_URL)


def current() -> LlmConfig:
    global _active
    with _lock:
        if _active is None:
            _active = _load()
        return _active


def public_view() -> dict:
    config = current()
    return {
        "configured": bool(config.api_key),
        "masked_key": f"sk-••••{config.api_key[-4:]}" if config.api_key else "",
        "model": config.model,
        "thinking": config.thinking,
        "source": config.source,
        "engine": config.label if config.api_key else "内置规则引擎",
        "models": list(MODELS),
    }


async def save(api_key: str, model: str, thinking: bool, remember: bool) -> dict:
    """先向 DeepSeek 查询余额来验证密钥（不消耗 token），通过后才保存。"""
    global _active
    existing = current()
    # 已连接时可以只改模型，不重填密钥；.env 里其他厂商的密钥不会被发给 DeepSeek
    key = api_key.strip() or (existing.api_key if existing.is_deepseek else "")
    if not key:
        raise LlmError("请填写 DeepSeek API 密钥")
    if not key.isascii() or any(c.isspace() for c in key) or len(key) < 16:
        raise LlmError("密钥格式不正确，请从 DeepSeek 开放平台完整复制")

    config = LlmConfig(key, model, thinking, "file" if remember else "session", get_settings().DEEPSEEK_BASE_URL)
    info = await _request(config, "GET", "/user/balance", timeout=20)
    balance = [f"{b.get('total_balance')} {b.get('currency')}" for b in info.get("balance_infos") or []]

    path = _config_file()
    with _lock:
        if remember:
            path.parent.mkdir(parents=True, exist_ok=True)
            with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
                json.dump({"api_key": key, "model": model, "thinking": thinking}, f)
        else:
            path.unlink(missing_ok=True)
        _active = config
    return {**public_view(), "balance": "，".join(balance), "available": bool(info.get("is_available"))}


def clear() -> dict:
    """移除页面填写的密钥，本次运行内改用内置规则引擎。"""
    global _active
    with _lock:
        _config_file().unlink(missing_ok=True)
        _active = LlmConfig(base_url=get_settings().DEEPSEEK_BASE_URL)
    return public_view()


async def complete_json(system: str, user: str) -> dict:
    """要求模型返回 JSON 对象；输出不完整时报错，不返回残缺结果。"""
    message = await _chat(system, user, {"response_format": {"type": "json_object"}})
    try:
        result = json.loads(message["content"])
    except (TypeError, ValueError):
        raise LlmError("模型返回的内容不是有效的结构化数据，请重试") from None
    if not isinstance(result, dict):
        raise LlmError("模型返回的内容不是有效的结构化数据，请重试")
    return result


async def search_web(system: str, query: str) -> tuple[str, list[dict]]:
    """由 DeepSeek 联网搜索后作答，返回正文与来源。联网工具只支持文本输出，不能与 JSON 模式同用。"""
    if not (current().api_key and current().is_deepseek):
        raise LlmError("联网生成需要先在“引擎设置”中接入 DeepSeek")
    message = await _chat(system, query, {"tools": [{"type": "deepseek_web_search"}]})
    cited = message.get("annotations") or []
    found = [source for step in message.get("server_tool_calls") or [] for call in step.get("calls") or []
             for source in call.get("sources") or []]
    sources: dict[str, dict] = {}
    for item in [a.get("url_citation") or a for a in cited] or found:
        url = str(item.get("url") or "")
        if url.startswith(("https://", "http://")):
            sources.setdefault(url, {"url": url, "title": str(item.get("title") or url)[:200]})
    return str(message["content"] or "").strip(), list(sources.values())[:12]


async def _chat(system: str, user: str, options: dict) -> dict:
    config = current()
    payload = {
        "model": config.model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        **options,
    }
    if config.is_deepseek:
        payload["max_tokens"] = MAX_OUTPUT_TOKENS
        payload["thinking"] = {"type": "enabled" if config.thinking else "disabled"}
    if not config.thinking:
        payload["temperature"] = 0.1
    try:
        data = await asyncio.wait_for(
            _request(config, "POST", "/chat/completions", payload, timeout=PARSE_TIMEOUT), PARSE_TIMEOUT)
    except asyncio.TimeoutError:
        raise LlmError("模型超过 5 分钟没有完成，请缩短原文或稍后再试") from None
    try:
        choice = data["choices"][0]
        finish, message = choice.get("finish_reason"), choice["message"]
        message["content"]
    except (KeyError, IndexError, TypeError):
        raise LlmError("模型返回的数据格式不正确") from None
    if finish == "length":
        raise LlmError("结果超出单次输出上限，内容不完整，请把公报分段解析")
    if finish == "content_filter":
        raise LlmError("模型的内容审核拦截了这次输出")
    if finish not in ("stop", None):
        raise LlmError("模型没有完成这次输出，请重试")
    return message


async def _request(config: LlmConfig, method: str, path: str, payload: dict | None = None, timeout: int = 60) -> dict:
    global _use_proxy
    response = None
    for via_proxy in (_use_proxy, not _use_proxy):
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(timeout, connect=8), trust_env=via_proxy) as client:
                response = await client.request(method, config.base_url.rstrip("/") + path, json=payload,
                                                headers={"Authorization": f"Bearer {config.api_key}"})
            _use_proxy = via_proxy
            break
        except httpx.ReadTimeout:
            raise LlmError("模型服务长时间没有响应，请重试") from None
        except httpx.HTTPError as exc:
            logger.warning("连接模型服务失败（%s）：%s", "系统代理" if via_proxy else "直连", type(exc).__name__)
    if response is None:
        raise LlmError("连不上 DeepSeek，系统代理和直连都试过了。请检查网络，或在代理软件里换一个节点")
    if response.status_code != 200:
        raise LlmError(STATUS_MESSAGES.get(response.status_code, f"模型服务返回错误（HTTP {response.status_code}）"))
    try:
        data = response.json()
    except ValueError:
        data = None
    if not isinstance(data, dict):
        raise LlmError("模型服务返回的数据无法识别")
    if data.get("error"):  # 联网生成中途失败时仍是 HTTP 200
        raise LlmError("DeepSeek 没有完成这次生成，请重试")
    return data
