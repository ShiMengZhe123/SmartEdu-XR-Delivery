import json
from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.xr.models import SceneAsset, SceneProject

from .models import Conversation, GeneratedDraft, SceneKnowledgeNote
from .scene_study import scene_sources


class SceneStudyTests(TestCase):
    def setUp(self):
        users = get_user_model()
        self.teacher = users.objects.create_user(username="study-teacher", role="teacher")
        self.student = users.objects.create_user(username="study-student", role="student")
        model = SceneAsset.objects.create(slug="study-ground", name="展馆", source_scene_id="SE-SCENE-001")
        self.scene = SceneProject.objects.create(
            slug="study-hall", title="展馆", base_asset=model, owner=self.teacher,
            definition={"hotspots": [{"id": "exhibit", "label": "文献", "content": "馆藏文献资料。"}]},
        )
        self.answer = reverse("ai_workspace:scene_answer", args=[self.scene.slug])
        self.knowledge = reverse("ai_workspace:scene_knowledge", args=[self.scene.slug])

    def test_publish_retrieve_and_revoke_note(self):
        self.client.force_login(self.teacher)
        data = {"title": "交通专题", "source": "教师课程手稿", "text": "交通组织和运行规范。"}
        self.assertEqual(self.client.post(self.knowledge, data).status_code, 302)
        note = SceneKnowledgeNote.objects.get()
        self.assertNotIn(data["text"], str(scene_sources(self.scene, "交通", "")))
        self.assertEqual(self.client.post(self.knowledge, {**data, "note": note.pk, "published": "on"}).status_code, 302)
        self.assertIn(data["text"], str(scene_sources(self.scene, "交通", "")))
        self.assertEqual(self.client.post(self.knowledge, {**data, "note": note.pk}).status_code, 302)
        self.assertNotIn(data["text"], str(scene_sources(self.scene, "交通", "")))

    def test_unauthorized_user_cannot_reach_scene_answers_or_knowledge(self):
        self.client.force_login(self.student)
        self.assertEqual(self.client.post(self.answer, {"message": "问题"}).status_code, 404)
        self.assertEqual(self.client.get(self.knowledge).status_code, 404)

    @patch("apps.ai_workspace.views.adapter_for")
    def test_stream_uses_server_verified_hotspot_and_archives_reply(self, adapter_for):
        self.client.force_login(self.teacher)
        adapter = Mock(model="isolated-test-double")
        adapter.stream.side_effect = lambda prompt: (chunk for chunk in ["展馆回答"])
        adapter_for.return_value = adapter
        self.assertEqual(self.client.post(self.answer, {"message": "文献", "hotspot": "missing"}).status_code, 404)
        reply = self.client.post(self.answer, {"message": "文献", "hotspot": "exhibit"})
        self.assertEqual(reply.status_code, 200)
        frames = [json.loads(chunk) for chunk in reply.streaming_content]
        self.assertEqual(frames[0]["sources"], ["展馆", "文献"])
        self.assertTrue(frames[-1]["done"])
        self.assertEqual(GeneratedDraft.objects.get().content, "展馆回答")
        conversation = Conversation.objects.get()
        self.assertEqual(conversation.provider, "local")
        self.assertIn("馆藏文献资料", adapter.stream.call_args.args[0][0].content)
