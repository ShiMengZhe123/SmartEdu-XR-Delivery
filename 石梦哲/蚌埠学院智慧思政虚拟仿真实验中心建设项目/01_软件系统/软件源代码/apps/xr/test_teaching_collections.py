from contextlib import closing
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile

from django.urls import reverse

from .models import SceneProject
from .teaching_collections import ANHUI_TOPICS, THREE_D_RESOURCES
from .tests import XRSceneTestBase


class TeachingCollectionTests(XRSceneTestBase):
    def test_standalone_package_contains_the_authorized_runtime(self):
        self.scene.slug = "demo-party-history-hall"
        self.scene.status = SceneProject.Status.PUBLISHED
        self.scene.save(update_fields=("slug", "status"))
        self.asset.animation_clips = [{"id": "book_page_turn"}]
        self.asset.save(update_fields=("animation_clips",))
        scope = ("catalog", "archive-preservation", "archive-preservation")
        viewer = reverse("xr:teaching_model", args=scope)
        model = reverse("xr:teaching_model_media", args=(*scope, "glb"))
        package = reverse("xr:teaching_model_media", args=(*scope, "package"))
        self.client.force_login(self.student)
        self.assertContains(self.client.get(viewer), model)
        self.assertNotContains(self.client.get(viewer), package)
        with closing(self.client.get(model)) as response:
            self.assertEqual(response["Content-Type"], "model/gltf-binary")
            payload = b"".join(response.streaming_content)
            self.assertTrue(payload.startswith(b"glTF"))
        self.assertEqual(self.client.get(package).status_code, 404)
        self.client.force_login(self.teacher)
        self.assertContains(self.client.get(viewer), package)
        with closing(self.client.get(package)) as response:
            self.assertEqual(response["Content-Type"], "application/zip")
            with ZipFile(BytesIO(b"".join(response.streaming_content))) as archive:
                self.assertIsNone(archive.testzip())
                contents = archive.read("党史文献阅览与保护.glb")
                self.assertEqual(sha256(contents).digest(), sha256(payload).digest())
        self.client.force_login(self.student)
        self.scene.classes.clear()
        self.assertEqual(self.client.get(model).status_code, 404)

    def test_library_filters_by_scene_permission_and_actual_exercise(self):
        self.scene.slug = "demo-party-history-hall"
        self.scene.status = SceneProject.Status.PUBLISHED
        self.scene.save(update_fields=("slug", "status"))
        self.asset.animation_clips = [{"id": "book_page_turn"}]
        self.asset.save(update_fields=("animation_clips",))
        self.client.force_login(self.student)
        catalog = self.client.get(reverse("xr:resource_library"))
        self.assertContains(catalog, "党史文献阅览与保护")
        self.assertNotContains(catalog, "模拟法庭的证据核对")
        filtered = self.client.get(reverse("xr:resource_library"), {"category": "法治与公共治理"})
        self.assertNotContains(filtered, "党史文献阅览与保护")
        detail = reverse("xr:resource_detail", args=["archive-preservation"])
        self.assertContains(self.client.get(detail), reverse("xr:practice_detail", args=["book-binding"]))
        self.scene.classes.clear()
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertNotContains(self.client.get(reverse("xr:resource_library")), "党史文献阅览与保护")

    def test_panorama_media_cannot_be_accessed_after_scene_revocation(self):
        from .practice_catalog import GALLERY_SLUGS

        self.scene.slug = GALLERY_SLUGS["002"]
        self.scene.status = SceneProject.Status.PUBLISHED
        self.scene.save(update_fields=("slug", "status"))
        asset = reverse("xr:panorama_media", args=["foyer"])
        self.assertEqual(self.client.get(asset).status_code, 302)
        self.client.force_login(self.student)
        response = self.client.get(asset)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/jpeg")
        self.assertEqual(response["Cache-Control"], "private, no-store")
        self.assertTrue(next(response.streaming_content).startswith(b"\xff\xd8"))
        response.close()
        self.assertEqual(self.client.get(reverse("xr:panorama_media", args=["unknown"])).status_code, 404)
        self.scene.classes.clear()
        self.assertEqual(self.client.get(asset).status_code, 403)
        self.assertEqual(self.client.get(reverse("xr:panorama_tour")).status_code, 403)

    def test_collections_link_to_unique_resources(self):
        from .practice_views import RESOURCES

        self.assertEqual(len(THREE_D_RESOURCES), len({row.exercise for row in THREE_D_RESOURCES}))
        self.assertEqual(len({row.key for row in ANHUI_TOPICS}), 6)
        self.assertTrue(all(row.exercise in RESOURCES for row in THREE_D_RESOURCES))
        self.assertTrue(all(key in RESOURCES for row in ANHUI_TOPICS for key in row.exercises))

    def test_anhui_video_and_subtitles_use_primary_venue_permission(self):
        from .practice_catalog import GALLERY_SLUGS

        self.scene.slug = GALLERY_SLUGS["002"]
        self.scene.status = SceneProject.Status.PUBLISHED
        self.scene.save(update_fields=("slug", "status"))
        self.asset.animation_clips = [{"id": "wing_002_dabie"}]
        self.asset.save(update_fields=("animation_clips",))
        self.client.force_login(self.student)
        detail = self.client.get(reverse("xr:anhui_detail", args=["dabie"]))
        self.assertContains(detail, "大别山红色精神")
        media = reverse("xr:anhui_media", args=["dabie", "video"])
        self.assertContains(detail, media)
        response = self.client.get(media)
        self.assertEqual(response["Content-Type"], "video/mp4")
        response.close()
        captions = self.client.get(reverse("xr:anhui_media", args=["dabie", "subtitles"]))
        self.assertTrue(next(captions.streaming_content).startswith(b"WEBVTT"))
        captions.close()
        self.scene.classes.clear()
        self.assertEqual(self.client.get(media).status_code, 404)

    def test_anhui_space_uses_server_grading_and_scene_access(self):
        from .practice_catalog import GALLERY_SLUGS

        self.scene.slug = GALLERY_SLUGS["002"]
        self.scene.status = SceneProject.Status.PUBLISHED
        self.scene.save(update_fields=("slug", "status"))
        self.asset.animation_clips = [{"id": "wing_002_dabie"}]
        self.asset.save(update_fields=("animation_clips",))
        page = reverse("xr:anhui_space", args=["dabie"])
        model = reverse("xr:anhui_space_media", args=["dabie", "glb"])
        self.client.force_login(self.student)
        self.assertContains(self.client.get(page), model)
        with closing(self.client.get(model)) as response:
            self.assertEqual(response.status_code, 200)
            self.assertTrue(next(response.streaming_content).startswith(b"glTF"))
        self.assertEqual(self.client.post(page, {"station": "3", "answer": "1"}).status_code, 400)
        self.assertEqual(self.client.post(page, {"station": "0", "answer": "0"}).json(),
                         {"correct": False, "passed": []})
        for _ in range(2):
            self.assertEqual(self.client.post(page, {"station": "0", "answer": "1"}).json(),
                             {"correct": True, "passed": [0]})
        self.assertContains(self.client.get(page), '"passed": [0]')
        self.scene.classes.clear()
        self.assertEqual(self.client.get(page).status_code, 404)
        self.assertEqual(self.client.get(model).status_code, 404)
        self.assertEqual(self.client.post(page, {"station": "0", "answer": "1"}).status_code, 404)
