import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def update_sql_resources(apps, schema_editor):
    Topic = apps.get_model('app1', 'Topic')
    TopicResource = apps.get_model('app1', 'TopicResource')
    topic = Topic.objects.filter(slug='sql-queries-joins-indexing').first()
    if not topic:
        return

    resources = [
        ('PostgreSQL SQL Tutorial', 'Official Tutorial', 'PostgreSQL', '30 min', 'https://www.postgresql.org/docs/current/tutorial.html'),
        ('SQL Tutorial', 'Tutorial', 'W3Schools', '30 min', 'https://www.w3schools.com/sql/'),
        ('SQLBolt Interactive Lessons', 'Interactive Tutorial', 'SQLBolt', '30 min', 'https://sqlbolt.com/'),
    ]
    legacy_resources = list(
        TopicResource.objects.filter(topic=topic, source='Python / Django Docs').order_by('order', 'id')
    )

    for index, resource in enumerate(legacy_resources):
        title, resource_type, source, duration, url = resources[min(index, len(resources) - 1)]
        resource.title = title
        resource.resource_type = resource_type
        resource.source = source
        resource.duration_label = duration
        resource.url = url
        resource.order = index + 1
        resource.save()

    for index, (title, resource_type, source, duration, url) in enumerate(resources):
        if not TopicResource.objects.filter(topic=topic, title=title).exists():
            TopicResource.objects.create(
                topic=topic,
                title=title,
                resource_type=resource_type,
                source=source,
                duration_label=duration,
                url=url,
                order=index + 1,
            )


class Migration(migrations.Migration):

    dependencies = [
        ('app1', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='userprofile',
            name='branch',
            field=models.CharField(blank=True, max_length=160),
        ),
        migrations.AddField(
            model_name='userprofile',
            name='interests',
            field=models.TextField(blank=True),
        ),
        migrations.AddField(
            model_name='userprofile',
            name='email_notifications',
            field=models.BooleanField(default=True),
        ),
        migrations.AlterField(
            model_name='jobapplication',
            name='candidate',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='job_applications',
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.RunPython(update_sql_resources, migrations.RunPython.noop),
    ]
