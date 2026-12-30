from django.urls import path

from . import views

app_name = "learning"

urlpatterns = [
    path(
        "learning/courses/<slug:slug>/session/start/",
        views.start_session,
        name="start_session",
    ),
    path(
        "learning/sessions/<uuid:session_key>/heartbeat/",
        views.session_heartbeat,
        name="session_heartbeat",
    ),
    path(
        "learning/sessions/<uuid:session_key>/pause/",
        views.session_pause,
        name="session_pause",
    ),
    path(
        "learning/chapters/<int:pk>/complete/",
        views.complete_chapter,
        name="complete_chapter",
    ),
    path("learning/questions/", views.question_list, name="question_list"),
    path(
        "learning/questions/new/",
        views.question_create,
        name="question_create",
    ),
    path(
        "learning/questions/<int:pk>/",
        views.question_detail,
        name="question_detail",
    ),
    path(
        "teaching/questions-inbox/",
        views.teacher_question_list,
        name="teacher_question_list",
    ),
    path(
        "teaching/questions-inbox/<int:pk>/reply/",
        views.question_reply,
        name="question_reply",
    ),
    path("teaching/practice/", views.practice_list, name="practice_list"),
    path("teaching/practice/new/", views.practice_create, name="practice_create"),
    path("teaching/practice/<int:pk>/", views.practice_detail, name="practice_detail"),
    path(
        "teaching/practice/<int:pk>/edit/",
        views.practice_edit,
        name="practice_edit",
    ),
    path(
        "teaching/practice/<int:pk>/publish/",
        views.practice_publish,
        name="practice_publish",
    ),
    path(
        "teaching/practice/<int:pk>/close/",
        views.practice_close,
        name="practice_close",
    ),
    path(
        "teaching/practice-submissions/<int:pk>/grade/",
        views.practice_grade,
        name="practice_grade",
    ),
    path(
        "teaching/practice-submissions/<int:pk>/publish-grade/",
        views.practice_publish_grade,
        name="practice_publish_grade",
    ),
    path("teaching/analytics/", views.analytics_dashboard, name="teacher_analytics"),
    path(
        "manage/teaching-analytics/",
        views.admin_analytics_dashboard,
        name="admin_analytics",
    ),
    path(
        "learning/practice/",
        views.student_practice_list,
        name="student_practice_list",
    ),
    path(
        "learning/practice/<int:pk>/",
        views.student_practice_detail,
        name="student_practice_detail",
    ),
    path(
        "learning/practice/<int:pk>/submit/",
        views.student_practice_submit,
        name="student_practice_submit",
    ),
    path(
        "learning/practice-submissions/<int:pk>/attachment/",
        views.practice_attachment,
        name="practice_attachment",
    ),
]
