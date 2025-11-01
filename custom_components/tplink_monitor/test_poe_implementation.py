#!/usr/bin/env python3
"""
Test script for TP-Link PoE implementation.
This script tests the PoE data parsing functions with simulated data.
"""

import sys
import os
import re
from datetime import datetime

# Add the component directory to the Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from tplink_monitor import _parse_poe_data_from_script, _parse_port_config_from_script


def test_poe_data_parsing():
    """Test PoE data parsing with simulated JavaScript data."""
    print("🧪 Testing PoE Data Parsing...")
    
    # Simulate JavaScript data from a TP-Link switch web interface
    mock_poe_script = '''
    var poeData = {
        power: [12.5, 0.0, 8.3, 15.2, 0.0, 0.0, 0.0, 0.0],
        poe_status: [1, 0, 1, 1, 0, 0, 0, 0],
        poe_class: [2, 0, 2, 3, 0, 0, 0, 0],
        total_power: [64.0],
        consumed_power: [36.0],
        max_poe_ports: 8
    };
    '''
    
    try:
        result = _parse_poe_data_from_script(mock_poe_script, "/PoERpm.htm")
        
        if result and "poe_ports" in result:
            print("✅ PoE data parsing successful!")
            print(f"   - Found {len(result['poe_ports'])} PoE ports")
            print(f"   - Total power budget: {result['poe_system'].get('total_power_budget', 'N/A')}W")
            print(f"   - Consumed power: {result['poe_system'].get('consumed_power', 'N/A')}W")
            
            # Print port details
            for port, data in result['poe_ports'].items():
                print(f"   - Port {port}: {data['power_consumption']}W, Status: {data['poe_status']}, Class: {data['poe_class']}")
            
            return True
        else:
            print("❌ PoE data parsing failed - no data returned")
            return False
            
    except Exception as e:
        print(f"❌ PoE data parsing failed with error: {e}")
        return False


def test_port_config_parsing():
    """Test port configuration parsing with simulated data."""
    print("\n🧪 Testing Port Configuration Parsing...")
    
    # Simulate JavaScript data for port configuration
    mock_config_script = '''
    var portConfig = {
        port_enable: [1, 1, 1, 1, 1, 1, 1, 1],
        port_speed: [0, 0, 0, 0, 0, 0, 0, 0],
        max_port_num: 8
    };
    '''
    
    try:
        result = _parse_port_config_from_script(mock_config_script)
        
        if result:
            print("✅ Port configuration parsing successful!")
            print(f"   - Found {len(result)} ports configured")
            
            # Print port details
            for port, data in result.items():
                enabled = "Enabled" if data['port_enabled'] else "Disabled"
                speed = data['port_speed']
                print(f"   - Port {port}: {enabled}, Speed: {speed}")
            
            return True
        else:
            print("❌ Port configuration parsing failed - no data returned")
            return False
            
    except Exception as e:
        print(f"❌ Port configuration parsing failed with error: {e}")
        return False


def test_import_functionality():
    """Test that all new imports work correctly."""
    print("\n🧪 Testing Import Functionality...")
    
    try:
        # Test importing the new constants
        from const import (
            CONF_POE_MONITORING, CONF_PORT_CONTROL, CONF_POE_SCAN_INTERVAL,
            POE_STATUS_DELIVERING, POE_STATUS_FAULT, TP_PORT_STATE
        )
        print("✅ Constants imported successfully")
        
        # Test that functions exist
        from tplink_monitor import (
            fetch_poe_statistics, fetch_port_config, 
            set_port_state, set_port_speed
        )
        print("✅ PoE functions imported successfully")
        
        return True
        
    except ImportError as e:
        print(f"❌ Import failed: {e}")
        return False
    except Exception as e:
        print(f"❌ Unexpected error during import test: {e}")
        return False


def test_sensor_class_creation():
    """Test that sensor classes can be instantiated."""
    print("\n🧪 Testing Sensor Class Creation...")
    
    try:
        # Create a mock coordinator for testing
        class MockCoordinator:
            def __init__(self):
                self.data = {
                    "poe_ports": {
                        1: {"power_consumption": 12.5, "poe_status": "Delivering", "poe_class": 2},
                        2: {"power_consumption": 0.0, "poe_status": "Disabled", "poe_class": 0}
                    },
                    "poe_system": {
                        "total_power_budget": 64.0,
                        "consumed_power": 36.0,
                        "available_power": 28.0,
                        "poe_ports_count": 8
                    }
                }
        
        # Import sensor classes
        from sensor import (
            TPLinkPoEPortPowerSensor, TPLinkPoETotalPowerSensor,
            TPLinkPoEAvailablePowerSensor, TPLinkPoEStatusSensor
        )
        
        # Create mock coordinator
        coordinator = MockCoordinator()
        device_mac = "00:11:22:33:44:55"
        
        # Test sensor creation
        poe_port_sensor = TPLinkPoEPortPowerSensor(coordinator, 1, device_mac)
        poe_total_sensor = TPLinkPoETotalPowerSensor(coordinator, device_mac)
        poe_available_sensor = TPLinkPoEAvailablePowerSensor(coordinator, device_mac)
        poe_status_sensor = TPLinkPoEStatusSensor(coordinator, device_mac)
        
        print("✅ Sensor classes created successfully")
        
        # Test sensor states
        print(f"   - Port 1 power: {poe_port_sensor.state}W")
        print(f"   - Total power: {poe_total_sensor.state}W")
        print(f"   - Available power: {poe_available_sensor.state}W")
        print(f"   - PoE status: {poe_status_sensor.state}")
        
        return True
        
    except Exception as e:
        print(f"❌ Sensor class creation failed: {e}")
        return False


def main():
    """Run all tests."""
    print("🔧 TP-Link PoE & Port Control Implementation Test")
    print("=" * 50)
    print(f"Test run at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    tests = [
        test_import_functionality,
        test_poe_data_parsing,
        test_port_config_parsing,
        test_sensor_class_creation
    ]
    
    passed = 0
    total = len(tests)
    
    for test in tests:
        if test():
            passed += 1
    
    print("\n" + "=" * 50)
    print(f"📊 Test Results: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed! Implementation appears to be working correctly.")
        return 0
    else:
        print("⚠️  Some tests failed. Please review the implementation.")
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)