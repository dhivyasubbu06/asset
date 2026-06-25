from django.db import migrations


def seed_categories(apps, schema_editor):
    Category = apps.get_model('assets', 'Category')
    categories = [
        ('Laptop', 'Portable personal computers', 33.33, 3),
        ('Desktop', 'Stationary workstation computers', 25.00, 4),
        ('Monitor', 'Display monitors and screens', 20.00, 5),
        ('Printer', 'Paper document printers and scanners', 20.00, 5),
        ('Server', 'Rack-mounted or tower servers', 20.00, 5),
        ('Networking Device', 'Switches, routers, firewalls, and APs', 20.00, 5),
        ('Furniture', 'Office desks, chairs, cabinets, and tables', 14.28, 7),
        ('Vehicle', 'Company transportation, cars, and vans', 10.00, 10),
        ('Software License', 'Operating systems, productivity suits, and SaaS', 50.00, 2),
    ]
    for name, desc, rate, life in categories:
        Category.objects.get_or_create(
            name=name,
            defaults={
                'description': desc,
                'depreciation_rate_annual': rate,
                'useful_life_years': life,
            }
        )


def clear_categories(apps, schema_editor):
    Category = apps.get_model('assets', 'Category')
    Category.objects.filter(
        name__in=[
            'Laptop', 'Desktop', 'Monitor', 'Printer', 'Server',
            'Networking Device', 'Furniture', 'Vehicle', 'Software License'
        ]
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('assets', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(seed_categories, clear_categories),
    ]
