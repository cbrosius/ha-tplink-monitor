# TP-Link TL-SG108PE PoE & Port Control Expansion Plan

## Executive Summary

This document outlines the technical plan to expand the existing TP-Link Monitor component to support PoE (Power over Ethernet) monitoring and port control functionality for the TL-SG108PE switch.

## Current Component Analysis

### Existing Architecture
- **Data Source**: HTTP web interface scraping
- **Endpoints Used**: 
  - `/PortStatisticsRpm.htm` - Port statistics
  - `/SystemInfoRpm.htm` - System information
- **Authentication**: Session-based login via `/logon.cgi`
- **Data Processing**: HTML parsing with BeautifulSoup + regex extraction

## PoE Monitoring Capabilities

### 1. PoE Port Information to Extract

#### **PoE Status Page** (`/PoEConfigRpm.htm` or similar)
- **Port Power Status**: On/Off per PoE port
- **Power Consumption**: Watts used per port
- **Total Power Budget**: Switch's maximum PoE power
- **Remaining Power**: Available power budget
- **PoE Class**: Class 0-4 (power allocation level)
- **PoE Status**: Delivering power, Fault, Disabled
- **PoE Voltage**: Operating voltage (typically 48V)

#### **PoE Statistics Page** (`/PoERpm.htm` or similar)
- **Real-time Power**: Current power consumption per port
- **Cumulative Power**: Total power used over time
- **PoE Events**: Power on/off events, fault detection

### 2. PoE Data Structure Design
```python
poe_port_data = {
    port_number: {
        "poe_enabled": bool,
        "poe_status": "Delivering|Fault|Disabled|Overload",
        "power_consumption": float,  # Watts
        "poe_class": int,  # 0-4
        "voltage": float,  # Volts
        "current": float,  # Amps
        "max_power": float,  # Watts (based on class)
    }
}

poe_system_data = {
    "total_power_budget": float,
    "consumed_power": float,
    "available_power": float,
    "poe_ports_count": int,
    "power_management": "Static|Dynamic"  # PoE power allocation mode
}
```

## Port Control Functionality

### 1. Port Control Capabilities

#### **Port Configuration** (`/PortConfigRpm.htm` or similar)
- **Port Enable/Disable**: Turn ports on/off
- **Port Speed Control**: Auto/10M/100M/1000M
- **Duplex Control**: Auto/Full/Half
- **Flow Control**: Enable/disable
- **Port Description**: Custom names for ports

#### **Port Security** (if supported)
- **MAC Address Filtering**: Whitelist/blacklist
- **Port Isolation**: Isolate ports from each other
- **Storm Control**: Limit broadcast/multicast traffic

### 2. Port Control Implementation

#### **HTTP POST Requests for Control**
```python
# Port control endpoint pattern
control_data = {
    "Port": port_number,
    "Enable": "1"  # or "0" to disable
}
response = session.post(f"http://{ip}/port_control.cgi", data=control_data)
```

## Technical Implementation Plan

### 1. **New Functions to Add**

#### `fetch_poe_statistics(ip, username, password)`
- Extract PoE power data from web interface
- Parse PoE port status and consumption
- Handle PoE fault detection

#### `fetch_port_config(ip, username, password)`
- Get current port configuration status
- Retrieve port enable/disable states
- Extract speed/duplex settings

#### `set_port_state(ip, username, password, port, enabled)`
- Enable/disable specific port via HTTP POST
- Handle authentication and error responses
- Validate port control permissions

#### `set_port_speed(ip, username, password, port, speed_mode)`
- Configure port speed (Auto/10M/100M/1000M)
- Handle duplex configuration
- Support flow control settings

### 2. **New Sensor Types**

#### **PoE Sensors**
- `PoEPowerSensor`: Total PoE power consumption
- `PoEPortPowerSensor`: Power per PoE port
- `PoEStatusSensor`: PoE system status
- `PoEBudgetSensor`: Remaining power budget

#### **Port Control Sensors**
- `PortStateSensor`: Port enable/disable status
- `PortSpeedSensor`: Current port speed
- `PortLinkStatusSensor`: Link status with speed info

#### **Port Control Services**
- `set_port_enabled`: Enable/disable ports
- `set_port_speed`: Configure port speed
- `reset_port_stats`: Reset port statistics
- `configure_poe_port`: Configure PoE settings

### 3. **Configuration Extensions**

#### **New Configuration Options**
```python
# In const.py
CONF_POE_MONITORING = "poe_monitoring"
CONF_PORT_CONTROL = "port_control"
CONF_POE_SCAN_INTERVAL = "poe_scan_interval"
CONF_PORT_CONTROL_TIMEOUT = "port_control_timeout"

# Default values
DEFAULT_POE_SCAN_INTERVAL = 30  # PoE data updates less frequently
DEFAULT_PORT_CONTROL_TIMEOUT = 10  # Timeout for control operations
```

### 4. **Sensor Classes to Create**

#### **PoE Sensor Class**
```python
class TPLinkPoEPortSensor(CoordinatorEntity, Entity):
    """PoE power monitoring for specific port"""
    
    def __init__(self, coordinator, port, device_mac):
        # Initialize PoE monitoring for port
        pass
        
    @property
    def state(self):
        # Return power consumption in watts
        pass
        
    @property
    def extra_state_attributes(self):
        # Return PoE status, class, voltage, etc.
        pass
```

#### **Port Control Switch**
```python
class TPLinkPortControlSwitch(CoordinatorEntity, SwitchEntity):
    """Port enable/disable control"""
    
    def __init__(self, coordinator, port, device_mac):
        # Initialize port control switch
        pass
        
    async def async_turn_on(self):
        # Enable port
        pass
        
    async def async_turn_off(self):
        # Disable port
        pass
```

## Web Interface Analysis Requirements

### 1. **Endpoint Discovery**
Need to identify specific URLs for:
- PoE statistics pages
- PoE configuration pages  
- Port control endpoints
- Port configuration pages

### 2. **Authentication Pattern**
- Verify session-based authentication works for all endpoints
- Check if any endpoints require additional permissions
- Test rate limiting or security features

### 3. **Data Extraction Patterns**
- Identify JavaScript arrays containing PoE data
- Find regex patterns for PoE status extraction
- Locate control form parameters and validation

## Security Considerations

### 1. **Access Control**
- Verify user permissions for port control operations
- Implement proper error handling for unauthorized access
- Add logging for control operations

### 2. **Safety Measures**
- Add confirmation dialogs for port disable operations
- Implement timeout handling for control commands
- Add retry logic for failed operations

### 3. **Backup and Recovery**
- Save current port configurations before changes
- Implement rollback capabilities
- Add configuration export/import features

## Testing Strategy

### 1. **Unit Testing**
- Test PoE data parsing functions
- Verify port control HTTP requests
- Mock web interface responses

### 2. **Integration Testing**
- Test with actual TL-SG108PE hardware
- Verify PoE power monitoring accuracy
- Test port control reliability

### 3. **Error Handling**
- Test behavior when switch is unreachable
- Verify graceful handling of authentication failures
- Test timeout and retry mechanisms

## Implementation Phases

### **Phase 1: PoE Monitoring** (High Priority)
1. Add PoE data fetching functions
2. Create PoE sensors for power consumption
3. Add PoE status monitoring
4. Test with TL-SG108PE hardware

### **Phase 2: Port Control** (Medium Priority)  
1. Add port control HTTP functions
2. Create port control switches
3. Implement port enable/disable functionality
4. Add port configuration sensors

### **Phase 3: Advanced Features** (Future)
1. PoE scheduling and timing
2. Port security features
3. Bulk port operations
4. Configuration backup/restore

## Potential Challenges

### 1. **Hardware Variations**
- Different TL-SG108PE firmware versions may have different web interfaces
- Some features may not be available on all hardware revisions
- Need to handle multiple PoE implementations

### 2. **Network Security**
- Some switches may require HTTPS for control functions
- Authentication challenges with different user permission levels
- Potential security restrictions on control operations

### 3. **Performance Impact**
- Increased polling frequency may impact switch performance
- Port control operations may cause temporary service interruption
- Need to balance monitoring vs. control responsiveness

## Success Metrics

### 1. **PoE Monitoring Success**
- Accurate power consumption readings within 5% tolerance
- Real-time PoE status updates
- Reliable PoE fault detection

### 2. **Port Control Success**
- Successful port enable/disable operations
- Immediate status feedback
- No unexpected switch behavior

### 3. **Integration Success**
- Seamless integration with existing component
- No impact on existing bandwidth monitoring
- User-friendly configuration and controls

## Conclusion

The TL-SG108PE PoE and port control expansion is technically feasible using the same HTTP web interface approach as the current component. The implementation will provide comprehensive PoE monitoring and port control capabilities while maintaining the existing architecture and reliability of the bandwidth monitoring features.