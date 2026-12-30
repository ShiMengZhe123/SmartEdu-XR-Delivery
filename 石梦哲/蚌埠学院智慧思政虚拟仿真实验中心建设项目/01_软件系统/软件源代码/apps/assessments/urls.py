from django.urls import path

from . import views

app_name = "assessments"

urlpatterns = [
    path("teaching/questions/", views.question_list, name="question_list"),
    path("teaching/questions/new/", views.question_create, name="question_create"),
    path("teaching/questions/<int:pk>/edit/", views.question_edit, name="question_edit"),
    path("teaching/assignments/", views.assignment_list, name="assignment_list"),
    path("teaching/assignments/new/", views.assignment_create, name="assignment_create"),
    path("teaching/assignments/<int:pk>/", views.assignment_detail, name="assignment_detail"),
    path("teaching/assignments/<int:pk>/edit/", views.assignment_edit, name="assignment_edit"),
    path("teaching/exams/", views.exam_list, name="exam_list"),
    path("teaching/exams/new/", views.exam_create, name="exam_create"),
    path("teaching/exams/<int:pk>/", views.exam_detail, name="exam_detail"),
    path("teaching/exams/<int:pk>/edit/", views.exam_edit, name="exam_edit"),
    path(
        "teaching/assessments/<str:kind>/<int:pk>/publish/",
        views.assessment_publish,
        name="assessment_publish",
    ),
    path(
        "teaching/assessments/<str:kind>/<int:pk>/close/",
        views.assessment_close,
        name="assessment_close",
    ),
    path(
        "teaching/assessment-items/<int:item_pk>/score/",
        views.assessment_item_score,
        name="assessment_item_score",
    ),
    path(
        "teaching/assessment-items/<int:item_pk>/move/<str:direction>/",
        views.assessment_item_move,
        name="assessment_item_move",
    ),
    path(
        "teaching/submissions/<int:pk>/grade/",
        views.submission_grade,
        name="submission_grade",
    ),
    path(
        "teaching/submissions/<int:pk>/publish-grade/",
        views.submission_publish_grade,
        name="submission_publish_grade",
    ),
    path("teaching/gradebook/", views.gradebook, name="gradebook"),
    path("teaching/gradebook/export/", views.gradebook_export, name="gradebook_export"),
    path("learning/assignments/", views.student_assignments, name="student_assignments"),
    path(
        "learning/assignments/<int:pk>/",
        views.student_assignment_detail,
        name="student_assignment_detail",
    ),
    path("learning/exams/", views.student_exams, name="student_exams"),
    path(
        "learning/exams/<int:pk>/",
        views.student_exam_detail,
        name="student_exam_detail",
    ),
    path(
        "learning/assessments/<str:kind>/<int:pk>/start/",
        views.student_start_assessment,
        name="student_start_assessment",
    ),
    path(
        "learning/submissions/<int:pk>/take/",
        views.student_take_assessment,
        name="student_take_assessment",
    ),
    path(
        "learning/submissions/<int:pk>/save/",
        views.student_save_answer,
        name="student_save_answer",
    ),
    path(
        "learning/submissions/<int:pk>/submit/",
        views.student_submit_assessment,
        name="student_submit_assessment",
    ),
    path(
        "learning/submissions/<int:pk>/result/",
        views.student_submission_result,
        name="student_submission_result",
    ),
    path("learning/grades/", views.student_grades, name="student_grades"),
]
