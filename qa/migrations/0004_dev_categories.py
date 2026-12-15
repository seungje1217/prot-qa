from django.db import migrations

DEV = [("Android", "#16a34a"), ("Web", "#2563eb"), ("iOS", "#475569")]


def forwards(apps, schema_editor):
    Project, Category = apps.get_model("qa", "Project"), apps.get_model("qa", "Category")
    for p in Project.objects.all():
        for name, color in DEV:
            # 이미 만든 같은 이름 카테고리는 개발 전용으로 바꾸고, 없으면 만든다
            found = Category.objects.filter(project=p, name=name).update(part="dev", active=True)
            if not found:
                Category.objects.create(project=p, name=name, color=color, part="dev")


class Migration(migrations.Migration):
    dependencies = [("qa", "0003_part")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
