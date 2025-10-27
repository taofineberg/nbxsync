#!/usr/bin/env python3
"""
Example usage script for the new SLA synchronization functionality.

This script demonstrates how to use the SLA sync features programmatically.
Run this after setting up your NetBox and Zabbix configuration.
"""

import os
import sys
import django

# Setup Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'netbox.settings')
django.setup()

from django.core.management import call_command
from nbxsync.models import ZabbixServer
from nbxsync.jobs.syncsla import SyncSLAJob


def main():
    """Main demonstration function"""
    print("=== nbxsync SLA Synchronization Demo ===\n")
    
    # Check if Zabbix servers are configured
    zabbix_servers = ZabbixServer.objects.all()
    if not zabbix_servers:
        print("❌ No Zabbix servers configured!")
        print("Please configure at least one Zabbix server in NetBox first.")
        return
    
    print(f"✅ Found {len(zabbix_servers)} Zabbix server(s):")
    for server in zabbix_servers:
        print(f"   - {server.name} ({server.url})")
    print()
    
    # Option 1: Using Django management command
    print("🔧 Option 1: Using Django Management Command")
    print("=" * 50)
    
    print("Dry run preview:")
    try:
        call_command('sync_sla_services', '--dry-run', verbosity=1)
        print("✅ Dry run completed successfully")
    except Exception as e:
        print(f"❌ Dry run failed: {e}")
    
    print("\nTo run for real, execute:")
    print("python manage.py sync_sla_services")
    print("python manage.py sync_sla_services --zabbix-server 'Your Server Name'")
    print("python manage.py sync_sla_services --site 'Your Site Name'")
    print()
    
    # Option 2: Using the job class directly
    print("🔧 Option 2: Using Job Class Programmatically")
    print("=" * 50)
    
    for server in zabbix_servers:
        print(f"Testing connection to {server.name}...")
        try:
            job = SyncSLAJob(
                zabbix_server=server,
                sla_tag_prefix='sla-',
                dry_run=True  # Safe to test
            )
            
            # Test the job (dry run)
            result = job.run()
            
            if result['status'] == 'success':
                print(f"✅ {server.name}: Connection successful")
                for server_result in result['results']:
                    if server_result['status'] == 'success':
                        print(f"   - Would process {server_result.get('processed_objects', 0)} objects")
                    else:
                        print(f"   - Warning: {server_result.get('message', 'Unknown issue')}")
            else:
                print(f"❌ {server.name}: {result['message']}")
                
        except Exception as e:
            print(f"❌ {server.name}: Connection failed - {e}")
    
    print("\n" + "=" * 60)
    print("📋 Setup Checklist:")
    print("=" * 60)
    print("□ 1. Configure Zabbix servers in nbxsync")
    print("□ 2. Create SLA tags in NetBox (e.g., 'sla-critical', 'sla-standard')")
    print("□ 3. Tag devices/VMs that need SLA monitoring")
    print("□ 4. Ensure tagged devices exist as hosts in Zabbix")
    print("□ 5. Run sync command to create SLA services and reports")
    
    print("\n📖 Available Command Options:")
    print("=" * 60)
    print("--zabbix-server NAME   : Target specific Zabbix server")
    print("--sla-tag-prefix STR   : SLA tag prefix (default: 'sla-')")
    print("--site NAME           : Process specific site only")
    print("--dry-run             : Preview changes without applying")
    print("--timezone TZ         : Timezone for SLA reports")
    print("--slo-threshold PCT   : SLO threshold percentage")
    
    print("\n🎯 What Gets Created:")
    print("=" * 60)
    print("• Zabbix Services for each site with SLA-tagged devices")
    print("• SLA Reports for multiple periods (daily, weekly, monthly, quarterly, annually)")
    print("• Local tracking models (ZabbixService, ZabbixSLA)")
    print("• Service tags for grouping and identification")
    
    print("\n🔍 Monitoring:")
    print("=" * 60)
    print("• Check Django admin interface for SLA models")
    print("• Review nbxsync logs for sync status")
    print("• Monitor Zabbix for created services and SLA reports")
    
    print("\n✨ Integration Complete!")
    print("The SLA webhook functionality is now available as a native nbxsync feature.")


if __name__ == '__main__':
    main()