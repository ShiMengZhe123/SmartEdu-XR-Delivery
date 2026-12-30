"""Transport checks use synthetic servers or mocked connections only."""

from io import BytesIO
from unittest import TestCase
from unittest.mock import patch

from integrations.ai.adapter import (
    AIMessage, AIProviderError, OpenAICompatibleAdapter, PublicHTTPSConnection,
    allowed_endpoint, installed_qwen,
)


class AdapterTests(TestCase):
    @patch("integrations.ai.adapter.local_json")
    def test_discovery_excludes_cloud_and_unrelated_models(self, query):
        base = {"size": 100, "digest": "test", "details": {"family": "qwen3"}}
        query.return_value = {"models": [
            {**base, "name": "qwen3:4b"}, {**base, "name": "qwen3:cloud"},
            {**base, "name": "qwen3:other", "remote_host": "ollama.com"},
            {**base, "name": "other:4b"},
        ]}
        self.assertEqual(installed_qwen(), {"qwen3:4b": 100})

    @patch("integrations.ai.adapter.socket.getaddrinfo")
    def test_online_transport_rejects_any_private_destination(self, dns):
        dns.return_value = [(2, 1, 6, "", ("127.0.0.1", 443))]
        with self.assertRaises(OSError):
            PublicHTTPSConnection._public_socket(("example.test", 443), 2)

    def test_custom_https_requires_exact_administrator_allowlist(self):
        with self.assertRaises(ValueError):
            allowed_endpoint("custom", "https://example.test/v1")
        self.assertEqual(allowed_endpoint("custom", "https://example.test/v1",
                         ("https://example.test/v1",)), "https://example.test/v1")

    @patch("integrations.ai.adapter.PublicHTTPSConnection")
    def test_official_online_request_uses_only_explicit_mock_credential(self, connection):
        response = BytesIO(b'data: {"choices":[{"delta":{"content":"OK"}}]}\n\ndata: [DONE]\n')
        response.status = 200
        connection.return_value.getresponse.return_value = response
        client = OpenAICompatibleAdapter("openai", "synthetic",
                   endpoint="https://api.openai.com/v1", credential="fake-test-key")
        self.assertEqual(list(client.stream([AIMessage("user", "test")])), ["OK"])
        sent = connection.return_value.request.call_args
        self.assertEqual(sent.args, ("POST", "/v1/chat/completions"))
        self.assertEqual(sent.kwargs["headers"]["Authorization"], "Bearer fake-test-key")

    @patch("integrations.ai.adapter.PublicHTTPSConnection")
    def test_redirect_is_not_followed(self, connection):
        connection.return_value.getresponse.return_value.status = 307
        client = OpenAICompatibleAdapter("openai", "synthetic",
                  endpoint="https://api.openai.com/v1", credential="fake-test-key")
        with self.assertRaises(AIProviderError):
            list(client.stream([AIMessage("user", "test")]))
        connection.return_value.request.assert_called_once()
