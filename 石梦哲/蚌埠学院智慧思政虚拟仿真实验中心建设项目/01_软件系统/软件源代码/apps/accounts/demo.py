"""User identities seeded by the local showcase launcher."""

DEMO_ACCOUNTS = (
    ("浏览器管理员", "admin", "平台管理员", "演示平台管理员"),
    ("浏览器教师", "teacher", "教师", "演示课程教师"),
    ("浏览器编辑", "editor", "内容编辑", "演示内容编辑"),
    ("浏览器学生", "student", "学生", "演示学生"),
    ("浏览器学生二", "student", "学生（二）", "演示学生二"),
)

SHOWCASE_PROFILES = ("showcase", "final-review")
SHOWCASE_DATABASE = "showcase-browser.sqlite3"
SHOWCASE_HEADER = "X-SmartEdu-Showcase"
SHOWCASE_BUILD_HEADER = "X-SmartEdu-Showcase-Build"
SHOWCASE_BUILD = "software-freeze-20261204"
