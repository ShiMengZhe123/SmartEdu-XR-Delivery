from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from apps.courses.models import ClassMembership, TeachingClass
from apps.xr.models import SceneAsset, ScenePracticeAttempt, SceneProject, SceneVisit

from .views import visible_simulation_items


class SimulationRecommendationsTests(TestCase):
    def test_student_sees_only_authorized_scenes_in_personal_priority_order(self):
        users = get_user_model()
        teacher = users.objects.create_user(username="recommend-teacher", role="teacher")
        student = users.objects.create_user(username="recommend-student", role="student")
        group = TeachingClass.objects.create(name="测试班级", code="recommend", teacher=teacher)
        ClassMembership.objects.create(teaching_class=group, student=student)
        model = SceneAsset.objects.create(slug="recommend-asset", name="素材")

        def scene(slug, title, allowed=True):
            row = SceneProject.objects.create(
                slug=slug, title=title, owner=teacher, base_asset=model, status=SceneProject.Status.PUBLISHED,
            )
            if allowed:
                row.classes.add(group)
            return row

        previous = scene("recommend-previous", "复习场馆")
        current = scene("recommend-current", "继续场馆")
        scene("recommend-new", "已授权新馆")
        scene("recommend-foreign", "无权场馆", allowed=False)
        ScenePracticeAttempt.objects.create(scene=previous, student=student, activity_id="sample", passed_at=timezone.now())
        SceneVisit.objects.create(scene=current, student=student, active_seconds=20)
        result = visible_simulation_items(student)
        self.assertEqual([row["title"] for row in result], ["继续场馆", "已授权新馆", "复习场馆"])
        self.assertEqual(result[0]["recommendation"], "从上次学习继续")
