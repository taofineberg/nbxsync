from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator

from netbox.models import NetBoxModel

from nbxsync.models import SyncInfoModel, ZabbixServer


__all__ = ('ZabbixSLA', 'ZabbixService')


class ZabbixService(SyncInfoModel, NetBoxModel):
    """Represents a Zabbix Service for SLA monitoring"""
    
    name = models.CharField(max_length=255, help_text="Service name in Zabbix")
    serviceid = models.CharField(max_length=50, blank=True, help_text="Zabbix service ID")
    zabbixserver = models.ForeignKey(ZabbixServer, on_delete=models.CASCADE)
    algorithm = models.IntegerField(
        default=1,
        validators=[MinValueValidator(0), MaxValueValidator(4)],
        help_text="Service algorithm (0=Do not calculate, 1=Problem if at least one child has a problem, etc.)"
    )
    sortorder = models.IntegerField(default=0, help_text="Sort order for service display")
    description = models.TextField(blank=True, help_text="Service description")
    
    # NetBox site relationship
    site_name = models.CharField(max_length=255, blank=True, help_text="Associated NetBox site name")
    
    class Meta:
        ordering = ['name']
        verbose_name = 'Zabbix Service'
        verbose_name_plural = 'Zabbix Services'
        unique_together = [
            ('name', 'zabbixserver'),
            ('serviceid', 'zabbixserver')
        ]

    def __str__(self):
        return f"{self.name} ({self.zabbixserver.name})"


class ZabbixSLA(SyncInfoModel, NetBoxModel):
    """Represents a Zabbix SLA report configuration"""
    
    PERIOD_CHOICES = [
        (0, 'Daily'),
        (1, 'Weekly'),
        (2, 'Monthly'),
        (3, 'Quarterly'),
        (4, 'Annually'),
    ]
    
    name = models.CharField(max_length=255, help_text="SLA report name")
    slaid = models.CharField(max_length=50, blank=True, help_text="Zabbix SLA ID")
    zabbixserver = models.ForeignKey(ZabbixServer, on_delete=models.CASCADE)
    
    # SLA configuration
    slo_threshold = models.DecimalField(
        max_digits=7, 
        decimal_places=4, 
        default=99.9995,
        help_text="Service Level Objective threshold percentage"
    )
    period = models.IntegerField(
        choices=PERIOD_CHOICES,
        default=2,
        help_text="SLA reporting period"
    )
    timezone = models.CharField(
        max_length=50, 
        default='America/New_York',
        help_text="Timezone for SLA calculations"
    )
    effective_date = models.IntegerField(help_text="Unix timestamp when SLA becomes effective")
    status = models.BooleanField(default=True, help_text="SLA status (enabled/disabled)")
    
    # Schedule configuration
    period_from = models.IntegerField(default=0, help_text="Start of reporting period (seconds from week start)")
    period_to = models.IntegerField(default=601200, help_text="End of reporting period (seconds from week start)")
    
    # Service tags for grouping
    service_tag_name = models.CharField(
        max_length=100, 
        default='SLA-Report',
        help_text="Tag name for grouping SLA reports"
    )
    service_tag_value = models.CharField(max_length=255, help_text="Tag value for this SLA report")
    
    # NetBox relationships
    site_name = models.CharField(max_length=255, blank=True, help_text="Associated NetBox site name")
    sla_tag = models.CharField(max_length=100, blank=True, help_text="NetBox SLA tag slug")
    object_name = models.CharField(max_length=255, blank=True, help_text="Associated NetBox object name")
    
    class Meta:
        ordering = ['name']
        verbose_name = 'Zabbix SLA'
        verbose_name_plural = 'Zabbix SLAs'
        unique_together = [
            ('name', 'zabbixserver'),
            ('slaid', 'zabbixserver')
        ]

    def __str__(self):
        return f"{self.name} ({self.get_period_display()}) - {self.zabbixserver.name}"

    @property
    def slo_percentage(self):
        """Return SLO threshold as a percentage string"""
        return f"{self.slo_threshold}%"
    
    def get_schedule_display(self):
        """Return human-readable schedule information"""
        days_from = self.period_from // 86400
        hours_from = (self.period_from % 86400) // 3600
        days_to = self.period_to // 86400
        hours_to = (self.period_to % 86400) // 3600
        
        return f"Day {days_from}, {hours_from:02d}:00 - Day {days_to}, {hours_to:02d}:00"