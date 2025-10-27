from django.contrib import admin

from nbxsync.models.zabbixsla import ZabbixSLA, ZabbixService


@admin.register(ZabbixService)
class ZabbixServiceAdmin(admin.ModelAdmin):
    list_display = ('name', 'serviceid', 'zabbixserver', 'site_name', 'algorithm', 'created')
    list_filter = ('zabbixserver', 'algorithm', 'created')
    search_fields = ('name', 'serviceid', 'site_name', 'description')
    ordering = ('-created',)
    readonly_fields = ('serviceid', 'created', 'last_updated')
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'serviceid', 'zabbixserver', 'description')
        }),
        ('Configuration', {
            'fields': ('algorithm', 'sortorder')
        }),
        ('NetBox Integration', {
            'fields': ('site_name',)
        }),
        ('Sync Information', {
            'fields': ('created', 'last_updated'),
            'classes': ('collapse',)
        }),
    )


@admin.register(ZabbixSLA)
class ZabbixSLAAdmin(admin.ModelAdmin):
    list_display = ('name', 'slaid', 'zabbixserver', 'period', 'slo_threshold', 'status', 'site_name', 'created')
    list_filter = ('zabbixserver', 'period', 'status', 'timezone', 'created')
    search_fields = ('name', 'slaid', 'site_name', 'sla_tag', 'object_name')
    ordering = ('-created',)
    readonly_fields = ('slaid', 'created', 'last_updated')
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'slaid', 'zabbixserver', 'status')
        }),
        ('SLA Configuration', {
            'fields': ('slo_threshold', 'period', 'timezone', 'effective_date')
        }),
        ('Schedule', {
            'fields': ('period_from', 'period_to'),
            'classes': ('collapse',)
        }),
        ('Service Tags', {
            'fields': ('service_tag_name', 'service_tag_value'),
            'classes': ('collapse',)
        }),
        ('NetBox Integration', {
            'fields': ('site_name', 'sla_tag', 'object_name')
        }),
        ('Sync Information', {
            'fields': ('created', 'last_updated'),
            'classes': ('collapse',)
        }),
    )
    
    def get_period_display(self, obj):
        return obj.get_period_display()
    get_period_display.short_description = 'Period'
    
    def slo_percentage(self, obj):
        return obj.slo_percentage
    slo_percentage.short_description = 'SLO %'