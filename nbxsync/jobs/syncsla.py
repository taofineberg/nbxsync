"""
Background job for SLA synchronization between NetBox and Zabbix.
This job can be scheduled or triggered manually from the NetBox UI.
"""

import logging
from typing import Dict, List, Optional

from django.contrib.contenttypes.models import ContentType
from django.utils import timezone

from dcim.models import Device, Site
from extras.models import Tag
from virtualization.models import VirtualMachine

from nbxsync.models import ZabbixServer, ZabbixServerAssignment
from nbxsync.models.zabbixsla import ZabbixSLA, ZabbixService
from nbxsync.utils.zabbixconnection import ZabbixConnection
from nbxsync.utils.sync.slasync import SLAServiceManager


__all__ = ('SyncSLAJob',)


class SyncSLAJob:
    """Job class for synchronizing SLA services and reports"""
    
    def __init__(self, **kwargs):
        self.logger = logging.getLogger(__name__)
        self.zabbix_server = kwargs.get('zabbix_server')
        self.sla_tag_prefix = kwargs.get('sla_tag_prefix', 'sla-')
        self.site_filter = kwargs.get('site_filter')
        self.dry_run = kwargs.get('dry_run', False)
        self.timezone = kwargs.get('timezone', 'America/New_York')
        self.slo_threshold = kwargs.get('slo_threshold', '99.9995')
        
    def run(self):
        """Main job execution method"""
        try:
            # Get Zabbix servers to process
            if self.zabbix_server:
                zabbix_servers = [self.zabbix_server]
            else:
                zabbix_servers = list(ZabbixServer.objects.all())
            
            if not zabbix_servers:
                self.logger.error("No Zabbix servers configured")
                return {'status': 'error', 'message': 'No Zabbix servers configured'}
            
            results = []
            for zabbix_server in zabbix_servers:
                result = self.process_zabbix_server(zabbix_server)
                results.append(result)
            
            return {
                'status': 'success',
                'message': f'Processed {len(zabbix_servers)} Zabbix servers',
                'results': results
            }
            
        except Exception as e:
            self.logger.error(f"SLA sync job failed: {e}")
            return {'status': 'error', 'message': str(e)}
    
    def process_zabbix_server(self, zabbix_server: ZabbixServer) -> Dict:
        """Process SLA sync for a specific Zabbix server"""
        self.logger.info(f"Processing SLA sync for Zabbix server: {zabbix_server.name}")
        
        try:
            with ZabbixConnection(zabbix_server) as zapi:
                manager = SLAServiceManager(zapi, zabbix_server)
                
                # Get existing services and sites
                existing_services = manager.get_existing_services()
                sites = self.get_netbox_sites()
                site_service_map = self.map_sites_to_services(existing_services, sites)
                
                # Get SLA tags
                sla_tags = self.get_sla_tags()
                
                if not sla_tags:
                    return {
                        'server': zabbix_server.name,
                        'status': 'warning',
                        'message': f'No SLA tags found with prefix "{self.sla_tag_prefix}"'
                    }
                
                processed_objects = 0
                created_services = 0
                created_slas = 0
                
                # Process each SLA tag
                for sla_tag in sla_tags:
                    self.logger.info(f"Processing SLA tag: {sla_tag.name}")
                    objects_with_tag = self.get_objects_with_tag(sla_tag)
                    
                    for obj_data in objects_with_tag:
                        try:
                            # Check if Zabbix host exists
                            if not self.zabbix_host_exists(zapi, obj_data['name']):
                                self.logger.warning(f"Skipping {obj_data['name']}: not found in Zabbix")
                                continue
                            
                            site_name = obj_data['site']['name']
                            
                            # Create service if needed
                            if site_name not in site_service_map:
                                if not self.dry_run:
                                    service_id = manager.create_service_for_site(site_name)
                                    site_service_map[site_name] = service_id
                                    created_services += 1
                                    self.logger.info(f"Created service for site: {site_name}")
                                else:
                                    self.logger.info(f"[DRY RUN] Would create service for site: {site_name}")
                            
                            # Create SLA reports
                            if not self.dry_run:
                                sla_count = self.create_sla_reports(manager, obj_data, sla_tag.slug)
                                created_slas += sla_count
                                self.logger.info(f"Created {sla_count} SLA reports for {obj_data['name']}")
                            else:
                                self.logger.info(f"[DRY RUN] Would create SLA reports for {obj_data['name']}")
                            
                            processed_objects += 1
                            
                        except Exception as e:
                            self.logger.error(f"Error processing {obj_data['name']}: {e}")
                            continue
                
                return {
                    'server': zabbix_server.name,
                    'status': 'success',
                    'processed_objects': processed_objects,
                    'created_services': created_services,
                    'created_slas': created_slas,
                    'dry_run': self.dry_run
                }
                
        except Exception as e:
            self.logger.error(f"Error processing Zabbix server {zabbix_server.name}: {e}")
            return {
                'server': zabbix_server.name,
                'status': 'error',
                'message': str(e)
            }
    
    def get_netbox_sites(self) -> List[Site]:
        """Get NetBox sites"""
        queryset = Site.objects.all()
        if self.site_filter:
            queryset = queryset.filter(name=self.site_filter)
        return list(queryset)
    
    def map_sites_to_services(self, services: List[Dict], sites: List[Site]) -> Dict[str, str]:
        """Map NetBox sites to Zabbix service IDs"""
        site_service_map = {}
        for service in services:
            for site in sites:
                if site.name == service['name']:
                    site_service_map[site.name] = service['serviceid']
        return site_service_map
    
    def get_sla_tags(self) -> List[Tag]:
        """Get SLA tags from NetBox"""
        return list(Tag.objects.filter(slug__startswith=self.sla_tag_prefix))
    
    def get_objects_with_tag(self, tag: Tag) -> List[Dict]:
        """Get devices and VMs with specific SLA tag"""
        devices = list(Device.objects.filter(tags=tag))
        vms = list(VirtualMachine.objects.filter(tags=tag))
        
        all_objects = []
        
        for device in devices:
            all_objects.append({
                'name': device.name,
                'site': {'name': device.site.name if device.site else 'Unknown'},
                'object_type': 'device',
                'object': device
            })
            
        for vm in vms:
            site_name = 'Unknown'
            if vm.cluster and vm.cluster.site:
                site_name = vm.cluster.site.name
            elif hasattr(vm, 'site') and vm.site:
                site_name = vm.site.name
                
            all_objects.append({
                'name': vm.name,
                'site': {'name': site_name},
                'object_type': 'virtualmachine',
                'object': vm
            })
        
        return all_objects
    
    def zabbix_host_exists(self, zapi, hostname: str) -> bool:
        """Check if host exists in Zabbix"""
        try:
            hosts = zapi.host.get(filter={'host': hostname})
            return len(hosts) > 0
        except Exception as e:
            self.logger.error(f"Error checking Zabbix host {hostname}: {e}")
            return False
    
    def create_sla_reports(self, manager: SLAServiceManager, obj_data: Dict, sla_tag: str) -> int:
        """Create SLA reports for different periods"""
        site_name = obj_data['site']['name']
        period_mapping = {
            0: "daily",
            1: "weekly", 
            2: "monthly",
            3: "quarterly",
            4: "annually"
        }
        
        created_count = 0
        
        for period_id, period_text in period_mapping.items():
            try:
                report_name = f"{site_name}-{sla_tag}-{period_text}"
                
                sla_id = manager.create_sla_report(
                    name=report_name,
                    slo_threshold=self.slo_threshold,
                    period=period_id,
                    timezone=self.timezone,
                    site_name=site_name,
                    sla_tag=sla_tag,
                    object_name=obj_data['name']
                )
                
                if sla_id:
                    created_count += 1
                    self.logger.info(f"Created SLA report: {report_name}")
                    
            except Exception as e:
                self.logger.error(f"Failed to create SLA report {report_name}: {e}")
                continue
        
        return created_count