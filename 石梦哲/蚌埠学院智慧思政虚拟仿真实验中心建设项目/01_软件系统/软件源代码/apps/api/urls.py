from django.urls import path

from . import client_workspace, offline_scene, views

app_name = "api"

urlpatterns = [
    path("health/", views.health, name="health"),
    path("client/version/", views.client_version, name="client_version"),
    path("voice/status/", views.voice_status, name="voice_status"),
    path(
        "digital-human/status/",
        views.digital_human_status,
        name="digital_human_status",
    ),
    path("auth/login/", views.login, name="login"),
    path("auth/refresh/", views.refresh_token, name="refresh"),
    path("auth/logout/", views.logout, name="logout"),
    path("me/", views.me, name="me"),
    path("client/workspace/", client_workspace.open_workspace, name="client_workspace"),
    path("my/scenes/", client_workspace.scenes, name="client_scenes"),
    path("my/scenes/<slug:slug>/offline/", offline_scene.download_scene, name="client_scene_offline"),
    path("my/scenes/<slug:slug>/offline/access/", offline_scene.scene_access, name="client_scene_offline_access"),
    path("my/classes/", views.classes, name="classes"),
    path("my/courses/", views.courses, name="courses"),
    path("courses/<slug:slug>/", views.course_detail, name="course_detail"),
    path("courses/<slug:slug>/lesson/", client_workspace.lesson, name="client_lesson"),
    path("courses/<slug:slug>/lesson/offline/", client_workspace.offline_lesson, name="client_offline_lesson"),
    path("courses/<slug:slug>/lesson/offline/sync/", client_workspace.sync_offline_lesson, name="sync_offline_lesson"),
    path("courses/<slug:slug>/lesson/export/<str:kind>/", client_workspace.lesson_export, name="client_lesson_export"),
    path("courses/<slug:slug>/lesson/<int:number>/<str:kind>/", client_workspace.lesson_media, name="client_lesson_media"),
    path(
        "courses/<slug:slug>/resources/",
        views.course_resources,
        name="course_resources",
    ),
    path("resources/", views.resources, name="resources"),
    path("resources/<int:pk>/", views.resource_detail, name="resource_detail"),
    path("resources/<int:pk>/grant/", views.resource_grant, name="resource_grant"),
    path("resources/<int:pk>/download/", views.resource_download, name="resource_download"),
    path("assignments/", views.assignments, name="assignments"),
    path("exams/", views.exams, name="exams"),
    path(
        "assessments/<str:kind>/<int:pk>/start/",
        views.start_assessment,
        name="start_assessment",
    ),
    path("submissions/<int:pk>/", views.submission_detail, name="submission_detail"),
    path("submissions/<int:pk>/answer/", views.save_answer, name="save_answer"),
    path("submissions/<int:pk>/submit/", views.submit_assessment, name="submit_assessment"),
    path("grades/", views.grades, name="grades"),
    path("learning/sync/", views.sync_learning, name="sync_learning"),
    path("notifications/", views.notifications, name="notifications"),
    path(
        "notifications/<int:pk>/read/",
        views.notification_read,
        name="notification_read",
    ),
]
