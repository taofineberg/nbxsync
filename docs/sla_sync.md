# SLA Sync Configuration Example

This document explains how to configure and use the SLA synchronization feature in nbxsync.

## Prerequisites

1. **NetBox Configuration**:
   - Create SLA tags in NetBox with prefix `sla-` (e.g., `sla-critical`, `sla-standard`)
   - Tag devices and VMs that should be monitored for SLA
   - Ensure devices/VMs are associated with sites

2. **Zabbix Configuration**:
   - Configure Zabbix servers in nbxsync
   - Ensure devices exist as hosts in Zabbix
   - Verify SLA functionality is enabled in Zabbix

## Usage

### Command Line Interface

The new management command provides a CLI interface that follows the repository's authentication patterns:

```bash
# Basic usage - sync all SLA services and reports
python manage.py sync_sla_services

# Sync for specific Zabbix server
python manage.py sync_sla_services --zabbix-server "Production Zabbix"

# Sync for specific site only
python manage.py sync_sla_services --site "DataCenter-01"

# Dry run to preview changes
python manage.py sync_sla_services --dry-run

# Custom SLA configuration
python manage.py sync_sla_services \
    --sla-tag-prefix "monitoring-" \
    --timezone "UTC" \
    --slo-threshold "99.99"
```

### Available Options

- `--zabbix-server`: Target specific Zabbix server by name
- `--sla-tag-prefix`: Tag prefix for SLA tags (default: "sla-")
- `--site`: Process only specific site
- `--dry-run`: Preview changes without creating anything
- `--timezone`: Timezone for SLA reports (default: "America/New_York")
- `--slo-threshold`: SLO threshold percentage (default: "99.9995")

### Background Job

The SLA sync can also be run as a background job:

```python
from nbxsync.jobs.syncsla import SyncSLAJob

# Create and run job
job = SyncSLAJob(
    zabbix_server=zabbix_server_instance,
    sla_tag_prefix='sla-',
    dry_run=False
)
result = job.run()
```

## What It Does

The SLA sync process:

1. **Discovers SLA Tags**: Finds all NetBox tags with the specified prefix
2. **Gets Tagged Objects**: Retrieves devices and VMs with SLA tags
3. **Checks Zabbix Hosts**: Verifies objects exist as hosts in Zabbix
4. **Creates Services**: Creates Zabbix services for sites if they don't exist
5. **Creates SLA Reports**: Creates SLA reports for multiple periods:
   - Daily
   - Weekly
   - Monthly
   - Quarterly
   - Annually

## Model Integration

The implementation adds two new models:

- **ZabbixService**: Represents Zabbix services for sites
- **ZabbixSLA**: Represents SLA report configurations

These models follow the same patterns as other nbxsync models and include:
- Sync information tracking
- NetBox integration fields
- Django admin interface
- Proper relationships and constraints

## Authentication

The implementation uses the existing nbxsync authentication system:
- Zabbix servers configured in nbxsync UI
- Token-based authentication via ZabbixConnection
- No need for separate environment variables

## Differences from Original Script

| Original Script | New Implementation |
|----------------|-------------------|
| Environment variables | NetBox configuration |
| Direct API calls | ZabbixConnection wrapper |
| Standalone script | Django management command |
| Hardcoded values | Configurable options |
| No persistence | Django models for tracking |
| Manual scheduling | Can be run via cron/background jobs |

## Error Handling

The implementation includes comprehensive error handling:
- Connection failures are properly logged
- Individual object failures don't stop the entire process
- Dry-run mode prevents accidental changes
- Detailed logging for troubleshooting

## Example NetBox Setup

1. Create tags:
   ```
   sla-critical (slug: sla-critical)
   sla-standard (slug: sla-standard)
   sla-basic (slug: sla-basic)
   ```

2. Tag devices/VMs with appropriate SLA level

3. Run sync:
   ```bash
   python manage.py sync_sla_services --dry-run
   ```

4. Review output and run without --dry-run when ready

## Monitoring

The SLA models can be monitored via:
- Django admin interface
- NetBox API
- Custom views/reports
- Background job results