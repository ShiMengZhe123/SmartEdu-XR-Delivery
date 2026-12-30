from django.db import migrations


def register_guide(apps, schema_editor):
    asset = apps.get_model("xr", "SceneAsset")
    prefix = "delivery/3d/SE-DIGITAL-HUMAN-001"
    asset.objects.using(schema_editor.connection.alias).get_or_create(
        slug="smartedu-classroom-guide",
        defaults={
            "name": "原创数字人讲解员",
            "description": "在自建场景中拖入角色，并为不同讲解点绑定资料。",
            "license": "项目原创技术角色，正式发布前需完成授权复核。",
            "source_fbx": f"{prefix}/fbx/SE-DIGITAL-HUMAN-001-Full.fbx",
            "runtime_glb": f"{prefix}/glb/SE-DIGITAL-HUMAN-001-Full.glb",
            "animation_clips": [
                {
                    "id": "guide-talk", "title": "讲解手势",
                    "asset_id": "classroom-guide", "asset_title": "原创数字人讲解员",
                    "take_frames": [100, 141, 24], "loop": False,
                },
            ],
            "hotspots": [
                {
                    "label": "讲解点", "position": [0, 1.45, -0.45],
                    "content": "", "animation_id": "guide-talk", "animation_trigger": "play",
                },
            ],
        },
    )


class Migration(migrations.Migration):
    dependencies = [("xr", "0011_scenepracticereceipt")]
    operations = [migrations.RunPython(register_guide, migrations.RunPython.noop)]
