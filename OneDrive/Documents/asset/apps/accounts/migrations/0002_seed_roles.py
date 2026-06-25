from django.db import migrations

def seed_roles(apps, schema_editor):
    Role = apps.get_model('accounts', 'Role')
    roles = [
        ("SUPER_ADMIN", "Super Admin", "Unrestricted system access", True),
        ("ORG_ADMIN", "Organization Admin", "Manages the organization settings", True),
        ("ASSET_MANAGER", "Asset Manager", "Creates/modifies assets and assignments", True),
        ("MANAGEMENT", "Management", "Read-only analytics and reports", True),
        ("EMPLOYEE", "Employee", "View own asset assignments only", True),
    ]
    for code, name, desc, sys_role in roles:
        Role.objects.get_or_create(
            code=code,
            defaults={
                'name': name,
                'description': desc,
                'is_system_role': sys_role
            }
        )

def unseed_roles(apps, schema_editor):
    Role = apps.get_model('accounts', 'Role')
    Role.objects.filter(is_system_role=True).delete()

class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(seed_roles, unseed_roles),
    ]
