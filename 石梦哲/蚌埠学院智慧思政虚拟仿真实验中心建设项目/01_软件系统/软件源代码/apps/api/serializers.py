from rest_framework import serializers

from apps.assessments.models import Assignment, Exam, GradeRecord, Submission
from apps.courses.models import Course, CourseChapter, TeachingClass
from apps.learning.models import CourseProgress
from apps.resources.models import LearningResource

from .models import ClientNotification


class UserSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    username = serializers.CharField()
    display_name = serializers.SerializerMethodField()
    role = serializers.CharField()
    role_label = serializers.SerializerMethodField()
    organization = serializers.CharField()
    is_superuser = serializers.BooleanField()

    def get_display_name(self, user):
        return user.display_name or user.get_full_name() or user.username

    def get_role_label(self, user):
        if user.is_superuser:
            return "技术超级管理员"
        return user.get_role_display()


class TeachingClassSerializer(serializers.ModelSerializer):
    teacher_name = serializers.SerializerMethodField()

    class Meta:
        model = TeachingClass
        fields = ("id", "name", "code", "description", "is_active", "teacher_name")

    def get_teacher_name(self, teaching_class):
        teacher = teaching_class.teacher
        return teacher.display_name or teacher.get_full_name() or teacher.username


class CourseSerializer(serializers.ModelSerializer):
    teacher_name = serializers.SerializerMethodField()
    chapter_count = serializers.IntegerField(read_only=True)
    resource_count = serializers.IntegerField(read_only=True)
    class_names = serializers.SerializerMethodField()
    progress_percent = serializers.SerializerMethodField()
    effective_seconds = serializers.SerializerMethodField()

    class Meta:
        model = Course
        fields = (
            "id",
            "title",
            "slug",
            "description",
            "status",
            "teacher_name",
            "chapter_count",
            "resource_count",
            "class_names",
            "progress_percent",
            "effective_seconds",
        )

    def get_teacher_name(self, course):
        teacher = course.teacher
        return teacher.display_name or teacher.get_full_name() or teacher.username

    def get_class_names(self, course):
        return list(course.classes.values_list("name", flat=True))

    def _progress(self, course):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return None
        if request.user.role != "student":
            return None
        return CourseProgress.objects.filter(
            student=request.user,
            course=course,
        ).first()

    def get_progress_percent(self, course):
        progress = self._progress(course)
        return str(progress.progress_percent) if progress else "0.00"

    def get_effective_seconds(self, course):
        progress = self._progress(course)
        return progress.total_seconds if progress else 0


class ChapterSerializer(serializers.ModelSerializer):
    resource_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = CourseChapter
        fields = (
            "id",
            "title",
            "description",
            "parent",
            "sort_order",
            "is_visible",
            "resource_count",
        )


class LearningResourceSerializer(serializers.ModelSerializer):
    resource_kind_label = serializers.SerializerMethodField()
    playable = serializers.BooleanField(source="playable_in_browser", read_only=True)
    playback_status = serializers.CharField(read_only=True)
    download_url = serializers.SerializerMethodField()
    grant_url = serializers.SerializerMethodField()
    course_id = serializers.IntegerField(read_only=True)
    chapter_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = LearningResource
        fields = (
            "id",
            "title",
            "description",
            "course_id",
            "chapter_id",
            "resource_kind",
            "resource_kind_label",
            "original_filename",
            "content_type",
            "file_size",
            "checksum_sha256",
            "version",
            "source",
            "license",
            "is_offline_allowed",
            "offline_ttl_hours",
            "playable",
            "playback_status",
            "download_url",
            "grant_url",
            "created_at",
        )

    def get_resource_kind_label(self, resource):
        return resource.get_resource_kind_display()

    def get_download_url(self, resource):
        request = self.context.get("request")
        path = f"/api/v1/resources/{resource.pk}/download/"
        return request.build_absolute_uri(path) if request else path

    def get_grant_url(self, resource):
        request = self.context.get("request")
        path = f"/api/v1/resources/{resource.pk}/grant/"
        return request.build_absolute_uri(path) if request else path


class AssignmentSummarySerializer(serializers.ModelSerializer):
    course_title = serializers.CharField(source="course.title", read_only=True)
    item_count = serializers.IntegerField(read_only=True)
    submission = serializers.SerializerMethodField()

    class Meta:
        model = Assignment
        fields = (
            "id",
            "title",
            "description",
            "course_title",
            "open_at",
            "due_at",
            "status",
            "total_score",
            "item_count",
            "submission",
        )

    def get_submission(self, assignment):
        request = self.context.get("request")
        submission = assignment.submissions.filter(student=request.user).order_by(
            "-attempt_number"
        ).first()
        if not submission:
            return None
        return {
            "id": submission.pk,
            "status": submission.status,
            "status_label": submission.get_status_display(),
            "deadline_at": submission.deadline_at,
            "total_score": (
                str(submission.total_score)
                if submission.status == Submission.Status.PUBLISHED
                else None
            ),
        }


class ExamSummarySerializer(serializers.ModelSerializer):
    course_title = serializers.CharField(source="course.title", read_only=True)
    item_count = serializers.IntegerField(read_only=True)
    submission = serializers.SerializerMethodField()

    class Meta:
        model = Exam
        fields = (
            "id",
            "title",
            "description",
            "course_title",
            "open_at",
            "due_at",
            "duration_minutes",
            "max_attempts",
            "status",
            "total_score",
            "item_count",
            "submission",
        )

    def get_submission(self, exam):
        request = self.context.get("request")
        submission = exam.submissions.filter(student=request.user).order_by(
            "-attempt_number"
        ).first()
        if not submission:
            return None
        return {
            "id": submission.pk,
            "status": submission.status,
            "status_label": submission.get_status_display(),
            "deadline_at": submission.deadline_at,
            "total_score": (
                str(submission.total_score)
                if submission.status == Submission.Status.PUBLISHED
                else None
            ),
        }


class SubmissionDetailSerializer(serializers.ModelSerializer):
    items = serializers.SerializerMethodField()
    score = serializers.SerializerMethodField()
    feedback = serializers.SerializerMethodField()

    class Meta:
        model = Submission
        fields = (
            "id",
            "status",
            "status_label",
            "attempt_number",
            "started_at",
            "deadline_at",
            "submitted_at",
            "auto_submitted",
            "score",
            "feedback",
            "items",
        )

    def get_items(self, submission):
        answers = {
            answer.item_id: answer
            for answer in submission.answers.all()
        }
        items = []
        for item in submission.owner.items.all():
            answer = answers.get(item.pk)
            items.append(
                {
                    "id": item.pk,
                    "question_type": item.question_type,
                    "title": item.title,
                    "stem": item.stem,
                    "options": item.options,
                    "score": str(item.score),
                    "answer": answer.answer_data if answer else None,
                }
            )
        return items

    def get_score(self, submission):
        if submission.status == Submission.Status.PUBLISHED:
            return str(submission.total_score)
        return None

    def get_feedback(self, submission):
        if submission.status == Submission.Status.PUBLISHED:
            return submission.feedback
        return ""


class GradeRecordSerializer(serializers.ModelSerializer):
    course_title = serializers.CharField(source="course.title", read_only=True)
    source_type_label = serializers.CharField(
        source="get_source_type_display",
        read_only=True,
    )

    class Meta:
        model = GradeRecord
        fields = (
            "id",
            "course_id",
            "course_title",
            "source_type",
            "source_type_label",
            "source_id",
            "title",
            "score",
            "max_score",
            "calculation",
            "published_at",
        )


class NotificationSerializer(serializers.ModelSerializer):
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)

    class Meta:
        model = ClientNotification
        fields = (
            "id",
            "kind",
            "kind_label",
            "title",
            "body",
            "action_url",
            "is_read",
            "created_at",
            "read_at",
        )
