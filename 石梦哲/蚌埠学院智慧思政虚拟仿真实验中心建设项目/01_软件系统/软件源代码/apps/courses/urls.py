from django.urls import path

from . import presentation_views, views

app_name = "courses"

urlpatterns = [
    path("courses/<slug:slug>/ai-lesson/edit/", presentation_views.editor, name="presentation_editor"),
    path("courses/<slug:slug>/ai-lesson/job/", presentation_views.job, name="presentation_job"),
    path("courses/<slug:slug>/ai-lesson/save/", presentation_views.save, name="presentation_save"),
    path("courses/<slug:slug>/ai-lesson/source/", presentation_views.source, name="presentation_source"),
    path("courses/<slug:slug>/ai-lesson/pages/<int:number>/", presentation_views.page_image, name="presentation_image"),
    path("courses/<slug:slug>/ai-lesson/audio/<int:number>/", presentation_views.page_audio, name="presentation_audio"),
    path("courses/<slug:slug>/ai-lesson/transcribe/", presentation_views.transcribe, name="presentation_transcribe"),
    path("courses/<slug:slug>/ai-lesson/", presentation_views.player, name="presentation_player"),
    path("courses/<slug:slug>/ai-lesson/playback/", presentation_views.playback, name="presentation_playback"),
    path("courses/<slug:slug>/ai-lesson/unlock/", presentation_views.unlock, name="presentation_unlock"),
    path("courses/<slug:slug>/ai-lesson/favorite/", presentation_views.favorite, name="presentation_favorite"),
    path("courses/<slug:slug>/ai-lesson/ask/", presentation_views.ask, name="presentation_ask"),
    path("courses/<slug:slug>/ai-lesson/export/<str:kind>/", presentation_views.export, name="presentation_export"),
    path("courses/<slug:slug>/ai-lesson/records/", presentation_views.records, name="presentation_records"),
    path("teaching/", views.teacher_workspace, name="teacher_workspace"),
    path("teaching/classes/", views.class_list, name="class_list"),
    path("teaching/classes/new/", views.class_create, name="class_create"),
    path("teaching/classes/<int:pk>/", views.class_detail, name="class_detail"),
    path("teaching/classes/<int:pk>/edit/", views.class_edit, name="class_edit"),
    path(
        "teaching/classes/<int:pk>/students/add/",
        views.class_add_student,
        name="class_add_student",
    ),
    path(
        "teaching/classes/<int:pk>/students/import/",
        views.class_import_students,
        name="class_import_students",
    ),
    path(
        "teaching/classes/<int:pk>/students/template/",
        views.student_csv_template,
        name="student_csv_template",
    ),
    path(
        "teaching/classes/<int:pk>/students/<int:membership_pk>/remove/",
        views.class_remove_student,
        name="class_remove_student",
    ),
    path("teaching/courses/", views.course_list, name="course_list"),
    path("teaching/courses/new/", views.course_create, name="course_create"),
    path(
        "teaching/courses/<slug:slug>/edit/",
        views.course_edit,
        name="course_edit",
    ),
    path(
        "teaching/courses/<slug:slug>/submit-review/",
        views.course_submit_review,
        name="course_submit_review",
    ),
    path(
        "teaching/courses/<slug:slug>/chapters/new/",
        views.chapter_create,
        name="chapter_create",
    ),
    path(
        "teaching/courses/<slug:slug>/chapters/<int:chapter_pk>/edit/",
        views.chapter_edit,
        name="chapter_edit",
    ),
    path(
        "teaching/courses/<slug:slug>/chapters/<int:chapter_pk>/move/",
        views.chapter_move,
        name="chapter_move",
    ),
    path(
        "teaching/courses/<slug:slug>/chapters/<int:chapter_pk>/delete/",
        views.chapter_delete,
        name="chapter_delete",
    ),
    path(
        "teaching/courses/<slug:slug>/resources/upload/",
        views.resource_upload,
        name="resource_upload",
    ),
    path(
        "teaching/resources/<int:pk>/toggle/",
        views.resource_toggle_active,
        name="resource_toggle_active",
    ),
    path("learning/classes/", views.student_class_list, name="student_class_list"),
    path(
        "learning/classes/<int:pk>/",
        views.student_class_detail,
        name="student_class_detail",
    ),
    path("learning/courses/", views.student_course_list, name="student_course_list"),
    path("courses/<slug:slug>/", views.course_detail, name="course_detail"),
    path(
        "courses/<slug:slug>/cover/",
        views.course_cover_by_slug,
        name="course_cover_by_slug",
    ),
    path("course-covers/<int:pk>/", views.course_cover, name="course_cover"),
    path(
        "learning/resources/<int:pk>/preview/",
        views.resource_preview,
        name="resource_preview",
    ),
    path(
        "learning/resources/<int:pk>/download/",
        views.resource_download,
        name="resource_download",
    ),
    path("manage/courses/", views.admin_course_review, name="admin_course_review"),
    path(
        "manage/courses/<int:pk>/action/",
        views.admin_course_action,
        name="admin_course_action",
    ),
]
