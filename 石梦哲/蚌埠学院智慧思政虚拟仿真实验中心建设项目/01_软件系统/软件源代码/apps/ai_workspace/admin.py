from django.contrib import admin

from .models import Agent, AgentAuditLog, Conversation, GeneratedDraft, Invocation, Message


@admin.register(Agent)
class AgentAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "active", "updated_at")
    list_filter = ("active",)
    search_fields = ("name", "owner__username")


class MessageInline(admin.TabularInline):
    model = Message
    extra = 0
    readonly_fields = ("role", "text", "created_at")


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("title", "owner", "provider", "updated_at")
    list_filter = ("provider",)
    search_fields = ("title", "agent_name", "owner__username")
    inlines = (MessageInline,)


@admin.register(GeneratedDraft)
class GeneratedDraftAdmin(admin.ModelAdmin):
    list_display = ("title", "owner", "status", "reviewed_by", "updated_at")
    list_filter = ("status",)
    search_fields = ("title", "content", "owner__username")


admin.site.register(Invocation)
admin.site.register(AgentAuditLog)
