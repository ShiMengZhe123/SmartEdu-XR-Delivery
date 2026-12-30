import base64
import json
import os
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from integrations.voice.adapter import (
    OpenAICompatibleVoiceAdapter,
    SpeechSynthesisRequest,
    VoiceNotConfiguredError,
    public_voice_status,
)
from integrations.voice.digital_human import (
    DigitalHumanManifestError,
    load_digital_human_manifest,
)


class VoiceHandler(BaseHTTPRequestHandler):
    requests = []

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)
        self.__class__.requests.append((self.path, body, dict(self.headers)))
        if body.startswith(b"{") and b'"input"' in body:
            payload = {
                "audio_base64": base64.b64encode(b"ID3-real-audio-test").decode(),
                "request_id": "tts-local-1",
            }
            raw = json.dumps(payload).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            return
        payload = {"text": "真实的本地协议转录", "language": "zh-CN"}
        raw = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *_args):
        return


class VoiceAdapterTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), VoiceHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def setUp(self):
        VoiceHandler.requests.clear()
        self.env = patch.dict(
            os.environ,
            {
                "SMARTEDU_LOCAL_VOICE_ENDPOINT": self.base_url + "/voice",
                "SMARTEDU_LOCAL_VOICE_MODEL": "local-speech-v1",
                "SMARTEDU_LOCAL_VOICE_API_KEY": "test-secret-never-log",
                "SMARTEDU_LOCAL_VOICE": "teacher-01",
            },
            clear=False,
        )
        self.env.start()

    def tearDown(self):
        self.env.stop()

    def test_tts_protocol_returns_real_bytes_and_status_redacts_key(self):
        result = OpenAICompatibleVoiceAdapter("local").synthesize(
            SpeechSynthesisRequest(text="请开始课程讲解。")
        )
        self.assertEqual(result.audio_bytes, b"ID3-real-audio-test")
        self.assertEqual(result.voice, "teacher-01")
        self.assertEqual(result.mime_type, "audio/mpeg")
        self.assertTrue(VoiceHandler.requests)
        status = public_voice_status()
        serialized = json.dumps(status, ensure_ascii=False)
        self.assertNotIn("test-secret-never-log", serialized)
        self.assertTrue(
            next(
                item for item in status["tts"]
                if item["provider"] == "local"
            )["configured"]
        )

    def test_asr_protocol_returns_text_without_fabrication(self):
        result = OpenAICompatibleVoiceAdapter("local").transcribe(
            b"RIFF-test-audio",
            filename="student.webm",
        )
        self.assertEqual(result.text, "真实的本地协议转录")
        path, body, headers = VoiceHandler.requests[-1]
        self.assertEqual(path, "/voice")
        self.assertIn("multipart/form-data", headers["Content-Type"])
        self.assertIn(b'name="file"', body)

    def test_unconfigured_provider_does_not_send_request(self):
        with patch.dict(
            os.environ,
            {
                "SMARTEDU_LOCAL_VOICE_ENDPOINT": "",
                "SMARTEDU_LOCAL_VOICE_MODEL": "",
            },
        ):
            with self.assertRaises(VoiceNotConfiguredError):
                OpenAICompatibleVoiceAdapter("local").synthesize(
                    SpeechSynthesisRequest(text="不要发送。")
                )
        self.assertEqual(VoiceHandler.requests, [])


class DigitalHumanManifestTests(TestCase):
    def test_default_manifest_is_honestly_not_playable(self):
        profile = load_digital_human_manifest(
            Path(__file__).resolve().parents[1]
            / "integrations"
            / "voice"
            / "digital-human-manifest.json"
        )
        self.assertFalse(profile.is_playable)
        self.assertEqual(profile.consent_status, "pending")
        self.assertEqual(profile.axes["up"], "Y")

    def test_invalid_axis_contract_is_rejected(self):
        source = (
            Path(__file__).resolve().parents[1]
            / "integrations"
            / "voice"
            / "digital-human-manifest.json"
        )
        payload = json.loads(source.read_text(encoding="utf-8"))
        payload["axes"] = {"up": "Z", "forward": "-Z", "units": "meters"}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "manifest.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaises(DigitalHumanManifestError):
                load_digital_human_manifest(path)
