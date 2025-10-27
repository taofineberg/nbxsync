"""
SLA synchronization utilities for Zabbix SLA services and reports.
"""

import time
from typing import Dict, List, Optional

from .syncbase import ZabbixSyncBase
from nbxsync.models.zabbixsla import ZabbixSLA, ZabbixService


class SLASync(ZabbixSyncBase):
    """Synchronization class for Zabbix SLA reports"""
    
    id_field = 'slaid'
    sot_key = 'sla'

    def api_object(self):
        return self.api.sla

    def get_name_value(self):
        return self.obj.name

    def get_create_params(self) -> dict:
        """Get parameters for creating a new SLA report"""
        return {
            'name': self.obj.name,
            'slo': str(self.obj.slo_threshold),
            'period': self.obj.period,
            'timezone': self.obj.timezone,
            'effective_date': self.obj.effective_date or int(time.time()),
            'status': 1 if self.obj.status else 0,
            'schedule': [
                {
                    'period_from': self.obj.period_from,
                    'period_to': self.obj.period_to
                }
            ],
            'service_tags': [
                {
                    'tag': self.obj.service_tag_name,
                    'value': self.obj.service_tag_value
                }
            ]
        }

    def get_update_params(self, **kwargs) -> dict:
        """Get parameters for updating an existing SLA report"""
        params = self.get_create_params()
        params['slaid'] = self.obj.slaid
        return params

    def result_key(self) -> str:
        return 'slaids'

    def sync_from_zabbix(self, data: dict) -> None:
        """Sync SLA data from Zabbix to local model"""
        self.obj.name = data.get('name', self.obj.name)
        self.obj.slo_threshold = float(data.get('slo', self.obj.slo_threshold))
        self.obj.period = int(data.get('period', self.obj.period))
        self.obj.timezone = data.get('timezone', self.obj.timezone)
        self.obj.effective_date = int(data.get('effective_date', self.obj.effective_date))
        self.obj.status = bool(int(data.get('status', 1)))
        
        # Update schedule if present
        if 'schedule' in data and data['schedule']:
            schedule = data['schedule'][0]  # Take first schedule entry
            self.obj.period_from = int(schedule.get('period_from', self.obj.period_from))
            self.obj.period_to = int(schedule.get('period_to', self.obj.period_to))
        
        # Update service tags if present
        if 'service_tags' in data and data['service_tags']:
            service_tag = data['service_tags'][0]  # Take first tag
            self.obj.service_tag_name = service_tag.get('tag', self.obj.service_tag_name)
            self.obj.service_tag_value = service_tag.get('value', self.obj.service_tag_value)
        
        self.obj.save()
        self.obj.update_sync_info(success=True, message='Synced from Zabbix')


class ServiceSync(ZabbixSyncBase):
    """Synchronization class for Zabbix Services"""
    
    id_field = 'serviceid'
    sot_key = 'service'

    def api_object(self):
        return self.api.service

    def get_name_value(self):
        return self.obj.name

    def get_create_params(self) -> dict:
        """Get parameters for creating a new Zabbix service"""
        return {
            'name': self.obj.name,
            'algorithm': self.obj.algorithm,
            'sortorder': self.obj.sortorder
        }

    def get_update_params(self, **kwargs) -> dict:
        """Get parameters for updating an existing Zabbix service"""
        params = self.get_create_params()
        params['serviceid'] = self.obj.serviceid
        return params

    def result_key(self) -> str:
        return 'serviceids'

    def sync_from_zabbix(self, data: dict) -> None:
        """Sync service data from Zabbix to local model"""
        self.obj.name = data.get('name', self.obj.name)
        self.obj.algorithm = int(data.get('algorithm', self.obj.algorithm))
        self.obj.sortorder = int(data.get('sortorder', self.obj.sortorder))
        self.obj.description = data.get('description', self.obj.description)
        
        self.obj.save()
        self.obj.update_sync_info(success=True, message='Synced from Zabbix')


class SLAServiceManager:
    """Manager class for SLA services and reports operations"""
    
    def __init__(self, zabbix_api, zabbix_server):
        self.api = zabbix_api
        self.zabbix_server = zabbix_server
    
    def get_existing_services(self) -> List[Dict]:
        """Get all existing Zabbix services"""
        try:
            return self.api.service.get(output='extend')
        except Exception as e:
            raise RuntimeError(f"Failed to get Zabbix services: {e}")
    
    def get_existing_slas(self) -> List[Dict]:
        """Get all existing Zabbix SLA reports"""
        try:
            return self.api.sla.get(output='extend')
        except Exception as e:
            raise RuntimeError(f"Failed to get Zabbix SLAs: {e}")
    
    def create_service_for_site(self, site_name: str, algorithm: int = 1, sortorder: int = 0) -> str:
        """Create a new Zabbix service for a site"""
        try:
            # Check if service already exists
            existing_services = self.api.service.get(filter={'name': site_name})
            if existing_services:
                return existing_services[0]['serviceid']
            
            # Create new service
            service_data = {
                'name': site_name,
                'algorithm': algorithm,
                'sortorder': sortorder
            }
            
            result = self.api.service.create(**service_data)
            service_id = result['serviceids'][0]
            
            # Create local ZabbixService record
            ZabbixService.objects.get_or_create(
                name=site_name,
                zabbixserver=self.zabbix_server,
                defaults={
                    'serviceid': service_id,
                    'algorithm': algorithm,
                    'sortorder': sortorder,
                    'site_name': site_name
                }
            )
            
            return service_id
            
        except Exception as e:
            raise RuntimeError(f"Failed to create service for site {site_name}: {e}")
    
    def create_sla_report(self, name: str, slo_threshold: str, period: int, 
                         timezone: str, site_name: str, sla_tag: str, 
                         object_name: str) -> str:
        """Create a new SLA report"""
        try:
            # Check if SLA already exists
            existing_slas = self.api.sla.get(filter={'name': name})
            if existing_slas:
                return existing_slas[0]['slaid']
            
            sla_data = {
                'name': name,
                'slo': slo_threshold,
                'period': period,
                'timezone': timezone,
                'effective_date': int(time.time()),
                'status': 1,
                'schedule': [
                    {
                        'period_from': 0,
                        'period_to': 601200
                    }
                ],
                'service_tags': [
                    {
                        'tag': 'SLA-Report',
                        'value': f"{site_name}-{sla_tag}"
                    }
                ]
            }
            
            result = self.api.sla.create(sla_data)
            sla_id = result['slaids'][0]
            
            # Create local ZabbixSLA record
            ZabbixSLA.objects.get_or_create(
                name=name,
                zabbixserver=self.zabbix_server,
                defaults={
                    'slaid': sla_id,
                    'slo_threshold': float(slo_threshold),
                    'period': period,
                    'timezone': timezone,
                    'effective_date': int(time.time()),
                    'status': True,
                    'period_from': 0,
                    'period_to': 601200,
                    'service_tag_name': 'SLA-Report',
                    'service_tag_value': f"{site_name}-{sla_tag}",
                    'site_name': site_name,
                    'sla_tag': sla_tag,
                    'object_name': object_name
                }
            )
            
            return sla_id
            
        except Exception as e:
            raise RuntimeError(f"Failed to create SLA report {name}: {e}")
    
    def sync_all_services(self):
        """Sync all local services with Zabbix"""
        for service in ZabbixService.objects.filter(zabbixserver=self.zabbix_server):
            try:
                sync = ServiceSync(service, self.api, {})
                sync.sync_to_zabbix()
            except Exception as e:
                service.update_sync_info(success=False, message=str(e))
    
    def sync_all_slas(self):
        """Sync all local SLA reports with Zabbix"""
        for sla in ZabbixSLA.objects.filter(zabbixserver=self.zabbix_server):
            try:
                sync = SLASync(sla, self.api, {})
                sync.sync_to_zabbix()
            except Exception as e:
                sla.update_sync_info(success=False, message=str(e))