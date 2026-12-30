from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.courses.models import ClassMembership, TeachingClass, TeachingOrganization

from .device_catalog import MOTION_LESSONS, RIDES, TERRAIN, TIMELINE
from .models import SceneAsset, SceneProject
from .practice_views import RESOURCES


class EquipmentTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = User.objects.create(username="equipment-student", role=User.Role.STUDENT)
        cls.other = User.objects.create(username="equipment-other", role=User.Role.STUDENT)
        teacher = User.objects.create(username="equipment-teacher", role=User.Role.TEACHER)
        organization = TeachingOrganization.objects.create(name="测试学院", code="EQ-TEST")
        classroom = TeachingClass.objects.create(
            name="设备课测试班", code="EQ-CLASS", organization=organization, teacher=teacher,
        )
        ClassMembership.objects.create(teaching_class=classroom, student=cls.student, added_by=teacher)
        asset = SceneAsset.objects.create(
            name="革命历史展区", slug="equipment-test-asset", runtime_glb="test/scene.glb", created_by=teacher,
            category=SceneAsset.Category.ARCHITECTURE, animation_clips=[{"id": "printing_press"}],
        )
        cls.scene = SceneProject.objects.create(
            title="革命历史展区", slug="demo-se-scene-002", owner=teacher, base_asset=asset,
            status=SceneProject.Status.PUBLISHED,
            definition={"environment": {"party_history": {"galleries": [{
                "id": "printing", "label": "革命文化传播区", "position": [0, 1.7, 1], "target": [0, 1, -2],
            }]}}},
        )
        cls.scene.classes.add(classroom)

    def test_ride_uses_only_authorized_existing_activity_and_runtime(self):
        self.client.force_login(self.student)
        self.assertContains(self.client.get(reverse("xr:equipment_rides")), "手动印刷机传力观察")
        ride = self.client.get(reverse("xr:equipment_ride", args=["printing-press"]))
        self.assertContains(ride, reverse("xr:asset_runtime", args=[self.scene.base_asset_id]))
        self.assertContains(ride, reverse("xr:practice_detail", args=["printing-press"]))
        self.scene.status = SceneProject.Status.ARCHIVED
        self.scene.save(update_fields=["status"])
        self.assertEqual(self.client.get(reverse("xr:equipment_ride", args=["printing-press"])).status_code, 404)

    def test_unassigned_student_cannot_access_geometry_entry_or_narration(self):
        self.client.force_login(self.other)
        for view, args in (
            ("equipment_ride", ["printing-press"]),
            ("equipment_narration", ["printing-press"]),
            ("equipment_sand", []),
        ):
            self.assertEqual(self.client.get(reverse("xr:" + view, args=args)).status_code, 404)

    def test_catalog_references_and_authorized_software_modes(self):
        self.assertEqual(len({row.activity for row in RIDES}), 20)
        self.assertTrue(all(row.activity in RESOURCES for row in (*RIDES, *TERRAIN)))
        self.assertGreater(len({row.id for row in MOTION_LESSONS}), 10)
        self.assertTrue(all(row.answer in {"left", "right"} for row in MOTION_LESSONS))
        self.assertTrue(all(row.practice in RESOURCES for row in MOTION_LESSONS if row.practice))
        self.assertEqual(len(TIMELINE), 24)
        self.assertEqual(list(TIMELINE), sorted(TIMELINE))
        self.assertEqual(self.client.get(reverse("xr:equipment_index")).status_code, 302)
        self.client.force_login(self.student)
        self.assertContains(self.client.get(reverse("xr:equipment_motion")), "开启普通摄像头")
        self.assertContains(self.client.get(reverse("xr:equipment_slide")), "模拟位置")
