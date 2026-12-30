import json
import tempfile
from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import OperationalError
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.courses.models import ClassMembership, TeachingClass, TeachingOrganization

from .forms import SceneProjectForm
from .models import SceneAsset, ScenePracticeAttempt, SceneProject, SceneRevision, SceneRoom, SceneRoomMessage, SceneVisit
from .practice_offline import package_practices
from .services import (
    SceneRevisionConflict,
    create_scene_room,
    create_scene_project,
    join_scene_room,
    post_room_message,
    publish_scene,
    record_visit_heartbeat,
    room_members,
    save_scene_definition,
    update_room_presence,
    update_room_animation,
)
from .views import _run_with_sqlite_retry


def make_asset(owner, *, slug="scene-demo", name="党史教育展馆（候选样板）"):
    return SceneAsset.objects.create(
        name=name,
        slug=slug,
        category=SceneAsset.Category.ARCHITECTURE,
        description="用于自动化测试的三维资产。",
        source_fbx=SimpleUploadedFile(
            "scene.fbx",
            b"Kaydara FBX Binary  \x00\x1a\x00",
            content_type="application/octet-stream",
        ),
        runtime_glb=SimpleUploadedFile(
            "scene.glb",
            b"glTF\x02\x00\x00\x00\x0c\x00\x00\x00",
            content_type="model/gltf-binary",
        ),
        preview_image=SimpleUploadedFile(
            "preview.png",
            b"\x89PNG\r\n\x1a\n",
            content_type="image/png",
        ),
        version=1,
        license="原创测试资产，仅用于自动化测试",
        source_scene_id="SE-SCENE-TEST-001",
        created_by=owner,
    )


class XRSceneTestBase(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.media_dir = tempfile.TemporaryDirectory()
        cls.override = override_settings(MEDIA_ROOT=cls.media_dir.name)
        cls.override.enable()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls.override.disable()
        cls.media_dir.cleanup()

    def setUp(self):
        self.admin = User.objects.create_user(
            username="xr-admin",
            password="StrongPass123!",
            role=User.Role.ADMIN,
            display_name="业务管理员",
        )
        self.teacher = User.objects.create_user(
            username="xr-teacher",
            password="StrongPass123!",
            role=User.Role.TEACHER,
            display_name="测试教师",
        )
        self.other_teacher = User.objects.create_user(
            username="xr-other-teacher",
            password="StrongPass123!",
            role=User.Role.TEACHER,
            display_name="其他教师",
        )
        self.editor = User.objects.create_user(
            username="xr-editor",
            password="StrongPass123!",
            role=User.Role.EDITOR,
            display_name="内容编辑",
        )
        self.student = User.objects.create_user(
            username="xr-student",
            password="StrongPass123!",
            role=User.Role.STUDENT,
            display_name="测试学生",
        )
        organization = TeachingOrganization.objects.create(
            name="马克思主义学院",
            code="MARX",
        )
        self.teaching_class = TeachingClass.objects.create(
            name="思政教学班",
            code="XR-CLASS-01",
            organization=organization,
            teacher=self.teacher,
        )
        ClassMembership.objects.create(
            teaching_class=self.teaching_class,
            student=self.student,
            added_by=self.teacher,
        )
        self.asset = make_asset(self.admin)

        form = SceneProjectForm(
            {
                "title": "党史教育虚拟展厅",
                "slug": "party-history-hall",
                "description": "真实数据库驱动的三维场景测试。",
                "base_asset": self.asset.pk,
                "classes": [self.teaching_class.pk],
            },
            user=self.teacher,
        )
        self.assertTrue(form.is_valid(), form.errors)
        self.scene = create_scene_project(form, actor=self.teacher)


class OfflinePracticeTests(XRSceneTestBase):
    def setUp(self):
        super().setUp()
        self.asset.animation_clips = [{"id": "history_screen"}]
        self.asset.save(update_fields=["animation_clips"])
        self.scene.slug = "demo-party-history-hall"
        self.scene.status = SceneProject.Status.PUBLISHED
        self.scene.save(update_fields=["slug", "status"])
        self.scene.refresh_from_db()
        self.client.force_login(self.student)
        self.grant = package_practices(self.scene, self.student)
        self.url = reverse("xr:practice_sync")

    def test_offline_redeem_uses_server_answer_and_is_idempotent(self):
        task = "001-history-screen"
        self.assertNotIn("correct", next(item for item in self.grant["items"] if item["id"] == task))
        frame = {"object": "base-scene", "clip": "history_screen", "seconds": "5", "duration": "5",
                 "speed": "1", "status": "paused", "finished": "1"}
        payload = {"id": str(uuid4()), "grant": self.grant["grant"], "task": task,
                   "operations": {"observe": frame, "answer": "0",
                                  "restore": frame | {"seconds": "0", "status": "stopped", "restored": "1"}}}
        result = self.client.post(self.url, {"record": json.dumps(payload)})
        self.assertContains(result, "已通过。")
        self.assertContains(self.client.post(self.url, {"record": json.dumps(payload)}), "这是已提交的记录")
        payload["operations"]["answer"] = "1"
        self.assertContains(self.client.post(self.url, {"record": json.dumps(payload)}), "同一记录签名")
        attempt = ScenePracticeAttempt.objects.get(student=self.student, activity_id=task)
        self.assertEqual(attempt.attempts, 1)
        self.assertIsNotNone(attempt.passed_at)

    def test_offline_redeem_refuses_revoked_class_access(self):
        self.scene.classes.clear()
        payload = {"id": str(uuid4()), "grant": self.grant["grant"], "task": "001-history-screen", "operations": {}}
        result = self.client.post(self.url, {"record": json.dumps(payload)})
        self.assertContains(result, "当前班级或场馆授权无效")
        self.assertFalse(ScenePracticeAttempt.objects.filter(student=self.student).exists())


class XRSceneLifecycleTests(XRSceneTestBase):
    def test_create_scene_initializes_real_base_object_and_revision(self):
        self.assertEqual(self.scene.owner, self.teacher)
        self.assertEqual(self.scene.revision, 1)
        self.assertEqual(self.scene.definition["objects"][0]["id"], "base-scene")
        self.assertEqual(
            self.scene.definition["objects"][0]["asset_id"],
            self.asset.pk,
        )
        self.assertTrue(
            SceneRevision.objects.filter(
                scene=self.scene,
                revision=1,
                created_by=self.teacher,
            ).exists()
        )

    def test_teacher_can_save_real_scene_definition(self):
        definition = {
            "schema": 1,
            "objects": [
                {
                    "id": "base-scene",
                    "name": "展厅",
                    "asset_id": self.asset.pk,
                    "transform": {
                        "position": [0, 0, 0],
                        "rotation": [0, 0, 0],
                        "scale": [1, 1, 1],
                    },
                    "material_color": "#ffffff",
                    "visible": True,
                }
            ],
            "hotspots": [
                {
                    "id": "hotspot-001",
                    "label": "序厅",
                    "position": [1, 1.6, 2],
                    "content": "党史教育序厅",
                    "target_url": "",
                }
            ],
            "environment": {"camera": {"position": [8, 6, 10]}},
        }
        saved = save_scene_definition(
            scene=self.scene,
            actor=self.teacher,
            definition=definition,
        )
        self.assertEqual(saved.revision, 2)
        self.assertEqual(saved.definition["hotspots"][0]["label"], "序厅")
        self.assertEqual(
            SceneRevision.objects.filter(scene=self.scene).count(),
            2,
        )

    def test_save_preserves_collision_proxy_metadata(self):
        definition = self.scene.definition
        definition["environment"] = {
            "collision_proxies": [
                {
                    "name": "COL_TestWall",
                    "size": [4, 5.4, 0.25],
                    "position": [0, 2.7, 3],
                }
            ]
        }
        saved = save_scene_definition(
            scene=self.scene,
            actor=self.teacher,
            definition=definition,
        )
        self.assertEqual(
            saved.definition["environment"]["collision_proxies"][0]["name"],
            "COL_TestWall",
        )

    def test_stale_revision_is_rejected(self):
        with self.assertRaises(SceneRevisionConflict):
            save_scene_definition(
                scene=self.scene,
                actor=self.teacher,
                definition=self.scene.definition,
                expected_revision=self.scene.revision + 1,
            )

    def test_full_scene_cannot_be_combined_with_same_source_components(self):
        self.asset.composition_mode = SceneAsset.CompositionMode.FULL
        self.asset.source_scene_id = "SE-SCENE-COMBINATION-TEST"
        self.asset.save(update_fields=["composition_mode", "source_scene_id"])
        component = make_asset(
            self.admin,
            slug="scene-component",
            name="拆分组件",
        )
        component.source_scene_id = self.asset.source_scene_id
        component.save(update_fields=["source_scene_id"])
        definition = {
            "objects": [
                {
                    "id": "full-scene",
                    "name": "完整场景",
                    "asset_id": self.asset.pk,
                    "transform": {
                        "position": [0, 0, 0],
                        "rotation": [0, 0, 0],
                        "scale": [1, 1, 1],
                    },
                    "material_color": "#ffffff",
                    "visible": True,
                },
                {
                    "id": "component-scene",
                    "name": "拆分组件",
                    "asset_id": component.pk,
                    "transform": {
                        "position": [2, 0, 2],
                        "rotation": [0, 0, 0],
                        "scale": [1, 1, 1],
                    },
                    "material_color": "#ffffff",
                    "visible": True,
                },
            ],
            "hotspots": [],
        }
        with self.assertRaises(ValidationError):
            save_scene_definition(
                scene=self.scene,
                actor=self.teacher,
                definition=definition,
            )

    def test_conflicting_component_slugs_are_rejected(self):
        component = make_asset(
            self.admin,
            slug="foyer-feature-test",
            name="组合书页",
        )
        component.conflict_slugs = [self.asset.slug]
        component.source_scene_id = self.asset.source_scene_id
        component.save(update_fields=["conflict_slugs", "source_scene_id"])
        definition = {
            "objects": [
                {
                    "id": "base-scene",
                    "name": "基础",
                    "asset_id": self.asset.pk,
                    "transform": {
                        "position": [0, 0, 0],
                        "rotation": [0, 0, 0],
                        "scale": [1, 1, 1],
                    },
                    "material_color": "#ffffff",
                    "visible": True,
                },
                {
                    "id": "foyer-feature",
                    "name": "组合书页",
                    "asset_id": component.pk,
                    "transform": {
                        "position": [0, 0, 0],
                        "rotation": [0, 0, 0],
                        "scale": [1, 1, 1],
                    },
                    "material_color": "#ffffff",
                    "visible": True,
                },
            ],
            "hotspots": [],
        }
        with self.assertRaises(ValidationError):
            save_scene_definition(
                scene=self.scene,
                actor=self.teacher,
                definition=definition,
            )

    def test_scene_definition_rejects_unavailable_asset(self):
        definition = {
            "objects": [
                {
                    "id": "object-bad",
                    "name": "无权素材",
                    "asset_id": 999999,
                    "transform": {
                        "position": [0, 0, 0],
                        "rotation": [0, 0, 0],
                        "scale": [1, 1, 1],
                    },
                    "material_color": "#ffffff",
                    "visible": True,
                }
            ],
            "hotspots": [],
        }
        with self.assertRaises(ValidationError):
            save_scene_definition(
                scene=self.scene,
                actor=self.teacher,
                definition=definition,
            )

    def test_only_business_admin_can_publish_scene(self):
        with self.assertRaises(PermissionDenied):
            publish_scene(scene=self.scene, actor=self.teacher)
        published = publish_scene(scene=self.scene, actor=self.admin)
        self.assertEqual(published.status, SceneProject.Status.PUBLISHED)
        self.assertIsNotNone(published.published_at)

    def test_scene_project_form_limits_teacher_classes(self):
        foreign_class = TeachingClass.objects.create(
            name="其他教师班级",
            code="XR-FOREIGN-01",
            teacher=self.other_teacher,
        )
        form = SceneProjectForm(user=self.teacher)
        self.assertIn(self.teaching_class, form.fields["classes"].queryset)
        self.assertNotIn(foreign_class, form.fields["classes"].queryset)


class XRScenePermissionTests(XRSceneTestBase):
    def test_role_access_to_editor_routes(self):
        editor_url = reverse("xr:scene_editor", args=[self.scene.slug])
        for user in (self.teacher, self.admin):
            self.client.force_login(user)
            self.assertEqual(self.client.get(editor_url).status_code, 200)
        for user in (self.student, self.editor, self.other_teacher):
            self.client.force_login(user)
            self.assertEqual(self.client.get(editor_url).status_code, 403)

    def test_student_scene_access_requires_publish_and_class_authorization(self):
        self.client.force_login(self.student)
        url = reverse("xr:scene_player", args=[self.scene.slug])
        self.assertEqual(self.client.get(url).status_code, 403)
        publish_scene(scene=self.scene, actor=self.admin)
        self.assertEqual(self.client.get(url).status_code, 200)
        self.scene.classes.clear()
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_runtime_asset_denied_to_unauthorized_student(self):
        outsider = User.objects.create_user(
            username="xr-outsider",
            password="StrongPass123!",
            role=User.Role.STUDENT,
        )
        publish_scene(scene=self.scene, actor=self.admin)
        self.client.force_login(outsider)
        response = self.client.get(reverse("xr:asset_runtime", args=[self.asset.pk]))
        self.assertEqual(response.status_code, 403)
        self.client.force_login(self.student)
        response = self.client.get(reverse("xr:asset_runtime", args=[self.asset.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b"".join(response.streaming_content)[:4], b"glTF")

    def test_content_editor_cannot_open_scene_library(self):
        self.client.force_login(self.editor)
        response = self.client.get(reverse("xr:scene_library"))
        self.assertEqual(response.status_code, 403)

    def test_formal_gallery_cannot_be_edited_by_its_owner(self):
        self.asset.source_scene_id = "SE-SCENE-001"
        self.asset.save(update_fields=["source_scene_id"])
        self.scene.slug = "demo-party-history-hall"
        self.scene.save(update_fields=["slug"])
        self.client.force_login(self.teacher)
        self.assertRedirects(
            self.client.get(reverse("xr:scene_editor", args=[self.scene.slug])),
            reverse("xr:scene_player", args=[self.scene.slug]),
        )
        self.assertEqual(self.client.post(
            reverse("xr:scene_save", args=[self.scene.slug]),
            data=json.dumps({"definition": self.scene.definition}),
            content_type="application/json",
        ).status_code, 403)

    def test_other_teacher_cannot_save_scene(self):
        self.client.force_login(self.other_teacher)
        response = self.client.post(
            reverse("xr:scene_save", args=[self.scene.slug]),
            data=json.dumps({"definition": self.scene.definition}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)

    def test_csrf_required_for_scene_save(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.teacher)
        url = reverse("xr:scene_save", args=[self.scene.slug])
        body = json.dumps({"definition": self.scene.definition})
        blocked = client.post(url, data=body, content_type="application/json")
        self.assertEqual(blocked.status_code, 403)
        page = client.get(reverse("xr:scene_editor", args=[self.scene.slug]))
        self.assertEqual(page.status_code, 200)
        token = client.cookies["csrftoken"].value
        accepted = client.post(
            url,
            data=body,
            content_type="application/json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(accepted.status_code, 200)


class XRVisitTests(XRSceneTestBase):
    def test_heartbeat_accumulates_only_reasonable_intervals(self):
        self.scene = publish_scene(scene=self.scene, actor=self.admin)
        now = timezone.now()
        visit = record_visit_heartbeat(
            scene=self.scene,
            student=self.student,
            session_key="0b9e7564-8ee5-4550-9e04-dd5227bd7069",
            position={"x": 0, "y": 1.6, "z": 2},
            now=now - timedelta(seconds=30),
        )
        self.assertEqual(visit.active_seconds, 0)
        visit = record_visit_heartbeat(
            scene=self.scene,
            student=self.student,
            session_key=visit.session_key,
            position={"x": 2, "y": 1.6, "z": 4},
            hotspot="序厅",
            now=now,
        )
        self.assertEqual(visit.active_seconds, 30)
        visit = record_visit_heartbeat(
            scene=self.scene,
            student=self.student,
            session_key=visit.session_key,
            position={"x": 2, "y": 1.6, "z": 4},
            now=now + timedelta(minutes=10),
        )
        self.assertEqual(visit.active_seconds, 30)
        self.assertEqual(
            SceneVisit.objects.get(pk=visit.pk).last_hotspot,
            "",
        )

    def test_revoked_student_cannot_append_heartbeat(self):
        self.scene = publish_scene(scene=self.scene, actor=self.admin)
        self.scene.classes.clear()
        with self.assertRaises(PermissionDenied):
            record_visit_heartbeat(
                scene=self.scene,
                student=self.student,
                session_key="0c64e279-47b8-4668-9a26-58f4861508d8",
                position={},
            )


class XRMultiUserRoomTests(XRSceneTestBase):
    def setUp(self):
        super().setUp()
        self.scene = publish_scene(scene=self.scene, actor=self.admin)

    def test_teacher_creates_room_and_student_syncs_presence(self):
        room = create_scene_room(scene=self.scene, host=self.teacher)
        student_presence = join_scene_room(room=room, user=self.student)
        update_room_presence(
            room=room,
            presence=student_presence,
            position={"x": 1, "y": 1.6, "z": 2},
            heading=90,
        )
        members = list(room_members(room=room))
        self.assertEqual(len(members), 1)
        self.assertEqual(members[0].user, self.student)
        self.assertEqual(members[0].position["x"], 1)

    def test_room_chat_is_persisted_and_sensitive_terms_are_rejected(self):
        room = create_scene_room(scene=self.scene, host=self.teacher)
        message = post_room_message(
            room=room,
            sender=self.student,
            text="请分享本节的学习体会。",
        )
        self.assertEqual(message.kind, SceneRoomMessage.Kind.CHAT)
        self.assertEqual(
            room.messages.get(pk=message.pk).content,
            "请分享本节的学习体会。",
        )
        with self.assertRaises(ValidationError):
            post_room_message(
                room=room,
                sender=self.student,
                text="包含赌博内容的消息",
            )
        self.assertEqual(room.messages.count(), 1)

    def test_unauthorized_student_cannot_join_room(self):
        outsider = User.objects.create_user(
            username="xr-room-outsider",
            password="StrongPass123!",
            role=User.Role.STUDENT,
        )
        room = create_scene_room(scene=self.scene, host=self.teacher)
        with self.assertRaises(PermissionDenied):
            join_scene_room(room=room, user=outsider)

    def test_room_endpoints_require_server_side_authorization(self):
        create_url = reverse("xr:room_create", args=[self.scene.slug])
        self.client.force_login(self.student)
        self.assertEqual(self.client.post(create_url).status_code, 403)
        self.client.force_login(self.teacher)
        created = self.client.post(create_url)
        self.assertEqual(created.status_code, 200)
        code = created.json()["code"]
        self.client.force_login(self.student)
        joined = self.client.post(reverse("xr:room_join", args=[code]))
        self.assertEqual(joined.status_code, 200)
        synced = self.client.post(
            reverse("xr:room_sync", args=[code]),
            data=json.dumps(
                {
                    "position": {"x": 2, "y": 1.6, "z": 3},
                    "heading": 45,
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(synced.status_code, 200)
        self.assertEqual(synced.json()["members"][0]["position"]["x"], 2)
        self.assertIn("messages", synced.json())
        member = synced.json()["members"][0]
        self.assertTrue(member["is_self"])
        self.assertTrue(member["member_id"])
        self.assertNotIn("session_key", member)

    def test_room_join_reports_missing_wrong_scene_and_closed_room(self):
        room = create_scene_room(scene=self.scene, host=self.teacher)
        url = reverse("xr:room_join", args=[room.code])
        self.client.force_login(self.student)
        missing = self.client.post(reverse("xr:room_join", args=["FFFFFFF"]))
        self.assertEqual(missing.status_code, 404)
        self.assertFalse(missing.json()["ok"])
        wrong_scene = self.client.post(url, {"scene_slug": "another-scene"}, content_type="application/json")
        self.assertEqual(wrong_scene.status_code, 409)
        self.assertFalse(room.presences.filter(user=self.student).exists())
        room.status = SceneRoom.Status.CLOSED
        room.save(update_fields=["status"])
        closed = self.client.post(url, {"scene_slug": self.scene.slug}, content_type="application/json")
        self.assertEqual(closed.status_code, 409)
        self.assertFalse(closed.json()["ok"])
        self.assertFalse(room.presences.filter(user=self.student).exists())

    def test_sqlite_retry_recovers_from_transient_lock(self):
        attempts = {"count": 0}

        def operation():
            attempts["count"] += 1
            if attempts["count"] < 3:
                raise OperationalError("database is locked")
            return "ok"

        with patch("apps.xr.services.time.sleep"):
            self.assertEqual(_run_with_sqlite_retry(operation), "ok")
        self.assertEqual(attempts["count"], 3)

    def test_room_join_returns_service_unavailable_for_persistent_lock(self):
        room = create_scene_room(scene=self.scene, host=self.teacher)
        self.client.force_login(self.student)
        with patch(
            "apps.xr.views.join_scene_room",
            side_effect=OperationalError("database is locked"),
        ), patch("apps.xr.services.time.sleep"):
            response = self.client.post(reverse("xr:room_join", args=[room.code]))
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response["Retry-After"], "1")


class XRAnimationTests(XRSceneTestBase):
    def setUp(self):
        super().setUp()
        self.asset.animation_clips = [
            {"id": "satellite_deploy", "duration_seconds": 4, "shared": True},
            {"id": "wind_turbine", "duration_seconds": 3, "shared": False},
        ]
        self.asset.save(update_fields=["animation_clips"])
        self.room = create_scene_room(scene=self.scene, host=self.teacher)
        self.message = {"object_id": "base-scene", "clip_id": "satellite_deploy",
                        "status": "playing", "time": 1.2, "speed": 1.5}

    def test_only_host_can_broadcast_a_shared_scene_clip(self):
        for actor in (self.student, self.other_teacher, self.admin):
            with self.assertRaises(PermissionDenied):
                update_room_animation(room_id=self.room.pk, actor=actor, data=self.message)
        for malformed in ({"time": float("nan")}, {"clip_id": "wind_turbine"}, {"object_id": "other"}):
            with self.assertRaises(ValidationError):
                update_room_animation(room_id=self.room.pk, actor=self.teacher,
                                      data={**self.message, **malformed})
        accepted = update_room_animation(room_id=self.room.pk, actor=self.teacher, data=self.message)
        self.room.refresh_from_db()
        self.assertEqual(accepted, self.room.state["animation"])
        self.assertEqual(accepted["version"], 2)
        self.assertEqual(accepted["time"], 1.2)

    def test_scene_hotspot_persists_only_a_clip_from_the_associated_asset(self):
        definition = self.scene.definition.copy()
        definition["hotspots"] = [{"id": "space-hotspot", "label": "航天教学",
                                   "owner_object_id": "base-scene", "position": [0, 1, 2],
                                   "animation_id": "satellite_deploy", "animation_trigger": "play",
                                   "animation_note": "观察铰链。"}]
        saved = save_scene_definition(scene=self.scene, actor=self.teacher, definition=definition)
        self.assertEqual(saved.definition["hotspots"][0]["animation_id"], "satellite_deploy")
        definition["hotspots"][0]["owner_object_id"] = ""
        with self.assertRaises(ValidationError):
            save_scene_definition(scene=saved, actor=self.teacher, definition=definition)

    def test_guide_route_persists_in_order_and_rejects_invalid_stops(self):
        guide = SceneAsset.objects.get(slug=SceneAsset.CLASSROOM_GUIDE)
        definition = {
            "objects": [
                *self.scene.definition["objects"],
                {"id": "route-guide", "asset_id": guide.pk, "visible": True},
            ],
            "hotspots": [
                {"id": key, "content": "对照展品的说明与记录。", "position": [0, 1, 2],
                 "owner_object_id": "route-guide", "animation_id": "guide-talk"}
                for key in ("first-stop", "second-stop")
            ],
            "guide_route": ["second-stop", "first-stop"],
            "guide_leader": "route-guide",
        }
        saved = save_scene_definition(scene=self.scene, actor=self.teacher, definition=definition)
        self.assertEqual(saved.definition["guide_route"], ["second-stop", "first-stop"])
        self.assertEqual(saved.definition["guide_leader"], "route-guide")
        for invalid in (["missing"], ["first-stop", "first-stop"], [{"id": "first-stop"}]):
            with self.subTest(invalid=invalid), self.assertRaises(ValidationError):
                save_scene_definition(scene=saved, actor=self.teacher,
                                      definition={**definition, "guide_route": invalid})
        for leader in ("base-scene", "missing-guide", {"id": "route-guide"}):
            with self.subTest(leader=leader), self.assertRaises(ValidationError):
                save_scene_definition(scene=saved, actor=self.teacher,
                                      definition={**definition, "guide_leader": leader})

    def test_mobile_profile_uses_the_existing_asset_permission(self):
        self.asset.mobile_glb = SimpleUploadedFile("mobile.glb", b"glTF-mobile")
        self.asset.save(update_fields=["mobile_glb"])
        url = reverse("xr:asset_runtime", args=[self.asset.pk]) + "?profile=mobile"
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(url).status_code, 403)
        publish_scene(scene=self.scene, actor=self.admin)
        response = self.client.get(url)
        self.addCleanup(response.close)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b"".join(response.streaming_content), b"glTF-mobile")
