from django.db import migrations


def move_unconfigured_conversations_to_local(apps, schema_editor):
    Conversation = apps.get_model("ai_workspace", "Conversation")
    Conversation.objects.using(schema_editor.connection.alias).filter(
        connection__isnull=True,
        provider__in=("doubao", "wenxin", "qwen"),
    ).update(provider="local", local_model="")


class Migration(migrations.Migration):
    dependencies = [
        ("ai_workspace", "0003_conversation_hotspot_id_conversation_local_model_and_more"),
    ]
    operations = [
        migrations.RunPython(move_unconfigured_conversations_to_local, migrations.RunPython.noop),
    ]
