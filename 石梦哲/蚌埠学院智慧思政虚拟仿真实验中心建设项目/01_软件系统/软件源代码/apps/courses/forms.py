import csv
import io
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from django import forms
from django.core.exceptions import ValidationError

from apps.accounts.models import User
from apps.resources.validation import validate_course_cover

from .models import Course, CourseChapter, TeachingClass, TeachingOrganization


class TeachingClassForm(forms.ModelForm):
    co_teachers = forms.ModelMultipleChoiceField(
        label="协作教师",
        required=False,
        queryset=User.objects.none(),
        widget=forms.SelectMultiple(attrs={"class": "form-input", "size": "4"}),
    )

    class Meta:
        model = TeachingClass
        fields = (
            "name",
            "code",
            "organization",
            "description",
            "is_active",
            "co_teachers",
        )
        labels = {
            "name": "班级名称",
            "code": "班级编码",
            "organization": "教学组织",
            "description": "班级说明",
            "is_active": "班级启用",
        }
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-input"}),
            "code": forms.TextInput(attrs={"class": "form-input"}),
            "organization": forms.Select(attrs={"class": "form-input"}),
            "description": forms.Textarea(attrs={"class": "form-input", "rows": "4"}),
        }

    def __init__(self, *args, teacher=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.teacher = teacher
        self.fields["organization"].queryset = TeachingOrganization.objects.all()
        eligible = User.objects.filter(
            role=User.Role.TEACHER,
            is_active=True,
        ).order_by("display_name", "username")
        if teacher and teacher.pk:
            eligible = eligible.exclude(pk=teacher.pk)
        self.fields["co_teachers"].queryset = eligible

    def clean_code(self):
        code = self.cleaned_data["code"].strip()
        queryset = TeachingClass.objects.filter(code__iexact=code)
        if self.instance.pk:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise forms.ValidationError("该班级编码已存在。")
        return code


class StudentImportForm(forms.Form):
    csv_file = forms.FileField(
        label="学生名单 CSV 或 Excel",
        widget=forms.ClearableFileInput(
            attrs={"class": "form-input", "accept": ".csv,.xlsx,text/csv"}
        ),
    )

    def clean_csv_file(self):
        uploaded = self.cleaned_data["csv_file"]
        if uploaded.size > 256 * 1024:
            raise forms.ValidationError("名单文件不能超过 256 KB。")
        kind = Path(uploaded.name).suffix.lower()
        try:
            if kind == ".csv":
                content = uploaded.read().decode("utf-8-sig")
                reader = csv.DictReader(io.StringIO(content))
                if not reader.fieldnames or "username" not in reader.fieldnames:
                    raise forms.ValidationError("CSV 必须包含 username 表头。")
                rows = [row.get("username") for row in reader]
            elif kind == ".xlsx":
                rows = self._excel_rows(uploaded)
            else:
                raise forms.ValidationError("请选择 CSV 或 XLSX 文件。")
        except UnicodeDecodeError as exc:
            raise forms.ValidationError("CSV 必须使用 UTF-8 编码。") from exc
        finally:
            uploaded.seek(0)
        if not rows:
            raise forms.ValidationError("名单中没有学生数据。")
        if len(rows) > 500:
            raise forms.ValidationError("单次最多导入 500 名学生。")

        usernames = []
        seen = set()
        invalid_rows = []
        for line_number, row in enumerate(rows, start=2):
            username = str(row or "").strip()
            if not username:
                invalid_rows.append(f"第 {line_number} 行账号为空")
                continue
            if username in seen:
                invalid_rows.append(f"第 {line_number} 行账号重复：{username}")
                continue
            seen.add(username)
            usernames.append(username)
        if invalid_rows:
            raise forms.ValidationError("；".join(invalid_rows[:8]))
        self.usernames = usernames
        return uploaded

    @staticmethod
    def _excel_rows(uploaded):
        from openpyxl import load_workbook
        from openpyxl.utils.exceptions import InvalidFileException

        try:
            with ZipFile(uploaded) as archive:
                if sum(file.file_size for file in archive.infolist()) > 8 * 1024 * 1024:
                    raise forms.ValidationError("Excel 展开体积超限。")
            uploaded.seek(0)
            book = load_workbook(uploaded, read_only=True, data_only=False)
        except (BadZipFile, InvalidFileException, OSError, ValueError, KeyError) as exc:
            raise forms.ValidationError("无法读取该 Excel 文件。") from exc
        try:
            rows = book.active.iter_rows(max_row=502, max_col=40)
            headers = [cell.value for cell in next(rows, ())]
            if "username" not in headers:
                raise forms.ValidationError("Excel 第一行必须包含 username 表头。")
            index = headers.index("username")
            values = []
            for line in rows:
                cell = line[index]
                if cell.data_type == "f":
                    raise forms.ValidationError("账号列须为文本或数值，不能使用公式。")
                values.append(cell.value)
            while values and values[-1] is None:
                values.pop()
            return values
        finally:
            book.close()


class TeacherClassWriteMixin:
    def clean(self):
        cleaned = super().clean()
        teacher = getattr(self, "teacher", None)
        if teacher and teacher.role not in {User.Role.TEACHER, User.Role.ADMIN}:
            raise forms.ValidationError("当前账号不能管理班级。")
        return cleaned


class CourseForm(TeacherClassWriteMixin, forms.ModelForm):
    co_teachers = forms.ModelMultipleChoiceField(
        label="协作教师",
        required=False,
        queryset=User.objects.none(),
        widget=forms.SelectMultiple(attrs={"class": "form-input", "size": "4"}),
    )
    classes = forms.ModelMultipleChoiceField(
        label="授权班级",
        required=False,
        queryset=TeachingClass.objects.none(),
        widget=forms.SelectMultiple(attrs={"class": "form-input", "size": "5"}),
    )

    class Meta:
        model = Course
        fields = (
            "title",
            "slug",
            "description",
            "cover",
            "classes",
            "co_teachers",
        )
        labels = {
            "title": "课程名称",
            "slug": "课程标识",
            "description": "课程简介",
            "cover": "课程封面",
        }
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-input"}),
            "slug": forms.TextInput(attrs={"class": "form-input"}),
            "description": forms.Textarea(attrs={"class": "form-input", "rows": "5"}),
            "cover": forms.ClearableFileInput(
                attrs={"class": "form-input", "accept": "image/*"}
            ),
        }

    def __init__(self, *args, teacher=None, accessible_classes=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.teacher = teacher
        self.fields["classes"].queryset = (
            accessible_classes
            if accessible_classes is not None
            else TeachingClass.objects.none()
        )
        eligible_teachers = User.objects.filter(
            role=User.Role.TEACHER,
            is_active=True,
        ).order_by("display_name", "username")
        if teacher and teacher.pk:
            eligible_teachers = eligible_teachers.exclude(pk=teacher.pk)
        self.fields["co_teachers"].queryset = eligible_teachers

    def clean_cover(self):
        cover = self.cleaned_data.get("cover")
        validate_course_cover(cover)
        return cover


class CourseChapterForm(forms.ModelForm):
    parent = forms.ModelChoiceField(
        label="上级章节",
        required=False,
        queryset=CourseChapter.objects.none(),
        empty_label="作为课程一级章节",
        widget=forms.Select(attrs={"class": "form-input"}),
    )

    class Meta:
        model = CourseChapter
        fields = ("title", "parent", "description", "is_visible")
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-input"}),
            "description": forms.Textarea(attrs={"class": "form-input", "rows": "3"}),
        }

    def __init__(self, *args, course=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.course = course
        queryset = CourseChapter.objects.filter(course=course) if course else CourseChapter.objects.none()
        if self.instance.pk:
            queryset = queryset.exclude(pk=self.instance.pk)
        self.fields["parent"].queryset = queryset

    def clean(self):
        cleaned = super().clean()
        parent = cleaned.get("parent")
        if parent and self.course and parent.course_id != self.course.pk:
            self.add_error("parent", "上级章节必须属于同一课程。")
        return cleaned

