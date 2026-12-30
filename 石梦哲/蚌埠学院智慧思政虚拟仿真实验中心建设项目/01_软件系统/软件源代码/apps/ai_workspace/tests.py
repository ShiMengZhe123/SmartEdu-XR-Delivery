from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from cryptography.fernet import Fernet

from django.contrib.auth import get_user_model
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase, override_settings
from django.urls import reverse

from apps.courses.models import Course

from .models import Agent, AgentAuditLog, Conversation, GeneratedDraft, Invocation, Message, ModelConnection


class WorkspaceTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(
            username="ai-test",
            password="TestPass123!",
            role="teacher",
            display_name="AI 测试教师",
        )
        self.other = user_model.objects.create_user(
            username="ai-other",
            password="TestPass123!",
            role="student",
        )
        self.admin = user_model.objects.create_user(
            username="ai-admin",
            password="TestPass123!",
            role="admin",
        )
        self.client.force_login(self.user)
        self.conv = Conversation.objects.create(
            owner=self.user,
            title="测试",
            agent_name="测试",
            instructions="测试",
            provider="local",
        )

    def test_catalog(self):
        self.assertEqual(self.client.get(reverse("ai_workspace:home")).status_code, 200)

    def test_digital_human_preview_and_runtime_are_protected(self):
        preview = self.client.get(reverse("ai_workspace:digital_human"))
        self.assertEqual(preview.status_code, 200)
        self.assertContains(preview, "动画控制")
        runtime = self.client.get(reverse("ai_workspace:digital_human_runtime"))
        self.assertEqual(runtime.status_code, 200)
        self.assertEqual(runtime["Content-Type"], "model/gltf-binary")
        body = b"".join(runtime.streaming_content)
        self.assertTrue(body.startswith(b"glTF"))
        self.client.logout()
        self.assertEqual(
            self.client.get(reverse("ai_workspace:digital_human_runtime")).status_code,
            302,
        )

    def test_course_association_and_provider_switch_respect_ownership(self):
        course = Course.objects.create(
            title="AI课程上下文",
            slug="ai-course-context",
            description="仅教师可见的课程上下文",
            teacher=self.user,
            status=Course.Status.PUBLISHED,
        )
        response = self.client.post(
            reverse("ai_workspace:create_conversation"),
            {"agent": "ideological_tutor", "provider": "local", "course": course.pk},
        )
        self.assertEqual(response.status_code, 302)
        conversation = Conversation.objects.filter(course=course).get()
        with patch("apps.ai_workspace.services.installed_qwen", return_value={"qwen3:4b": 100}):
            changed = self.client.post(
                reverse("ai_workspace:change_provider", args=[conversation.pk]),
                {"provider": "local:qwen3:4b"},
            )
        self.assertEqual(changed.status_code, 302)
        conversation.refresh_from_db()
        self.assertEqual(conversation.local_model, "qwen3:4b")
        self.client.force_login(self.other)
        denied = self.client.post(
            reverse("ai_workspace:create_conversation"),
            {"agent": "ideological_tutor", "provider": "local", "course": course.pk},
        )
        self.assertEqual(denied.status_code, 302)
        self.assertEqual(Conversation.objects.filter(course=course).count(), 1)

    @override_settings(SMARTEDU_AI_INFERENCE_ENABLED=False)
    @patch("apps.ai_workspace.services.installed_qwen")
    def test_disabled_no_network(self, adapter):
        response = self.client.post(reverse("ai_workspace:send", args=[self.conv.pk]), {"message": "测试"})
        self.assertEqual(response.status_code, 503)
        adapter.assert_not_called()
        self.assertFalse(Message.objects.exists())

    def test_owner_only(self):
        self.client.force_login(self.other)
        response = self.client.post(
            reverse("ai_workspace:send", args=[self.conv.pk]),
            {"message": "测试"},
        )
        self.assertEqual(response.status_code, 404)

    @patch("apps.ai_workspace.views.adapter_for")
    def test_adapter_result_persisted_as_review_draft(self, adapter):
        adapter.return_value.model = "synthetic-model"
        adapter.return_value.stream.return_value = (piece for piece in ["测试", "返回"])
        response = self.client.post(
            reverse("ai_workspace:send", args=[self.conv.pk]), {"message": "测试"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'"done": true', b"".join(response.streaming_content))
        self.assertEqual(list(self.conv.messages.values_list("role", flat=True)), ["user", "assistant"])
        self.assertEqual(GeneratedDraft.objects.get(owner=self.user).content, "测试返回")

    @patch("apps.ai_workspace.views.adapter_for")
    def test_stop_does_not_save_an_incomplete_draft(self, adapter):
        adapter.return_value.model = "synthetic-model"
        adapter.return_value.stream.return_value = (piece for piece in ["未完成"])
        response = self.client.post(reverse("ai_workspace:send", args=[self.conv.pk]), {"message": "测试"})
        stream = iter(response.streaming_content)
        next(stream)
        invocation = Invocation.objects.get()
        self.client.post(reverse("ai_workspace:stop", args=[invocation.pk]))
        list(stream)
        self.assertFalse(Message.objects.exists())
        invocation.refresh_from_db()
        self.assertEqual(invocation.status, "cancelled")

    def test_personal_secret_is_encrypted_and_another_user_cannot_access_it(self):
        with TemporaryDirectory() as folder:
            key = Path(folder) / "vault.key"
            key.write_bytes(Fernet.generate_key())
            with override_settings(SMARTEDU_AI_VAULT_FILE=str(key), SMARTEDU_AI_INFERENCE_ENABLED=False):
                values = {"provider": "openai", "name": "教师自己的模拟配置", "model_id": "synthetic",
                    "secret": "fake-secret-only-for-test", "active": "on", "is_default": "on",
                    "max_output": 128, "timeout_seconds": 30, "temperature": 0.2}
                response = self.client.post(reverse("ai_workspace:save_connection"), values, follow=True)
                self.assertNotContains(response, values["secret"])
                saved = ModelConnection.objects.get()
                self.assertEqual(Fernet(key.read_bytes()).decrypt(bytes(saved.secret_ciphertext)).decode(),
                                 values["secret"])
                self.client.force_login(self.other)
                self.assertEqual(self.client.post(reverse("ai_workspace:edit_connection", args=[saved.pk]), values).status_code, 404)
                self.client.force_login(self.admin)
                self.assertEqual(self.client.get("/ai/?edit_model="+str(saved.pk)).status_code, 404)

    @patch("apps.ai_workspace.views.adapter_for")
    def test_online_send_requires_confirmation(self, adapter):
        self.conv.provider = "qwen"
        self.conv.save()
        response = self.client.post(reverse("ai_workspace:send", args=[self.conv.pk]), {"message":"测试"})
        self.assertEqual(response.status_code, 400)
        adapter.assert_not_called()

    def test_custom_agent_creation_and_student_denial(self):
        response = self.client.post(
            reverse("ai_workspace:create_agent"),
            {"name": "校本资料助手", "instructions": "只使用已审核资料。"},
        )
        self.assertEqual(response.status_code, 302)
        agent = Agent.objects.get(owner=self.user)
        self.assertEqual(agent.name, "校本资料助手")
        self.assertTrue(
            AgentAuditLog.objects.filter(
                actor=self.user,
                agent=agent,
                action=AgentAuditLog.Action.CREATED,
            ).exists()
        )
        self.client.force_login(self.other)
        self.assertEqual(
            self.client.post(
                reverse("ai_workspace:create_agent"),
                {"name": "学生智能体", "instructions": "测试"},
            ).status_code,
            403,
        )

    def test_generated_draft_submission_and_admin_review(self):
        draft = GeneratedDraft.objects.create(
            owner=self.user,
            conversation=self.conv,
            title="生成的教学设计",
            content="需要人工审核的内容",
        )
        response = self.client.post(
            reverse("ai_workspace:submit_draft", args=[draft.pk])
        )
        self.assertEqual(response.status_code, 302)
        draft.refresh_from_db()
        self.assertEqual(draft.status, GeneratedDraft.Status.PENDING)

        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("ai_workspace:review_draft", args=[draft.pk]),
            {"decision": "approve", "review_note": "内容与课程目标一致。"},
        )
        self.assertEqual(response.status_code, 302)
        draft.refresh_from_db()
        self.assertEqual(draft.status, GeneratedDraft.Status.APPROVED)
        self.assertEqual(draft.reviewed_by, self.admin)
        self.assertEqual(draft.review_note, "内容与课程目标一致。")

    def test_non_admin_cannot_review_generated_content(self):
        draft = GeneratedDraft.objects.create(
            owner=self.user,
            conversation=self.conv,
            title="生成内容",
            content="待审核",
            status=GeneratedDraft.Status.PENDING,
        )
        response = self.client.post(
            reverse("ai_workspace:review_draft", args=[draft.pk]),
            {"decision": "approve"},
        )
        self.assertEqual(response.status_code, 403)

class LegacyConversationMigrationTests(TransactionTestCase):
    def test_migration_uses_local_qwen_and_preserves_history_and_personal_models(self):
        previous = ("ai_workspace", "0003_conversation_hotspot_id_conversation_local_model_and_more")
        current = ("ai_workspace", "0004_legacy_conversations_use_local")
        executor = MigrationExecutor(connection)
        self.addCleanup(lambda: MigrationExecutor(connection).migrate([current]))
        executor.migrate([previous])
        old_apps = executor.loader.project_state([previous]).apps
        OldUser = old_apps.get_model("accounts", "User")
        OldConversation = old_apps.get_model("ai_workspace", "Conversation")
        OldMessage = old_apps.get_model("ai_workspace", "Message")
        OldConnection = old_apps.get_model("ai_workspace", "ModelConnection")
        teacher = OldUser.objects.create(username="legacy-teacher", role="teacher")
        student = OldUser.objects.create(username="legacy-student", role="student")
        personal = OldConnection.objects.create(
            owner=teacher, provider="doubao", name="个人模型", endpoint="https://example.test",
            model_id="test-model", secret_ciphertext=b"synthetic-test-data",
        )
        teacher_chat = OldConversation.objects.create(
            owner=teacher, title="旧教学会话", provider="doubao", starred=True,
        )
        student_chat = OldConversation.objects.create(owner=student, provider="wenxin")
        qwen_chat = OldConversation.objects.create(owner=student, provider="qwen")
        personal_chat = OldConversation.objects.create(owner=teacher, provider="doubao", connection=personal)
        local_chat = OldConversation.objects.create(owner=student, provider="local", local_model="qwen2.5:1.5b")
        message = OldMessage.objects.create(conversation=teacher_chat, role="assistant", text="原有回复")

        MigrationExecutor(connection).migrate([current])
        migrated_ids = (teacher_chat.pk, student_chat.pk, qwen_chat.pk)
        self.assertEqual(Conversation.objects.filter(pk__in=migrated_ids, provider="local", local_model="").count(), 3)
        migrated = Conversation.objects.get(pk=teacher_chat.pk)
        self.assertEqual((migrated.owner_id, migrated.title, migrated.starred), (teacher.pk, "旧教学会话", True))
        self.assertEqual(migrated.messages.get(pk=message.pk).text, "原有回复")
        connected = Conversation.objects.get(pk=personal_chat.pk)
        self.assertEqual((connected.provider, connected.connection_id), ("doubao", personal.pk))
        self.assertEqual(Conversation.objects.get(pk=local_chat.pk).local_model, "qwen2.5:1.5b")
