"""Provider-neutral TTS and ASR boundary.

The adapters only call endpoints explicitly configured through environment
variables. They never synthesize placeholder audio or transcript text.
"""

from __future__ import annotations

import base64
import json
import os
import secrets
from dataclasses import dataclass, field
from typing import BinaryIO
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class VoiceProviderError(RuntimeError):
    """Raised when a speech provider is unavailable or returns invalid data."""


class VoiceNotConfiguredError(VoiceProviderError):
    """Raised when a speech provider lacks an endpoint or required model."""


@dataclass(frozen=True)
class VoiceProviderProfile:
    key: str
    name: str
    endpoint_env: str
    model_env: str
    api_key_env: str
    voice_env: str
    default_voice: str = ""

    @property
    def endpoint(self) -> str:
        return os.getenv(self.endpoint_env, "").strip()

    @property
    def model(self) -> str:
        return os.getenv(self.model_env, "").strip()

    @property
    def api_key(self) -> str:
        return os.getenv(self.api_key_env, "").strip()

    @property
    def voice(self) -> str:
        return os.getenv(self.voice_env, self.default_voice).strip()

    @property
    def configured(self) -> bool:
        return bool(self.endpoint and self.model)

    def public_status(self, capability: str) -> dict[str, object]:
        return {
            "provider": self.key,
            "name": self.name,
            "capability": capability,
            "configured": self.configured,
            "endpointConfigured": bool(self.endpoint),
            "modelConfigured": bool(self.model),
            "voiceConfigured": bool(self.voice),
            "credentialConfigured": bool(self.api_key),
            "verified": False,
        }


VOICE_PROVIDERS = {
    "doubao": VoiceProviderProfile(
        key="doubao",
        name="豆包语音",
        endpoint_env="SMARTEDU_DOUBAO_VOICE_ENDPOINT",
        model_env="SMARTEDU_DOUBAO_VOICE_MODEL",
        api_key_env="SMARTEDU_DOUBAO_VOICE_API_KEY",
        voice_env="SMARTEDU_DOUBAO_VOICE",
    ),
    "qwen": VoiceProviderProfile(
        key="qwen",
        name="通义千问语音",
        endpoint_env="SMARTEDU_QWEN_VOICE_ENDPOINT",
        model_env="SMARTEDU_QWEN_VOICE_MODEL",
        api_key_env="SMARTEDU_QWEN_VOICE_API_KEY",
        voice_env="SMARTEDU_QWEN_VOICE",
    ),
    "local": VoiceProviderProfile(
        key="local",
        name="本地语音服务",
        endpoint_env="SMARTEDU_LOCAL_VOICE_ENDPOINT",
        model_env="SMARTEDU_LOCAL_VOICE_MODEL",
        api_key_env="SMARTEDU_LOCAL_VOICE_API_KEY",
        voice_env="SMARTEDU_LOCAL_VOICE",
    ),
}


def redact_secrets(value: str) -> str:
    for profile in VOICE_PROVIDERS.values():
        secret = profile.api_key
        if secret:
            value = value.replace(secret, "[REDACTED]")
    return value


def public_voice_status() -> dict[str, list[dict[str, object]]]:
    return {
        "tts": [
            profile.public_status("tts")
            for profile in VOICE_PROVIDERS.values()
        ],
        "asr": [
            profile.public_status("asr")
            for profile in VOICE_PROVIDERS.values()
        ],
    }


@dataclass(frozen=True)
class SpeechSynthesisRequest:
    text: str
    voice: str = ""
    audio_format: str = "mp3"
    language: str = "zh-CN"
    speed: float = 1.0


@dataclass(frozen=True)
class SpeechSynthesisResult:
    provider: str
    model: str
    voice: str
    mime_type: str
    audio_bytes: bytes = field(repr=False)
    request_id: str = ""


@dataclass(frozen=True)
class TranscriptionResult:
    provider: str
    model: str
    text: str
    language: str = ""
    request_id: str = ""


class OpenAICompatibleVoiceAdapter:
    """Adapter for a documented JSON TTS and multipart ASR endpoint.

    A deployment must select a provider-specific gateway or adapter that
    implements this small contract. The repository does not assume that a
    vendor's public API is OpenAI-compatible without an integration test.
    """

    def __init__(self, provider: str, *, timeout_seconds: float = 30):
        if provider not in VOICE_PROVIDERS:
            raise ValueError(f"Unknown voice provider: {provider}")
        self.profile = VOICE_PROVIDERS[provider]
        self.timeout_seconds = timeout_seconds

    def _require_configured(self) -> None:
        if not self.profile.configured:
            raise VoiceNotConfiguredError(
                f"{self.profile.name} 尚未配置语音接口地址或模型名称。"
            )

    def _headers(self, content_type: str) -> dict[str, str]:
        headers = {"Content-Type": content_type}
        if self.profile.api_key:
            headers["Authorization"] = f"Bearer {self.profile.api_key}"
        return headers

    def synthesize(self, request: SpeechSynthesisRequest) -> SpeechSynthesisResult:
        self._require_configured()
        text = request.text.strip()
        if not 1 <= len(text) <= 4000:
            raise ValueError("语音合成文本长度必须在 1 到 4000 字之间。")
        voice = (request.voice or self.profile.voice).strip()
        if not voice:
            raise ValueError("语音合成需要指定音色。")
        if request.audio_format not in {"mp3", "wav", "ogg"}:
            raise ValueError("不支持的音频格式。")
        payload = json.dumps(
            {
                "model": self.profile.model,
                "input": text,
                "voice": voice,
                "format": request.audio_format,
                "language": request.language,
                "speed": request.speed,
            },
            ensure_ascii=False,
        ).encode("utf-8")
        request_id = secrets.token_hex(8)
        try:
            with urlopen(
                Request(
                    self.profile.endpoint,
                    data=payload,
                    headers=self._headers("application/json"),
                    method="POST",
                ),
                timeout=self.timeout_seconds,
            ) as response:
                body = response.read()
        except HTTPError as error:
            raise VoiceProviderError(
                f"{self.profile.name} 返回 HTTP {error.code}。"
            ) from None
        except (URLError, TimeoutError, OSError) as error:
            raise VoiceProviderError(
                redact_secrets(f"{self.profile.name} 暂不可用：{error}")
            ) from None
        try:
            result = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise VoiceProviderError("语音服务返回了无法识别的响应格式。") from None
        raw_audio = result.get("audio_base64", "")
        if not isinstance(raw_audio, str) or not raw_audio.strip():
            raise VoiceProviderError("语音服务未返回有效音频。")
        try:
            audio = base64.b64decode(raw_audio, validate=True)
        except (ValueError, TypeError):
            raise VoiceProviderError("语音服务返回的音频编码无效。") from None
        if not audio or len(audio) > 20 * 1024 * 1024:
            raise VoiceProviderError("语音服务返回的音频大小无效。")
        return SpeechSynthesisResult(
            provider=self.profile.key,
            model=self.profile.model,
            voice=voice,
            mime_type={
                "mp3": "audio/mpeg",
                "wav": "audio/wav",
                "ogg": "audio/ogg",
            }[request.audio_format],
            audio_bytes=audio,
            request_id=str(result.get("request_id", ""))[:100],
        )

    def transcribe(
        self,
        source: bytes | BinaryIO,
        *,
        filename: str = "recording.webm",
        language: str = "zh-CN",
    ) -> TranscriptionResult:
        self._require_configured()
        if isinstance(source, bytes):
            audio = source
        else:
            audio = source.read()
        if not audio or len(audio) > 50 * 1024 * 1024:
            raise ValueError("语音文件大小必须在 1 字节到 50 MB 之间。")
        boundary = f"----SmartEdu{secrets.token_hex(12)}"
        fields = {
            "model": self.profile.model,
            "language": language,
        }
        chunks: list[bytes] = []
        for name, value in fields.items():
            chunks.extend(
                [
                    f"--{boundary}\r\n".encode(),
                    f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode(),
                    str(value).encode("utf-8"),
                    b"\r\n",
                ]
            )
        chunks.extend(
            [
                f"--{boundary}\r\n".encode(),
                (
                    "Content-Disposition: form-data; name=\"file\"; "
                    f'filename="{filename}"\r\n'
                ).encode(),
                b"Content-Type: application/octet-stream\r\n\r\n",
                audio,
                b"\r\n",
                f"--{boundary}--\r\n".encode(),
            ]
        )
        body = b"".join(chunks)
        try:
            with urlopen(
                Request(
                    self.profile.endpoint,
                    data=body,
                    headers=self._headers(
                        f"multipart/form-data; boundary={boundary}"
                    ),
                    method="POST",
                ),
                timeout=self.timeout_seconds,
            ) as response:
                raw = response.read()
        except HTTPError as error:
            raise VoiceProviderError(
                f"{self.profile.name} 返回 HTTP {error.code}。"
            ) from None
        except (URLError, TimeoutError, OSError) as error:
            raise VoiceProviderError(
                redact_secrets(f"{self.profile.name} 暂不可用：{error}")
            ) from None
        try:
            result = json.loads(raw.decode("utf-8"))
            text = result["text"]
        except (UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError):
            raise VoiceProviderError("语音识别服务返回了无法识别的响应格式。") from None
        if not isinstance(text, str) or not text.strip():
            raise VoiceProviderError("语音识别服务未返回有效文本。")
        return TranscriptionResult(
            provider=self.profile.key,
            model=self.profile.model,
            text=text.strip()[:8000],
            language=str(result.get("language", language))[:20],
            request_id=str(result.get("request_id", ""))[:100],
        )
