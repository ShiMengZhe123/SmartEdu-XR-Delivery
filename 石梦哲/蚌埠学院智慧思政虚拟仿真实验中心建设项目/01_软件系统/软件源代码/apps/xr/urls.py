from django.urls import include, path
from apps.api import offline_scene

from . import discussion, panorama_views, practice_views, teaching_collection_views, views

app_name = "xr"

urlpatterns = [
    path("teaching/xr/", views.scene_library, name="scene_library"),
    path("teaching/xr/new/", views.scene_create, name="scene_create"),
    path("teaching/xr/<slug:slug>/editor/", views.scene_editor, name="scene_editor"),
    path("teaching/xr/<slug:slug>/save/", views.scene_save, name="scene_save"),
    path("teaching/xr/<slug:slug>/publish/", views.scene_publish, name="scene_publish"),
    path(
        "teaching/xr/<slug:slug>/revisions/<int:revision>/restore/",
        views.scene_revision_restore,
        name="scene_revision_restore",
    ),
    path("teaching/xr/<slug:slug>/rooms/", views.room_create, name="room_create"),
    path("learning/xr/", views.student_scene_list, name="student_scene_list"),
    path("learning/xr/practice/", practice_views.practice_index, name="practice_index"),
    path("learning/xr/resources/", teaching_collection_views.resource_library, name="resource_library"),
    path("learning/xr/resources/<slug:key>/", teaching_collection_views.resource_detail, name="resource_detail"),
    path("learning/xr/models/<slug:collection>/<slug:key>/<slug:model_key>/", teaching_collection_views.teaching_model, name="teaching_model"),
    path("learning/xr/models/<slug:collection>/<slug:key>/<slug:model_key>/<slug:kind>/", teaching_collection_views.teaching_model, name="teaching_model_media"),
    path("learning/xr/anhui/", teaching_collection_views.anhui_library, name="anhui_library"),
    path("learning/xr/anhui/<slug:key>/", teaching_collection_views.anhui_detail, name="anhui_detail"),
    path("learning/xr/anhui/<slug:key>/space/", teaching_collection_views.anhui_space, name="anhui_space"),
    path("learning/xr/anhui/<slug:key>/space/<slug:kind>/", teaching_collection_views.anhui_space_media, name="anhui_space_media"),
    path("learning/xr/anhui/<slug:key>/media/<slug:kind>/", teaching_collection_views.anhui_media, name="anhui_media"),
    path("learning/xr/panorama/", panorama_views.panorama_tour, name="panorama_tour"),
    path("learning/xr/panorama/media/<slug:key>/", panorama_views.panorama_media, name="panorama_media"),
    path("learning/xr/equipment/", include("apps.xr.device_urls")),
    path("learning/xr/practice/offline-sync/", practice_views.practice_sync, name="practice_sync"),
    path("learning/xr/practice/offline-sync/records/", practice_views.practice_sync_json, name="practice_sync_json"),
    path("learning/xr/offline/worker.js", offline_scene.browser_worker, name="browser_offline_worker"),
    path("learning/xr/<slug:slug>/offline-manifest/", offline_scene.browser_manifest, name="browser_offline_manifest"),
    path("learning/xr/<slug:slug>/offline-page/", offline_scene.browser_page, name="browser_offline_page"),
    path("learning/xr/<slug:slug>/media/<int:resource_id>/slides/", views.media_slides, name="media_slides"),
    path("learning/xr/<slug:slug>/completed-practices/", views.completed_scene_practices, name="completed_scene_practices"),
    path("learning/xr/practice/<slug:activity_id>/", practice_views.practice_detail, name="practice_detail"),
    path("learning/xr/<slug:slug>/", views.scene_player, name="scene_player"),
    path("learning/xr/<slug:slug>/board/<int:number>/", views.party_history_board, name="party_history_board"),
    path(
        "learning/xr/<slug:slug>/heartbeat/",
        views.scene_heartbeat,
        name="scene_heartbeat",
    ),
    path("xr/assets/<int:pk>/runtime/", views.asset_runtime, name="asset_runtime"),
    path("xr/assets/<int:pk>/preview/", views.asset_preview, name="asset_preview"),
    path("xr/rooms/<str:code>/join/", views.room_join, name="room_join"),
    path("xr/rooms/<str:code>/classroom/", views.room_classroom, name="room_classroom"),
    path("xr/rooms/<str:code>/sync/", views.room_sync, name="room_sync"),
    path("xr/rooms/<str:code>/discussion/", discussion.room_discussion, name="room_discussion"),
]
