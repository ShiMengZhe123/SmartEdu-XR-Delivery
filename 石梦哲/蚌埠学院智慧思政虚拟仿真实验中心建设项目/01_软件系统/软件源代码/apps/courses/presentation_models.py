from uuid import uuid4

from django.conf import settings
from django.db import models


def source_path(instance, filename):
    return f"course_presentations/{instance.course_id}/{uuid4().hex}/{filename}"


def image_path(instance, filename):
    return f"course_presentations/{instance.presentation.course_id}/pages/{uuid4().hex}.png"


def audio_path(instance, filename):
    return f"course_presentations/{instance.presentation.course_id}/audio/{uuid4().hex}.wav"


class CoursePresentation(models.Model):
    class Status(models.TextChoices):
        UPLOADED = "uploaded", "已上传"
        PARSING = "parsing", "正在解析"
        PARSED = "parsed", "已解析"
        GENERATING = "generating", "正在生成讲稿"
        DRAFT = "draft", "讲稿草稿"
        FAILED = "failed", "处理失败"
        READY = "ready", "教师已确认"

    course = models.OneToOneField("courses.Course", on_delete=models.CASCADE, related_name="presentation")
    source = models.FileField(upload_to=source_path)
    status = models.CharField(max_length=16, choices=Status, default=Status.UPLOADED)
    job_started_at = models.DateTimeField(null=True)
    error = models.CharField(max_length=300, blank=True)
    title = models.CharField(max_length=140, blank=True)
    objectives = models.TextField(blank=True)
    summary = models.TextField(blank=True)
    model_name = models.CharField(max_length=80, blank=True)
    show_avatar = models.BooleanField(default=False)
    show_subtitles = models.BooleanField(default=True)
    voice = models.CharField(max_length=120, blank=True)
    access_password_hash = models.CharField(max_length=128, blank=True)


class PresentationPage(models.Model):
    presentation = models.ForeignKey(CoursePresentation, on_delete=models.CASCADE, related_name="pages")
    number = models.PositiveSmallIntegerField()
    position = models.PositiveSmallIntegerField()
    title = models.CharField(max_length=160)
    chapter = models.CharField(max_length=160, blank=True)
    text = models.TextField(blank=True)
    image = models.FileField(upload_to=image_path, blank=True)
    audio = models.FileField(upload_to=audio_path, blank=True)
    audio_duration = models.FloatField(default=0)
    warning = models.CharField(max_length=200, blank=True)
    narration = models.TextField(blank=True)
    key_points = models.TextField(blank=True)
    proposed_question = models.TextField(blank=True)
    seconds = models.PositiveSmallIntegerField(default=20)
    checkpoint = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ("position", "number")
        constraints = [
            models.UniqueConstraint(fields=("presentation", "number"), name="unique_presentation_source_page"),
        ]


class PresentationStudy(models.Model):
    presentation = models.ForeignKey(CoursePresentation, on_delete=models.CASCADE, related_name="studies")
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    position = models.PositiveSmallIntegerField(default=0)
    furthest = models.PositiveSmallIntegerField(default=0)
    offset = models.PositiveSmallIntegerField(default=0)
    seconds = models.PositiveIntegerField(default=0)
    completed = models.BooleanField(default=False)
    favorite = models.BooleanField(default=False)
    last_seen = models.DateTimeField(null=True)
    answers = models.JSONField(default=dict, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("presentation", "student"), name="unique_presentation_student"),
        ]


class PresentationQuestion(models.Model):
    study = models.ForeignKey(PresentationStudy, on_delete=models.CASCADE, related_name="questions")
    question = models.CharField(max_length=1000)
    answer = models.TextField()
    references = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)
