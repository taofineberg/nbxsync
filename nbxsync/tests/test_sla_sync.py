"""
Tests for SLA synchronization functionality
"""

from django.test import TestCase
from django.core.management import call_command
from unittest.mock import Mock, patch

from dcim.models import Device, Site, DeviceType, Manufacturer
from extras.models import Tag
from virtualization.models import VirtualMachine, Cluster, ClusterType

from nbxsync.models import ZabbixServer
from nbxsync.models.zabbixsla import ZabbixSLA, ZabbixService
from nbxsync.jobs.syncsla import SyncSLAJob


class SLASyncTestCase(TestCase):
    """Test case for SLA synchronization"""
    
    def setUp(self):
        """Set up test data"""
        # Create Zabbix server
        self.zabbix_server = ZabbixServer.objects.create(
            name='Test Zabbix',
            url='https://zabbix.example.com',
            token='test-token',
            validate_certs=False
        )
        
        # Create site
        self.site = Site.objects.create(
            name='Test Site',
            slug='test-site'
        )
        
        # Create SLA tag
        self.sla_tag = Tag.objects.create(
            name='SLA Critical',
            slug='sla-critical'
        )
        
        # Create manufacturer and device type
        self.manufacturer = Manufacturer.objects.create(
            name='Test Manufacturer',
            slug='test-manufacturer'
        )
        
        self.device_type = DeviceType.objects.create(
            manufacturer=self.manufacturer,
            model='Test Model',
            slug='test-model'
        )
        
        # Create device
        self.device = Device.objects.create(
            name='test-device',
            device_type=self.device_type,
            site=self.site
        )
        self.device.tags.add(self.sla_tag)
    
    def test_sla_service_creation(self):
        """Test ZabbixService model creation"""
        service = ZabbixService.objects.create(
            name='Test Service',
            serviceid='12345',
            zabbixserver=self.zabbix_server,
            site_name=self.site.name
        )
        
        self.assertEqual(str(service), f"Test Service ({self.zabbix_server.name})")
        self.assertEqual(service.site_name, self.site.name)
    
    def test_sla_report_creation(self):
        """Test ZabbixSLA model creation"""
        sla = ZabbixSLA.objects.create(
            name='Test SLA Report',
            slaid='67890',
            zabbixserver=self.zabbix_server,
            slo_threshold=99.99,
            period=2,  # Monthly
            timezone='UTC',
            effective_date=1640995200,  # 2022-01-01
            service_tag_value='test-site-sla-critical',
            site_name=self.site.name,
            sla_tag='sla-critical',
            object_name=self.device.name
        )
        
        self.assertEqual(str(sla), f"Test SLA Report (Monthly) - {self.zabbix_server.name}")
        self.assertEqual(sla.slo_percentage, "99.9900%")
        self.assertEqual(sla.get_period_display(), "Monthly")
    
    @patch('nbxsync.utils.zabbixconnection.ZabbixConnection')
    def test_sync_sla_job(self, mock_connection):
        """Test SyncSLAJob execution"""
        # Mock Zabbix API responses
        mock_api = Mock()
        mock_api.service.get.return_value = []
        mock_api.host.get.return_value = [{'hostid': '123', 'host': 'test-device'}]
        mock_api.service.create.return_value = {'serviceids': ['456']}
        mock_api.sla.create.return_value = {'slaids': ['789']}
        
        mock_connection.return_value.__enter__.return_value = mock_api
        mock_connection.return_value.__exit__.return_value = None
        
        # Run the job
        job = SyncSLAJob(
            zabbix_server=self.zabbix_server,
            sla_tag_prefix='sla-',
            dry_run=False
        )
        
        result = job.run()
        
        self.assertEqual(result['status'], 'success')
        self.assertEqual(len(result['results']), 1)
        
        # Verify API calls were made
        mock_api.service.get.assert_called_once()
        mock_api.host.get.assert_called()
    
    @patch('nbxsync.utils.zabbixconnection.ZabbixConnection')
    def test_management_command_dry_run(self, mock_connection):
        """Test management command with dry run"""
        # Mock Zabbix API
        mock_api = Mock()
        mock_api.service.get.return_value = []
        mock_api.host.get.return_value = [{'hostid': '123', 'host': 'test-device'}]
        
        mock_connection.return_value.__enter__.return_value = mock_api
        mock_connection.return_value.__exit__.return_value = None
        
        # Run command with dry run
        call_command(
            'sync_sla_services',
            '--dry-run',
            '--zabbix-server', self.zabbix_server.name
        )
        
        # Verify no SLA objects were created
        self.assertEqual(ZabbixService.objects.count(), 0)
        self.assertEqual(ZabbixSLA.objects.count(), 0)
    
    def test_get_objects_with_tag(self):
        """Test getting objects with SLA tag"""
        job = SyncSLAJob()
        objects = job.get_objects_with_tag(self.sla_tag)
        
        self.assertEqual(len(objects), 1)
        self.assertEqual(objects[0]['name'], self.device.name)
        self.assertEqual(objects[0]['site']['name'], self.site.name)
        self.assertEqual(objects[0]['object_type'], 'device')
    
    def test_sla_tags_discovery(self):
        """Test SLA tag discovery"""
        # Create additional tags
        Tag.objects.create(name='SLA Standard', slug='sla-standard')
        Tag.objects.create(name='Not SLA', slug='not-sla')  # Should be ignored
        
        job = SyncSLAJob(sla_tag_prefix='sla-')
        sla_tags = job.get_sla_tags()
        
        self.assertEqual(len(sla_tags), 2)
        slugs = [tag.slug for tag in sla_tags]
        self.assertIn('sla-critical', slugs)
        self.assertIn('sla-standard', slugs)
        self.assertNotIn('not-sla', slugs)