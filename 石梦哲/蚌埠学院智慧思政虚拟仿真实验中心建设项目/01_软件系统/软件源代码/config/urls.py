"""Root URL configuration for SmartEdu."""

from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "SmartEdu 管理后台"
admin.site.site_title = "SmartEdu 管理后台"
admin.site.index_title = "工程与内容管理"

handler403 = "apps.accounts.views.permission_denied"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include("apps.api.urls")),
    path("", include("apps.accounts.urls")),
    path("", include("apps.assessments.urls")),
    path("", include("apps.learning.urls")),
    path("", include("apps.courses.urls")),
    path("", include("apps.xr.urls")),
    path("", include("apps.ai_workspace.urls")),
    path("", include("apps.portal.urls")),
]
