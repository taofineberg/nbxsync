#!/usr/bin/env python3
"""
Django management command to sync SLA services and reports between NetBox and Zabbix.

This command replicates the functionality of the original netbox_zabbix_sla_webhook.py script
but integrates with the nbxsync plugin architecture and authentication system.
"""

import logging
import time
from datetime import datetime
from typing import Dict, List, Optional

from django.core.management.base import BaseCommand, CommandError
from django.contrib.contenttypes.models import ContentType

from dcim.models import Device, Site
from extras.models import Tag
from virtualization.models import VirtualMachine

from nbxsync.models import ZabbixServer, ZabbixServerAssignment
from nbxsync.utils.zabbixconnection import ZabbixConnection
from nbxsync.models.zabbixsla import ZabbixSLA, ZabbixService


class Command(BaseCommand):
    help = 'Sync SLA services and reports between NetBox and Zabbix'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.logger = logging.getLogger(__name__)

    def add_arguments(self, parser):
        parser.add_argument(
            '--zabbix-server',
            type=str,
            help='Name of the Zabbix server to sync with (if not specified, will use all configured servers)'
        )
        parser.add_argument(
            '--sla-tag-prefix',
            type=str,
            default='sla-',
            help='Tag prefix to filter SLA tags (default: "sla-")'
        )
        parser.add_argument(
            '--site',
            type=str,
            help='Specific site to process (if not specified, will process all sites)'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Preview changes without actually creating SLA services and reports'
        )
        parser.add_argument(
            '--timezone',
            type=str,
            default='America/New_York',
            help='Timezone for SLA reports (default: "America/New_York")'
        )
        parser.add_argument(
            '--slo-threshold',
            type=str,
            default='99.9995',
            help='SLO threshold percentage (default: "99.9995")'
        )

    def handle(self, *args, **options):
        """Main command handler"""
        self.setup_logging()
        
        try:
            # Get Zabbix servers to work with
            zabbix_servers = self.get_zabbix_servers(options['zabbix_server'])
            
            if not zabbix_servers:
                raise CommandError('No Zabbix servers found. Please configure at least one Zabbix server.')

            # Process each Zabbix server
            for zabbix_server in zabbix_servers:
                self.stdout.write(f"Processing Zabbix server: {zabbix_server.name}")
                self.process_zabbix_server(zabbix_server, options)
                
        except Exception as e:
            self.logger.error(f"Command failed: {e}")
            raise CommandError(f"Command failed: {e}")

    def setup_logging(self):
        """Configure logging for the command"""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
            handlers=[
                logging.StreamHandler(self.stdout),
                logging.FileHandler('sla_sync.log')
            ]
        )

    def get_zabbix_servers(self, server_name: Optional[str] = None) -> List[ZabbixServer]:
        """Get Zabbix servers to process"""
        if server_name:
            try:
                return [ZabbixServer.objects.get(name=server_name)]
            except ZabbixServer.DoesNotExist:
                raise CommandError(f'Zabbix server "{server_name}" not found.')
        else:
            return list(ZabbixServer.objects.all())

    def process_zabbix_server(self, zabbix_server: ZabbixServer, options: Dict):
        """Process SLA sync for a specific Zabbix server"""
        try:
            with ZabbixConnection(zabbix_server) as zapi:
                # Get existing services and create site-service mapping
                services = self.get_zabbix_services(zapi)
                sites = self.get_netbox_sites(options.get('site'))
                site_service_map = self.map_sites_to_services(services, sites)
                
                # Get SLA tags
                sla_tags = self.get_sla_tags(options['sla_tag_prefix'])
                
                if not sla_tags:
                    self.stdout.write(self.style.WARNING(f'No SLA tags found with prefix "{options["sla_tag_prefix"]}"'))
                    return

                # Process each SLA tag
                for sla_tag in sla_tags:
                    self.stdout.write(f"Processing SLA tag: {sla_tag.name}")
                    self.process_sla_tag(zapi, zabbix_server, sla_tag, site_service_map, options)
                    
        except Exception as e:
            self.logger.error(f"Error processing Zabbix server {zabbix_server.name}: {e}")
            raise

    def get_zabbix_services(self, zapi) -> List[Dict]:
        """Get existing Zabbix services"""
        try:
            services = zapi.service.get(output='extend')
            self.logger.info(f"Found {len(services)} existing Zabbix services")
            return services
        except Exception as e:
            self.logger.error(f"Failed to get Zabbix services: {e}")
            raise

    def get_netbox_sites(self, site_filter: Optional[str] = None) -> List[Site]:
        """Get NetBox sites"""
        queryset = Site.objects.all()
        if site_filter:
            queryset = queryset.filter(name=site_filter)
        
        sites = list(queryset)
        self.logger.info(f"Found {len(sites)} NetBox sites")
        return sites

    def map_sites_to_services(self, services: List[Dict], sites: List[Site]) -> Dict[str, str]:
        """Map NetBox sites to Zabbix service IDs"""
        site_service_map = {}
        
        for service in services:
            for site in sites:
                if site.name == service['name']:
                    site_service_map[site.name] = service['serviceid']
                    
        self.logger.info(f"Mapped {len(site_service_map)} sites to existing services")
        return site_service_map

    def get_sla_tags(self, tag_prefix: str) -> List[Tag]:
        """Get SLA tags from NetBox"""
        sla_tags = list(Tag.objects.filter(slug__startswith=tag_prefix))
        self.logger.info(f"Found {len(sla_tags)} SLA tags with prefix '{tag_prefix}'")
        return sla_tags

    def get_devices_with_tag(self, tag: Tag) -> List:
        """Get devices and VMs with specific SLA tag"""
        devices = list(Device.objects.filter(tags=tag))
        vms = list(VirtualMachine.objects.filter(tags=tag))
        
        # Combine devices and VMs into a unified format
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
        
        self.logger.info(f"Found {len(devices)} devices and {len(vms)} VMs with tag '{tag.name}'")
        return all_objects

    def process_sla_tag(self, zapi, zabbix_server: ZabbixServer, sla_tag: Tag, 
                       site_service_map: Dict[str, str], options: Dict):
        """Process devices for a specific SLA tag"""
        objects_with_tag = self.get_devices_with_tag(sla_tag)
        
        for obj_data in objects_with_tag:
            try:
                # Check if Zabbix host exists
                zabbix_host = self.get_zabbix_host(zapi, obj_data['name'])
                
                if not zabbix_host:
                    self.stdout.write(
                        self.style.WARNING(f"Skipping {obj_data['name']}: not found in Zabbix")
                    )
                    continue
                
                site_name = obj_data['site']['name']
                
                # Create site service if it doesn't exist
                if site_name not in site_service_map:
                    if not options['dry_run']:
                        service_id = self.create_zabbix_service(zapi, obj_data, sla_tag.slug, site_name)
                        site_service_map[site_name] = service_id
                        self.stdout.write(
                            self.style.SUCCESS(f"Created Zabbix service for site: {site_name}")
                        )
                    else:
                        self.stdout.write(f"[DRY RUN] Would create Zabbix service for site: {site_name}")
                else:
                    service_id = site_service_map[site_name]
                    self.logger.info(f"Using existing service ID {service_id} for site {site_name}")
                
                # Create SLA reports
                if not options['dry_run']:
                    self.create_sla_reports(zapi, zabbix_server, obj_data, sla_tag.slug, options)
                    self.stdout.write(
                        self.style.SUCCESS(f"Created SLA reports for {obj_data['name']}")
                    )
                else:
                    self.stdout.write(f"[DRY RUN] Would create SLA reports for {obj_data['name']}")
                    
            except Exception as e:
                self.logger.error(f"Error processing {obj_data['name']}: {e}")
                continue

    def get_zabbix_host(self, zapi, hostname: str) -> Optional[Dict]:
        """Check if host exists in Zabbix"""
        try:
            hosts = zapi.host.get(filter={'host': hostname})
            return hosts[0] if hosts else None
        except Exception as e:
            self.logger.error(f"Error checking Zabbix host {hostname}: {e}")
            return None

    def create_zabbix_service(self, zapi, obj_data: Dict, sla_tag: str, site_name: str) -> str:
        """Create a Zabbix service for the site"""
        try:
            self.logger.info(f"Creating Zabbix service for site {site_name} (SLA tag: {sla_tag})")
            
            service_data = {
                'name': site_name,
                'algorithm': 1,  # Problem, if at least one child has a problem
                'sortorder': 0
            }
            
            result = zapi.service.create(**service_data)
            service_id = result['serviceids'][0]
            
            self.logger.info(f"Created Zabbix service with ID {service_id} for site {site_name}")
            return service_id
            
        except Exception as e:
            self.logger.error(f"Failed to create Zabbix service for site {site_name}: {e}")
            raise

    def create_sla_reports(self, zapi, zabbix_server: ZabbixServer, obj_data: Dict, 
                          sla_tag: str, options: Dict):
        """Create SLA reports for different periods"""
        site_name = obj_data['site']['name']
        sla_report_name = f"{site_name}-{sla_tag}"
        
        period_mapping = {
            0: "daily",
            1: "weekly", 
            2: "monthly",
            3: "quarterly",
            4: "annually"
        }
        
        self.logger.info(f"Creating SLA reports for {sla_report_name}")
        
        for period_id, period_text in period_mapping.items():
            try:
                report_name = f"{site_name}-{sla_tag}-{period_text}"
                
                sla_data = {
                    'name': report_name,
                    'slo': options['slo_threshold'],
                    'period': period_id,
                    'timezone': options['timezone'],
                    'effective_date': int(time.time()),
                    'status': 1,  # Enabled
                    'schedule': [
                        {
                            'period_from': 0,
                            'period_to': 601200  # Weekly schedule (7 days * 24 hours * 3600 seconds)
                        }
                    ],
                    'service_tags': [
                        {
                            'tag': 'SLA-Report',
                            'value': sla_report_name
                        }
                    ]
                }
                
                result = zapi.sla.create(sla_data)
                
                # Create or update local ZabbixSLA record
                zabbix_sla, created = ZabbixSLA.objects.get_or_create(
                    name=report_name,
                    zabbixserver=zabbix_server,
                    defaults={
                        'slaid': result['slaids'][0] if 'slaids' in result else None,
                        'slo_threshold': options['slo_threshold'],
                        'period': period_id,
                        'timezone': options['timezone'],
                        'site_name': site_name,
                        'sla_tag': sla_tag,
                        'object_name': obj_data['name']
                    }
                )
                
                if created:
                    self.logger.info(f"Created SLA report: {report_name}")
                else:
                    self.logger.info(f"Updated SLA report: {report_name}")
                    
            except Exception as e:
                self.logger.error(f"Failed to create SLA report {report_name}: {e}")
                continue

    def handle_post_sync(self, zabbix_server: ZabbixServer):
        """Handle any post-sync operations"""
        # Update sync timestamps or other cleanup operations
        self.logger.info(f"Completed SLA sync for Zabbix server: {zabbix_server.name}")