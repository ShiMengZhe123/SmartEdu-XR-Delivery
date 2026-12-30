"""Use the installed Windows speech engine without an account or network service."""

import base64
import io
import json
import os
from pathlib import Path
import subprocess
import wave
from functools import lru_cache
from threading import BoundedSemaphore

from .adapter import VoiceProviderError

SCRIPT = Path(__file__).with_suffix(".ps1")
SLOT = BoundedSemaphore(1)


def _local_call(mode, payload="", *, queue_timeout=0):
    if os.name != "nt":
        raise VoiceProviderError("此服务器没有 Windows 本机语音引擎。")
    if not SLOT.acquire(timeout=queue_timeout):
        raise VoiceProviderError("本机语音正在处理，请稍后再试。")
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "RemoteSigned", "-File", str(SCRIPT), mode],
            input=payload.encode("utf-8"), capture_output=True, timeout=35,
            creationflags=subprocess.CREATE_NO_WINDOW, check=True,
        )
        return json.loads(result.stdout.decode("utf-8-sig"))
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        raise VoiceProviderError("Windows 本机语音处理失败。请检查普通话语言包及音色。") from exc
    finally:
        SLOT.release()


@lru_cache(maxsize=1)
def voices():
    return tuple(_local_call("voices")["voices"])


def synthesize(text, voice, *, queue_timeout=0):
    if not text.strip() or len(text) > 1200 or voice not in voices():
        raise VoiceProviderError("请使用已安装音色和不超过 1200 字的讲稿。")
    result = _local_call("synthesize", json.dumps({"voice": voice, "text": text}, ensure_ascii=False),
                         queue_timeout=queue_timeout)
    return base64.b64decode(result["audio"], validate=True)


def recognize(wav, *, transcript=False, queue_timeout=0):
    if not 44 <= len(wav) <= 2 * 1024 * 1024 or wav[:4] != b"RIFF" or wav[8:12] != b"WAVE":
        raise VoiceProviderError("请上传两兆字节以内的 WAV 音频。")
    def recognize_segment(data):
        return _local_call("recognize", base64.b64encode(data).decode("ascii"),
                           queue_timeout=queue_timeout)["text"].strip()

    if not transcript:
        return recognize_segment(wav)
    try:
        with wave.open(io.BytesIO(wav), "rb") as source:
            rate = source.getframerate()
            if not 8000 <= rate <= 48000 or source.getnframes() > rate * 32:
                raise VoiceProviderError("每段研讨录音最多 32 秒，请分段上传。")
            excerpts = []
            while data := source.readframes(rate * 8):
                target = io.BytesIO()
                with wave.open(target, "wb") as excerpt:
                    excerpt.setparams(source.getparams())
                    excerpt.writeframes(data)
                text = recognize_segment(target.getvalue())
                if text:
                    excerpts.append(text)
            return "。\n".join(excerpts)
    except (wave.Error, EOFError) as error:
        raise VoiceProviderError("请选择有效的 PCM WAV 研讨录音。") from error
