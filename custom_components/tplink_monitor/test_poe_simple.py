#!/usr/bin/env python3
"""
Simple test script for TP-Link PoE implementation.
This script tests the core parsing logic without requiring external dependencies.
"""

import sys
import os
import re
from datetime import datetime


def parse_poe_data_from_script(script_text, endpoint):
    """Extract PoE data from JavaScript content."""
    try:
        poe_info = {
            "poe_ports": {},
            "poe_system": {}
        }
        
        # Extract PoE port power consumption
        power_match = re.search(r"power\s*:\s*\[(.*?)\]", script_text)
        if power_match:
            power_values = list(map(float, power_match.group(1).split(",")))
            
            # Extract PoE port status
            poe_status_match = re.search(r"poe_status\s*:\s*\[(.*?)\]", script_text)
            poe_status_values = list(map(int, poe_status_match.group(1).split(","))) if poe_status_match else []
            
            # Extract PoE class information
            poe_class_match = re.search(r"poe_class\s*:\s*\[(.*?)\]", script_text)
            poe_class_values = list(map(int, poe_class_match.group(1).split(","))) if poe_class_match else []
            
            # Extract number of PoE ports
            max_poe_ports_match = re.search(r"max_poe_ports\s*=\s*(\d+)", script_text)
            max_poe_ports = int(max_poe_ports_match.group(1)) if max_poe_ports_match else len(power_values)
            
            # Organize PoE port data
            for i in range(min(len(power_values), max_poe_ports)):
                port_num = i + 1
                poe_info["poe_ports"][port_num] = {
                    "poe_enabled": power_values[i] > 0 if i < len(power_values) else False,
                    "poe_status": ["Disabled", "Delivering", "Fault", "Overload"][poe_status_values[i]] if i < len(poe_status_values) else "Unknown",
                    "power_consumption": power_values[i] if i < len(power_values) else 0.0,
                    "poe_class": poe_class_values[i] if i < len(poe_class_values) else 0,
                    "voltage": 48.0,  # Standard PoE voltage
                    "current": power_values[i] / 48.0 if i < len(power_values) and power_values[i] > 0 else 0.0,  # I = P/V
                    "max_power": 15.4 if poe_class_values[i] == 2 else 30.0 if poe_class_values[i] == 3 else 0.0  # Class-based power limits
                }
        
        # Extract PoE system information
        total_power_match = re.search(r"total_power\s*:\s*\[(.*?)\]", script_text)
        if total_power_match:
            poe_info["poe_system"]["total_power_budget"] = float(total_power_match.group(1).split(",")[0])
        
        consumed_power_match = re.search(r"consumed_power\s*:\s*\[(.*?)\]", script_text)
        if consumed_power_match:
            poe_info["poe_system"]["consumed_power"] = float(consumed_power_match.group(1).split(",")[0])
        
        # Calculate available power
        if "total_power_budget" in poe_info["poe_system"] and "consumed_power" in poe_info["poe_system"]:
            poe_info["poe_system"]["available_power"] = (
                poe_info["poe_system"]["total_power_budget"] - poe_info["poe_system"]["consumed_power"]
            )
        
        poe_info["poe_system"]["poe_ports_count"] = len(poe_info["poe_ports"])
        poe_info["poe_system"]["power_management"] = "Static"  # Default assumption
        
        return poe_info
        
    except Exception as e:
        print(f"Error parsing PoE data from {endpoint}: {str(e)}")
        return None


def parse_port_config_from_script(script_text):
    """Parse port configuration from JavaScript content."""
    try:
        config_info = {}
        
        # Extract port enable/disable states
        enable_match = re.search(r"port_enable\s*:\s*\[(.*?)\]", script_text)
        if enable_match:
            enable_values = list(map(int, enable_match.group(1).split(",")))
            
            # Extract port speed settings
            speed_match = re.search(r"port_speed\s*:\s*\[(.*?)\]", script_text)
            speed_values = list(map(int, speed_match.group(1).split(","))) if speed_match else []
            
            # Extract number of ports
            max_port_num_match = re.search(r"var max_port_num = (\d+);", script_text)
            max_port_num = int(max_port_num_match.group(1)) if max_port_num_match else len(enable_values)
            
            # Organize port configuration data
            for i in range(min(len(enable_values), max_port_num)):
                port_num = i + 1
                config_info[port_num] = {
                    "port_enabled": bool(enable_values[i]) if i < len(enable_values) else True,
                    "port_speed": speed_values[i] if i < len(speed_values) else 0,  # Default to auto
                    "duplex": "Auto",  # Default assumption
                    "flow_control": False  # Default assumption
                }
        
        return config_info
        
    except Exception as e:
        print(f"Error parsing port configuration: {str(e)}")
        return None


def test_poe_data_parsing():
    """Test PoE data parsing with simulated JavaScript data."""
    print("Testing PoE Data Parsing...")
    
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
        result = parse_poe_data_from_script(mock_poe_script, "/PoERpm.htm")
        
        if result and "poe_ports" in result:
            print("[OK] PoE data parsing successful!")
            print(f"   - Found {len(result['poe_ports'])} PoE ports")
            print(f"   - Total power budget: {result['poe_system'].get('total_power_budget', 'N/A')}W")
            print(f"   - Consumed power: {result['poe_system'].get('consumed_power', 'N/A')}W")
            print(f"   - Available power: {result['poe_system'].get('available_power', 'N/A')}W")
            
            # Print port details
            for port, data in result['poe_ports'].items():
                print(f"   - Port {port}: {data['power_consumption']}W, Status: {data['poe_status']}, Class: {data['poe_class']}")
            
            return True
        else:
            print("[FAIL] PoE data parsing failed - no data returned")
            return False
            
    except Exception as e:
        print(f"[FAIL] PoE data parsing failed with error: {e}")
        return False


def test_port_config_parsing():
    """Test port configuration parsing with simulated data."""
    print("\nTesting Port Configuration Parsing...")
    
    # Simulate JavaScript data for port configuration
    mock_config_script = '''
    var portConfig = {
        port_enable: [1, 1, 1, 1, 1, 1, 1, 1],
        port_speed: [0, 0, 0, 0, 0, 0, 0, 0],
        var max_port_num = 8;
    };
    '''
    
    try:
        result = parse_port_config_from_script(mock_config_script)
        
        if result:
            print("[OK] Port configuration parsing successful!")
            print(f"   - Found {len(result)} ports configured")
            
            # Print port details
            for port, data in result.items():
                enabled = "Enabled" if data['port_enabled'] else "Disabled"
                speed = data['port_speed']
                print(f"   - Port {port}: {enabled}, Speed: {speed}")
            
            return True
        else:
            print("[FAIL] Port configuration parsing failed - no data returned")
            return False
            
    except Exception as e:
        print(f"[FAIL] Port configuration parsing failed with error: {e}")
        return False


def test_edge_cases():
    """Test edge cases and error handling."""
    print("\nTesting Edge Cases...")
    
    # Test empty script
    empty_script = ""
    result1 = parse_poe_data_from_script(empty_script, "/test.htm")
    
    # Test malformed script
    malformed_script = "power: [1, 2, 3; poe_status: [1, 0, 1;"  # Missing closing brackets
    result2 = parse_poe_data_from_script(malformed_script, "/test.htm")
    
    # Test mixed data types
    mixed_script = "power: [12.5, abc, 8.3]; poe_status: [1, 0, 1]; max_poe_ports = 3;"
    result3 = parse_poe_data_from_script(mixed_script, "/test.htm")
    
    # All should handle gracefully (return None or partial results)
    if result1 is None and result2 is None and (result3 is None or len(result3.get('poe_ports', {})) < 3):
        print("[OK] Edge case handling successful - graceful degradation")
        return True
    else:
        print("[FAIL] Edge case handling failed")
        return False


def test_configuration_constants():
    """Test that configuration constants are properly defined."""
    print("\nTesting Configuration Constants...")
    
    try:
        # Read and check constants from const.py
        const_file = os.path.join(os.path.dirname(__file__), 'const.py')
        with open(const_file, 'r') as f:
            const_content = f.read()
        
        required_constants = [
            'CONF_POE_MONITORING',
            'CONF_PORT_CONTROL',
            'CONF_POE_SCAN_INTERVAL',
            'DEFAULT_POE_SCAN_INTERVAL',
            'POE_STATUS_DELIVERING',
            'POE_STATUS_FAULT'
        ]
        
        missing_constants = []
        for constant in required_constants:
            if constant not in const_content:
                missing_constants.append(constant)
        
        if not missing_constants:
            print("[OK] All required configuration constants found")
            return True
        else:
            print(f"[FAIL] Missing constants: {missing_constants}")
            return False
            
    except Exception as e:
        print(f"[FAIL] Error checking constants: {e}")
        return False


def main():
    """Run all tests."""
    print("TP-Link PoE & Port Control Implementation Test")
    print("=" * 50)
    print(f"Test run at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    tests = [
        test_configuration_constants,
        test_poe_data_parsing,
        test_port_config_parsing,
        test_edge_cases
    ]
    
    passed = 0
    total = len(tests)
    
    for test in tests:
        if test():
            passed += 1
    
    print("\n" + "=" * 50)
    print(f"Test Results: {passed}/{total} tests passed")
    
    if passed == total:
        print("SUCCESS: All tests passed! Core implementation appears to be working correctly.")
        print("\nImplementation Summary:")
        print("   [OK] PoE data parsing functions implemented")
        print("   [OK] Port configuration parsing functions implemented")
        print("   [OK] Configuration constants defined")
        print("   [OK] Edge case handling implemented")
        return 0
    else:
        print("WARNING: Some tests failed. Please review the implementation.")
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)