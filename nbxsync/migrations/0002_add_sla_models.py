# Generated migration for ZabbixSLA and ZabbixService models

from django.db import migrations, models
import django.db.models.deletion
import django.core.validators


class Migration(migrations.Migration):

    dependencies = [
        ('nbxsync', '0001_initial'),  # Adjust based on your latest migration
    ]

    operations = [
        migrations.CreateModel(
            name='ZabbixService',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('created', models.DateTimeField(auto_now_add=True, null=True)),
                ('last_updated', models.DateTimeField(auto_now=True, null=True)),
                ('custom_field_data', models.JSONField(blank=True, default=dict)),
                ('tags', models.ManyToManyField(blank=True, related_name='%(app_label)s_%(class)s_related', to='extras.tag')),
                ('name', models.CharField(help_text='Service name in Zabbix', max_length=255)),
                ('serviceid', models.CharField(blank=True, help_text='Zabbix service ID', max_length=50)),
                ('algorithm', models.IntegerField(
                    default=1,
                    help_text='Service algorithm (0=Do not calculate, 1=Problem if at least one child has a problem, etc.)',
                    validators=[django.core.validators.MinValueValidator(0), django.core.validators.MaxValueValidator(4)]
                )),
                ('sortorder', models.IntegerField(default=0, help_text='Sort order for service display')),
                ('description', models.TextField(blank=True, help_text='Service description')),
                ('site_name', models.CharField(blank=True, help_text='Associated NetBox site name', max_length=255)),
                ('zabbixserver', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='nbxsync.zabbixserver')),
            ],
            options={
                'verbose_name': 'Zabbix Service',
                'verbose_name_plural': 'Zabbix Services',
                'ordering': ['-created'],
            },
        ),
        migrations.CreateModel(
            name='ZabbixSLA',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('created', models.DateTimeField(auto_now_add=True, null=True)),
                ('last_updated', models.DateTimeField(auto_now=True, null=True)),
                ('custom_field_data', models.JSONField(blank=True, default=dict)),
                ('tags', models.ManyToManyField(blank=True, related_name='%(app_label)s_%(class)s_related', to='extras.tag')),
                ('name', models.CharField(help_text='SLA report name', max_length=255)),
                ('slaid', models.CharField(blank=True, help_text='Zabbix SLA ID', max_length=50)),
                ('slo_threshold', models.DecimalField(
                    decimal_places=4,
                    default=99.9995,
                    help_text='Service Level Objective threshold percentage',
                    max_digits=7
                )),
                ('period', models.IntegerField(
                    choices=[(0, 'Daily'), (1, 'Weekly'), (2, 'Monthly'), (3, 'Quarterly'), (4, 'Annually')],
                    default=2,
                    help_text='SLA reporting period'
                )),
                ('timezone', models.CharField(
                    default='America/New_York',
                    help_text='Timezone for SLA calculations',
                    max_length=50
                )),
                ('effective_date', models.IntegerField(help_text='Unix timestamp when SLA becomes effective')),
                ('status', models.BooleanField(default=True, help_text='SLA status (enabled/disabled)')),
                ('period_from', models.IntegerField(
                    default=0,
                    help_text='Start of reporting period (seconds from week start)'
                )),
                ('period_to', models.IntegerField(
                    default=601200,
                    help_text='End of reporting period (seconds from week start)'
                )),
                ('service_tag_name', models.CharField(
                    default='SLA-Report',
                    help_text='Tag name for grouping SLA reports',
                    max_length=100
                )),
                ('service_tag_value', models.CharField(
                    help_text='Tag value for this SLA report',
                    max_length=255
                )),
                ('site_name', models.CharField(
                    blank=True,
                    help_text='Associated NetBox site name',
                    max_length=255
                )),
                ('sla_tag', models.CharField(
                    blank=True,
                    help_text='NetBox SLA tag slug',
                    max_length=100
                )),
                ('object_name', models.CharField(
                    blank=True,
                    help_text='Associated NetBox object name',
                    max_length=255
                )),
                ('zabbixserver', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='nbxsync.zabbixserver')),
            ],
            options={
                'verbose_name': 'Zabbix SLA',
                'verbose_name_plural': 'Zabbix SLAs',
                'ordering': ['-created'],
            },
        ),
        migrations.AddConstraint(
            model_name='zabbixservice',
            constraint=models.UniqueConstraint(
                fields=('name', 'zabbixserver'),
                name='nbxsync_zabbixservice_unique__name_zabbixserver'
            ),
        ),
        migrations.AddConstraint(
            model_name='zabbixservice',
            constraint=models.UniqueConstraint(
                fields=('serviceid', 'zabbixserver'),
                name='nbxsync_zabbixservice_unique__serviceid_zabbixserver'
            ),
        ),
        migrations.AddConstraint(
            model_name='zabbixsla',
            constraint=models.UniqueConstraint(
                fields=('name', 'zabbixserver'),
                name='nbxsync_zabbixsla_unique__name_zabbixserver'
            ),
        ),
        migrations.AddConstraint(
            model_name='zabbixsla',
            constraint=models.UniqueConstraint(
                fields=('slaid', 'zabbixserver'),
                name='nbxsync_zabbixsla_unique__slaid_zabbixserver'
            ),
        ),
    ]