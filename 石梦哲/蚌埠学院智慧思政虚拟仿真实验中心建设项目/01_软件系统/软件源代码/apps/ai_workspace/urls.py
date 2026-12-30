from django.urls import path
from . import scene_study, views
app_name="ai_workspace"
urlpatterns=[
    path("ai/scenes/<slug:slug>/answer/", scene_study.answer, name="scene_answer"),
    path("ai/scenes/<slug:slug>/knowledge/", scene_study.knowledge, name="scene_knowledge"),
    path("ai/scenes/<slug:slug>/voice/", scene_study.voice, name="scene_voice"),
    path("ai/",views.home,name="home"),
    path("ai/digital-human/", views.digital_human, name="digital_human"),
    path(
        "ai/digital-human/runtime/",
        views.digital_human_runtime,
        name="digital_human_runtime",
    ),
    path("ai/agents/new/",views.create_agent,name="create_agent"),
    path("ai/conversations/new/",views.create_conversation,name="create_conversation"),
    path(
        "ai/conversations/<int:pk>/provider/",
        views.change_provider,
        name="change_provider",
    ),
    path("ai/conversations/<int:pk>/send/",views.send,name="send"),
    path("ai/conversations/<int:pk>/manage/", views.manage_conversation, name="manage_conversation"),
    path("ai/invocations/<int:pk>/stop/", views.stop, name="stop"),
    path("ai/models/new/", views.save_connection, name="save_connection"),
    path("ai/models/<int:pk>/save/", views.save_connection, name="edit_connection"),
    path("ai/models/<int:pk>/manage/", views.manage_connection, name="manage_connection"),
    path("ai/drafts/<int:pk>/submit/",views.submit_draft,name="submit_draft"),
    path("ai/drafts/<int:pk>/review/",views.review_draft,name="review_draft"),
]
