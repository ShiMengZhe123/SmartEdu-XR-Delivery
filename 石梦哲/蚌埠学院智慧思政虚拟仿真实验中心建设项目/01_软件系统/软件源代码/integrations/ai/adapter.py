"""Bounded chat transport. Credentials are supplied only by the calling workspace."""

from dataclasses import dataclass
from http.client import HTTPConnection, HTTPSConnection, HTTPException
from ipaddress import ip_address
from pathlib import PurePosixPath, PureWindowsPath
import json
import re
import socket
import time
from threading import BoundedSemaphore
from urllib.parse import urlsplit


class AIProviderError(RuntimeError):
    pass


class AINotConfiguredError(AIProviderError):
    pass


@dataclass(frozen=True)
class AIMessage:
    role: str
    content: str


# API bases deliberately exclude arbitrary proxy URLs.
PROVIDERS = {
    "openai": ("OpenAI / ChatGPT", "https://api.openai.com/v1"),
    "claude": ("Claude", "https://api.anthropic.com/v1"),
    "deepseek": ("DeepSeek", "https://api.deepseek.com/v1"),
    "qwen": ("通义千问", "https://dashscope.aliyuncs.com/compatible-mode/v1"),
    "kimi": ("Kimi", "https://api.moonshot.cn/v1"),
    "doubao": ("豆包", "https://ark.cn-beijing.volces.com/api/v3"),
    "gemini": ("Gemini", "https://generativelanguage.googleapis.com/v1beta/openai"),
    "glm": ("智谱 GLM", "https://open.bigmodel.cn/api/paas/v4"),
    "custom": ("自定义兼容服务", ""),
}
LOCAL_SLOT = BoundedSemaphore(1)
QWEN_TAG = re.compile(r"(?:qwen2(?:\.5)?|qwen3(?:\.5|\.6)?)(?:-vl|-coder)?(?::[a-z0-9_.-]+)?", re.I)


def allowed_endpoint(provider, endpoint, custom_bases=()):
    base = endpoint.rstrip("/")
    permitted = custom_bases if provider == "custom" else (PROVIDERS.get(provider, ("", ""))[1],)
    url = urlsplit(base)
    if not base or base not in permitted or (
        url.scheme != "https" or not url.hostname or url.username is not None
        or url.password is not None or url.query or url.fragment or url.port not in (443, None)
        or not re.fullmatch(r"(?:/[A-Za-z0-9_.-]+)*", url.path)
        or any(part in (".", "..") for part in url.path.split("/"))
    ):
        raise ValueError("请选择管理员允许的 HTTPS 模型服务地址。")
    return base


class PublicHTTPSConnection(HTTPSConnection):
    @staticmethod
    def _public_socket(address, timeout, source_address=None):
        host, port = address
        records = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        if not records or any(
            not ip_address(row[4][0]).is_global or ip_address(row[4][0]).is_multicast
            for row in records
        ):
            raise OSError("Non-public destination")
        error = None
        for family, kind, protocol, _, peer in records:
            sock = socket.socket(family, kind, protocol)
            try:
                sock.settimeout(timeout)
                sock.connect(peer)
                return sock
            except OSError as exc:
                sock.close()
                error = exc
        raise error or OSError("No usable address")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._create_connection = self._public_socket


def local_json(route, *, model=None):
    if route not in {"/api/tags", "/api/ps", "/api/show"}:
        raise ValueError("Invalid local discovery route")
    connection = HTTPConnection("127.0.0.1", 11434, timeout=2)
    try:
        if route == "/api/show":
            connection.request("POST", route, body=json.dumps({"model": model}).encode(),
                               headers={"Content-Type": "application/json"})
        else:
            connection.request("GET", route)
        response = connection.getresponse()
        if response.status != 200:
            raise AIProviderError("Ollama 状态查询失败。")
        body = json.loads(response.read(512_000))
        if not isinstance(body, dict):
            raise AIProviderError("Ollama 返回了无效状态。")
        return body
    except (OSError, HTTPException, ValueError):
        raise AIProviderError("本地 Ollama 未响应。请在服务端电脑启动 Ollama。") from None
    finally:
        connection.close()


def installed_qwen():
    result = {}
    for item in local_json("/api/tags").get("models", []):
        if not isinstance(item, dict):
            continue
        name = item.get("name", "")
        if (isinstance(name, str) and QWEN_TAG.fullmatch(name)
                and "cloud" not in name.casefold()
                and not item.get("remote_host") and not item.get("remote_model")
                and item.get("size", 0) > 0 and item.get("digest")
                and item.get("details", {}).get("family", "").startswith("qwen")):
            result[name] = item["size"]
    return result


def verify_local_model(model):
    details = local_json("/api/show", model=model)
    source = next((line[5:].strip() for line in details.get("modelfile", "").splitlines()
                   if line.startswith("FROM ")), "")
    path = PureWindowsPath(source) if PureWindowsPath(source).is_absolute() else PurePosixPath(source)
    if (not path.is_absolute() or source.startswith(("//", "\\"))
            or not re.fullmatch(r"sha256-[0-9a-f]{64}", path.name)
            or "cloud" in details.get("capabilities", [])
            or details.get("remote_host") or details.get("remote_model")):
        raise AINotConfiguredError("无法确认所选模型来自本地文件，已停止请求。")


def default_qwen(models):
    return next((model for model in ("qwen3:4b", "qwen2.5:1.5b") if model in models),
                min(models, key=models.get) if models else "")


class OpenAICompatibleAdapter:
    def __init__(self, provider, model, *, endpoint="", credential="", timeout_seconds=60,
                 max_output=768, temperature=.2, context_length=4096, custom_bases=(), local_format=None):
        self.provider = provider
        self.model = model
        self.timeout = timeout_seconds
        self.context_length = context_length
        self.max_output = max_output
        self.local_format = local_format
        self.temperature = temperature
        self.credential = credential
        self.endpoint = "" if provider == "local" else allowed_endpoint(provider, endpoint, custom_bases)
        self.connection = None

    def close(self):
        if self.connection is not None:
            self.connection.close()

    def stream(self, messages):
        if self.provider != "local":
            yield from self._stream(messages)
            return
        if not LOCAL_SLOT.acquire(blocking=False):
            raise AIProviderError("本地模型正在处理请求，请稍后再试。")
        try:
            yield from self._stream(messages)
        finally:
            LOCAL_SLOT.release()

    def _stream(self, messages):
        local = self.provider == "local"
        claude = self.provider == "claude"
        if local:
            if self.model not in installed_qwen():
                raise AINotConfiguredError("所选 Qwen 未安装在本地 Ollama。请重新检测模型。")
            verify_local_model(self.model)
            self.connection = HTTPConnection("127.0.0.1", 11434, timeout=self.timeout)
            path = "/api/chat"
        else:
            if not self.credential:
                raise AINotConfiguredError("请先填写该服务的个人 API 密钥。")
            url = urlsplit(self.endpoint)
            self.connection = PublicHTTPSConnection(url.hostname, timeout=self.timeout)
            path = url.path + ("/messages" if claude else "/chat/completions")
        payload = {"model": self.model, "messages": [vars(item) for item in messages], "stream": True}
        if local:
            payload.update(keep_alive="2m", options={"num_ctx": self.context_length,
                           "num_predict": self.max_output, "temperature": self.temperature})
            if self.local_format is not None:
                payload["format"] = self.local_format
            if self.model.lower().startswith("qwen3"):
                payload["think"] = False
        else:
            payload["max_completion_tokens" if self.provider == "openai" else "max_tokens"] = self.max_output
            if self.provider != "openai":
                payload["temperature"] = self.temperature
        headers = {"Content-Type": "application/json"}
        if claude:
            headers.update({"x-api-key": self.credential, "anthropic-version": "2023-06-01"})
            payload["system"] = "\n".join(item["content"] for item in payload["messages"] if item["role"] == "system")
            payload["messages"] = [item for item in payload["messages"] if item["role"] != "system"]
        elif not local:
            headers["Authorization"] = f"Bearer {self.credential}"
        deadline = time.monotonic() + self.timeout
        try:
            self.connection.request("POST", path, body=json.dumps(payload).encode(), headers=headers)
            response = self.connection.getresponse()
            if response.status != 200:
                detail = {401: "密钥无效或授权已失效", 403: "权限不足",
                          404: "模型或接口不存在", 429: "请求受限或额度不足"}
                raise AIProviderError(detail.get(response.status, f"模型服务返回 HTTP {response.status}") + "。")
            while line := response.readline(256_000):
                if time.monotonic() > deadline:
                    raise TimeoutError
                if not local:
                    if not line.startswith(b"data:"):
                        continue
                    line = line[5:].strip()
                    if line == b"[DONE]":
                        return
                body = json.loads(line)
                if body.get("error") or body.get("type") == "error":
                    raise AIProviderError("模型服务报告推理失败。")
                if local:
                    chunk = body.get("message", {}).get("content")
                elif claude:
                    if body.get("type") == "message_stop":
                        return
                    chunk = body.get("delta", {}).get("text") if body.get("type") == "content_block_delta" else ""
                else:
                    choices = body.get("choices") or []
                    chunk = choices[0].get("delta", {}).get("content") if choices else ""
                if isinstance(chunk, str) and chunk:
                    yield chunk
                if local and body.get("done"):
                    return
            raise AIProviderError("模型连接提前结束。")
        except TimeoutError:
            raise AIProviderError("模型响应超时。请稍后重试或使用较小的本地模型。") from None
        except (OSError, HTTPException, ValueError, TypeError, AttributeError, KeyError):
            raise AIProviderError("模型服务连接失败或响应格式无效。") from None
        finally:
            self.close()
