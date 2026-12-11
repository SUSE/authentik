from django.db import migrations


class Migration(migrations.Migration):
    # concurrently requires no-transaction
    atomic = False

    dependencies = [
        ("authentik_suse_api", "0002_unique_community"),
    ]

    operations = [
        migrations.RunSQL(
            sql="""
                CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_suse_events_context_username ON authentik_events_event ((context -> 'username'));
                """
        ),
        migrations.RunSQL(
            sql="""
                CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_suse_events_user_username ON authentik_events_event (("user" -> 'username'));
                """
        ),
        migrations.RunSQL(
            sql="""
                CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_suse_core_users_username ON authentik_core_user ((attributes -> 'employeeNumber'::text));
                """
        ),
    ]
