import json
from uuid import uuid4

from django.core import signing
from django.urls import reverse

from .models import ScenePracticeAttempt
from .practice_catalog import BY_ID
from .practice_offline import SALT, _revision, package_practices
from .practice_tasks import OBJECTIVE_TASKS, assess_step
from .tests import XRSceneTestBase


def motion_state(task, **values):
    frames = {"mid": (2, "paused", 1), "slow": (1, "playing", .5), "end": (4, "paused", 1)}
    seconds, status, speed = frames[task.mode]
    return {
        "object": "base-scene", "clip": task.clip, "seconds": str(seconds), "duration": "4",
        "speed": str(speed), "status": status, "played": "1", "finished": "1", "continuous": "1",
    } | values


class ObjectivePracticeTests(XRSceneTestBase):
    def setUp(self):
        super().setUp()
        self.task = OBJECTIVE_TASKS[0]
        self.asset.animation_clips = [{"id": self.task.clip, "title": "测试课件", "duration_seconds": 4}]
        self.asset.save(update_fields=["animation_clips"])
        self.scene.slug = "demo-party-history-hall"
        self.scene.status = self.scene.Status.PUBLISHED
        self.scene.save(update_fields=["slug", "status"])
        self.scene.refresh_from_db()
        self.client.force_login(self.student)
        self.url = reverse("xr:practice_detail", args=[self.task.id])

    def test_each_check_requires_the_actual_animation_and_state(self):
        self.assertEqual(len(OBJECTIVE_TASKS), 14)
        for task in OBJECTIVE_TASKS:
            with self.subTest(task=task.id):
                state = motion_state(task)
                self.assertTrue(assess_step(task, "observe", state, authored_duration=4)[0])
                self.assertFalse(assess_step(task, "observe", state, authored_duration=20)[0])
                for change in ({"played": "0"}, {"clip": "other"}, {"seconds": "0"}):
                    self.assertFalse(assess_step(task, "observe", state | change, authored_duration=4)[0])
                if task.mode != "mid":
                    self.assertFalse(assess_step(
                        task, "observe", state | {"continuous": "0"}, authored_duration=4,
                    )[0])
                self.assertFalse(assess_step(task, "restore", state, authored_duration=4)[0])

    def test_legacy_form_cannot_grade_and_existing_result_is_preserved(self):
        self.assertRedirects(self.client.post(self.url, {"observed": "1", "answer": str(self.task.correct)}),
                             self.url)
        self.assertFalse(ScenePracticeAttempt.objects.filter(activity_id=self.task.id).exists())
        observe = motion_state(self.task) | {"step": "observe", "revision": "0"}
        self.client.post(self.url, observe)
        self.client.post(self.url, observe)
        attempt = ScenePracticeAttempt.objects.get(activity_id=self.task.id)
        self.assertEqual((attempt.task_position, attempt.attempts, attempt.passed_at), (1, 1, None))
        self.client.post(self.url, {"step": "identify", "revision": "1", "answer": str(self.task.correct)})
        restore = motion_state(self.task, seconds="0", status="stopped", restored="1")
        self.client.post(self.url, restore | {"step": "restore", "revision": "2"})
        attempt.refresh_from_db()
        self.assertIsNotNone(attempt.passed_at)
        self.assertEqual((attempt.task_position, attempt.attempts), (3, 3))
        self.client.post(self.url, {"step": "reset", "revision": "3"})
        attempt.refresh_from_db()
        self.assertIsNotNone(attempt.passed_at)
        self.assertEqual(attempt.task_position, 0)

    def test_new_offline_and_previously_signed_offline_packages(self):
        grant = package_practices(self.scene, self.student)
        entry = next(item for item in grant["items"] if item["id"] == self.task.id)
        self.assertTrue(entry["objective"])
        self.assertNotIn("correct", entry)
        observe = motion_state(self.task)
        restore = observe | {"seconds": "0", "status": "stopped", "restored": "1"}
        operations = {"observe": observe, "restore": restore, "answer": str(self.task.correct)}

        def submit(token, state, nonce=None):
            return self.client.post(reverse("xr:practice_sync_json"), {
                "record": json.dumps({"id": str(nonce or uuid4()), "task": self.task.id,
                                      "grant": token, "operations": state}),
            }).json()

        self.assertFalse(submit(grant["grant"], operations | {"observe": observe | {"played": "0"}})["passed"])
        nonce = uuid4()
        self.assertTrue(submit(grant["grant"], operations, nonce)["passed"])
        self.assertTrue(submit(grant["grant"], operations, nonce)["repeated"])
        old_token = signing.dumps({
            "student": self.student.pk, "scene": self.scene.pk,
            "tasks": {self.task.id: _revision(BY_ID[self.task.id])},
        }, salt=SALT, compress=True)
        self.assertTrue(submit(old_token, operations | {"observe": {
            key: value for key, value in observe.items() if key != "continuous"
        }})["passed"])
