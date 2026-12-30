from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("accounts/login/", views.login_view, name="login"),
    path("accounts/logout/", views.logout_view, name="logout"),
    path(
        "accounts/password-change/",
        views.password_change_view,
        name="password_change",
    ),
    path("accounts/profile/", views.profile_view, name="profile"),
    path("accounts/notifications/", views.notification_inbox, name="notifications"),
    path(
        "accounts/notifications/<int:pk>/read/",
        views.notification_mark_read,
        name="notification_mark_read",
    ),
    path(
        "accounts/notifications/read-all/",
        views.notification_mark_all_read,
        name="notification_mark_all_read",
    ),
    path("accounts/workspace/", views.workspace_redirect, name="workspace"),
    path("accounts/inactive/", views.account_disabled, name="inactive"),
    path("editor/", views.editor_workspace, name="editor_workspace"),
    path("learning/", views.student_workspace, name="student_workspace"),
    path("manage/", views.admin_workspace, name="admin_workspace"),
    path("manage/accounts/", views.account_list, name="account_list"),
    path("manage/accounts/new/", views.account_create, name="account_create"),
    path(
        "manage/accounts/<int:pk>/edit/",
        views.account_edit,
        name="account_edit",
    ),
    path(
        "manage/accounts/<int:pk>/toggle-active/",
        views.account_toggle_active,
        name="account_toggle_active",
    ),
    path(
        "manage/accounts/<int:pk>/password/",
        views.account_password_reset,
        name="account_password_reset",
    ),
    path("manage/audit/", views.audit_log, name="audit_log"),
]
