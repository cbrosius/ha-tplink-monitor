import requests
import re
import logging
from bs4 import BeautifulSoup

_LOGGER = logging.getLogger(__name__)

# TP-Link Status Mappings
TPstate = {0: 'Disabled', 1: 'Enabled'}
TPlinkStatus = {
    0: "Link Down", 2: "10M Half", 3: "10M Full",
    5: "100M Full", 6: "1000M Full"
}

# PoE Status Mappings
POE_STATUS_MAPPING = {
    0: "Disabled",
    1: "Delivering",
    2: "Fault",
    3: "Overload"
}

def fetch_port_statistics(ip, username, password):
    """Fetch and parse port statistics from TP-Link switch web interface."""
    session = requests.Session()
    data = {"logon": "Login", "username": username, "password": password}

    # Login to the switch
    response = session.post(f"http://{ip}/logon.cgi", data=data)
    if response.status_code != 200:
        _LOGGER.error("Login failed! Check username and password.")
        return None

    # Get port statistics page
    response = session.get(f"http://{ip}/PortStatisticsRpm.htm")
    if response.status_code != 200:
        _LOGGER.error("Failed to fetch PortStatisticsRpm.htm")
        return None

    soup = BeautifulSoup(response.text, "html.parser")

    # Extract JavaScript block containing port statistics
    script_text = soup.find("script")
    if not script_text:
        _LOGGER.error("No script block found in the HTML!")
        return None
    script_text = script_text.string

    # Extract 'pkts' array
    pkts_match = re.search(r"pkts:\[(.*?)\]", script_text)
    if not pkts_match:
        _LOGGER.error("No packet data found!")
        return None
    pkts_values = list(map(int, pkts_match.group(1).split(",")))

    # Extract Port Status (Enabled/Disabled)
    state_match = re.search(r"state:\[(.*?)\]", script_text)
    state_values = list(map(int, state_match.group(1).split(",")))

    # Extract Link Status (Speed or Link Down)
    link_match = re.search(r"link_status:\[(.*?)\]", script_text)
    link_values = list(map(int, link_match.group(1).split(",")))

    # Extract Number of Ports
    max_port_num_match = re.search(r"var max_port_num = (\d+);", script_text)
    if not max_port_num_match:
        _LOGGER.error("Could not find max_port_num!")
        return None
    max_port_num = int(max_port_num_match.group(1))

    # Organize Data by Port
    port_stats = {}
    for i in range(max_port_num):
        port_stats[i + 1] = {
            "state": TPstate.get(state_values[i], "Unknown"),
            "link_status": TPlinkStatus.get(link_values[i], "Unknown"),
            "tx_good": pkts_values[i * 4],
            "tx_bad": pkts_values[i * 4 + 1],
            "rx_good": pkts_values[i * 4 + 2],
            "rx_bad": pkts_values[i * 4 + 3]
        }
    
    return port_stats

def fetch_system_info(ip, username, password):
    """Fetch system info from the TP-Link switch web interface."""
    session = requests.Session()
    data = {"logon": "Login", "username": username, "password": password}

    try:
        # Login to the switch
        login_response = session.post(f"http://{ip}/logon.cgi", data=data)
        if login_response.status_code != 200:
            _LOGGER.error(f"Login failed during system info fetch: {login_response.status_code}")
            return None
        
        # Get system info page
        response = session.get(f"http://{ip}/SystemInfoRpm.htm")
        
        if response.status_code != 200:
            _LOGGER.error(f"Failed to fetch system info (HTTP {response.status_code})")
            return None

        soup = BeautifulSoup(response.text, "html.parser")

        # Extract JavaScript block containing system info
        script_tag = soup.find("script")
        if not script_tag or not script_tag.string:
            _LOGGER.error("No script block found in SystemInfoRpm.htm")
            return None

        script_text = script_tag.string

        # Debug: Log script text
        _LOGGER.debug("System Info Script Block retrieved")

        # Extract system info safely
        def extract_value(pattern):
            match = re.search(pattern, script_text, re.DOTALL)  # Use DOTALL to match across lines
            return match.group(1).strip() if match else "Unknown"

        info = {
            "device_model": extract_value(r'descriStr:\[\s*"([^"]+)"\s*\]'),
            "mac_address": extract_value(r'macStr:\[\s*"([^"]+)"\s*\]'),
            "ip_address": extract_value(r'ipStr:\[\s*"([^"]+)"\s*\]'),
            "subnet_mask": extract_value(r'netmaskStr:\[\s*"([^"]+)"\s*\]'),
            "default_gateway": extract_value(r'gatewayStr:\[\s*"([^"]+)"\s*\]'),
            "firmware_version": extract_value(r'firmwareStr:\[\s*"([^"]+)"\s*\]'),
            "hardware_version": extract_value(r'hardwareStr:\[\s*"([^"]+)"\s*\]')
        }

        # Verify we extracted a valid MAC address
        if info["mac_address"] == "Unknown":
            _LOGGER.error("Failed to extract MAC address from system info")
            return None

        return info
    except Exception as e:
        _LOGGER.error(f"Exception in fetch_system_info: {str(e)}")
        return None

def fetch_poe_statistics(ip, username, password):
    """Fetch PoE power data from TP-Link switch web interface."""
    session = requests.Session()
    data = {"logon": "Login", "username": username, "password": password}

    try:
        # Login to the switch
        login_response = session.post(f"http://{ip}/logon.cgi", data=data)
        if login_response.status_code != 200:
            _LOGGER.error(f"Login failed during PoE statistics fetch: {login_response.status_code}")
            return None
        
        # Try different PoE endpoints based on TL-SG108PE web interface
        poe_endpoints = [
            "/PoERpm.htm",           # Common PoE endpoint
            "/PoEConfigRpm.htm",     # PoE configuration endpoint
            "/PoEStatisticsRpm.htm"  # PoE statistics endpoint
        ]
        
        poe_data = None
        for endpoint in poe_endpoints:
            try:
                response = session.get(f"http://{ip}{endpoint}")
                if response.status_code == 200:
                    soup = BeautifulSoup(response.text, "html.parser")
                    script_tag = soup.find("script")
                    
                    if script_tag and script_tag.string:
                        poe_data = _parse_poe_data_from_script(script_tag.string, endpoint)
                        if poe_data:
                            _LOGGER.info(f"Successfully fetched PoE data from {endpoint}")
                            break
            except Exception as e:
                _LOGGER.warning(f"Failed to fetch PoE data from {endpoint}: {e}")
                continue
        
        if not poe_data:
            _LOGGER.warning("PoE data not available on this switch model")
            return None
            
        return poe_data
        
    except Exception as e:
        _LOGGER.error(f"Exception in fetch_poe_statistics: {str(e)}")
        return None

def _parse_poe_data_from_script(script_text, endpoint):
    """Parse PoE data from JavaScript content."""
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
                    "poe_status": POE_STATUS_MAPPING.get(poe_status_values[i], "Unknown") if i < len(poe_status_values) else "Unknown",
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
        _LOGGER.error(f"Error parsing PoE data from {endpoint}: {str(e)}")
        return None

def fetch_port_config(ip, username, password):
    """Fetch current port configuration status."""
    session = requests.Session()
    data = {"logon": "Login", "username": username, "password": password}

    try:
        # Login to the switch
        login_response = session.post(f"http://{ip}/logon.cgi", data=data)
        if login_response.status_code != 200:
            _LOGGER.error(f"Login failed during port config fetch: {login_response.status_code}")
            return None
        
        # Try different port configuration endpoints
        config_endpoints = [
            "/PortConfigRpm.htm",
            "/PortSettingRpm.htm"
        ]
        
        port_config = None
        for endpoint in config_endpoints:
            try:
                response = session.get(f"http://{ip}{endpoint}")
                if response.status_code == 200:
                    soup = BeautifulSoup(response.text, "html.parser")
                    script_tag = soup.find("script")
                    
                    if script_tag and script_tag.string:
                        port_config = _parse_port_config_from_script(script_tag.string)
                        if port_config:
                            _LOGGER.info(f"Successfully fetched port config from {endpoint}")
                            break
            except Exception as e:
                _LOGGER.warning(f"Failed to fetch port config from {endpoint}: {e}")
                continue
        
        return port_config
        
    except Exception as e:
        _LOGGER.error(f"Exception in fetch_port_config: {str(e)}")
        return None

def _parse_port_config_from_script(script_text):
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
        _LOGGER.error(f"Error parsing port configuration: {str(e)}")
        return None

def set_port_state(ip, username, password, port, enabled):
    """Enable/disable specific port via HTTP POST."""
    session = requests.Session()
    data = {"logon": "Login", "username": username, "password": password}

    try:
        # Login to the switch
        login_response = session.post(f"http://{ip}/logon.cgi", data=data)
        if login_response.status_code != 200:
            _LOGGER.error(f"Login failed during port control: {login_response.status_code}")
            return False
        
        # Prepare control data
        control_data = {
            "Port": str(port),
            "Enable": "1" if enabled else "0"
        }
        
        # Try different port control endpoints
        control_endpoints = [
            "/port_control.cgi",
            "/PortCtrlRpm.htm",
            "/port_set.cgi"
        ]
        
        for endpoint in control_endpoints:
            try:
                response = session.post(f"http://{ip}{endpoint}", data=control_data)
                if response.status_code == 200:
                    _LOGGER.info(f"Successfully {'enabled' if enabled else 'disabled'} port {port}")
                    return True
            except Exception as e:
                _LOGGER.warning(f"Failed to control port {port} via {endpoint}: {e}")
                continue
        
        _LOGGER.error(f"Failed to control port {port} - no working endpoint found")
        return False
        
    except Exception as e:
        _LOGGER.error(f"Exception in set_port_state: {str(e)}")
        return False

def set_port_speed(ip, username, password, port, speed_mode):
    """Configure port speed and duplex settings."""
    session = requests.Session()
    data = {"logon": "Login", "username": username, "password": password}

    try:
        # Login to the switch
        login_response = session.post(f"http://{ip}/logon.cgi", data=data)
        if login_response.status_code != 200:
            _LOGGER.error(f"Login failed during port speed config: {login_response.status_code}")
            return False
        
        # Prepare speed configuration data
        speed_data = {
            "Port": str(port),
            "Speed": str(speed_mode),
            "Duplex": "Auto"  # Default duplex setting
        }
        
        # Try different speed control endpoints
        speed_endpoints = [
            "/port_speed.cgi",
            "/PortSpeedCtrlRpm.htm"
        ]
        
        for endpoint in speed_endpoints:
            try:
                response = session.post(f"http://{ip}{endpoint}", data=speed_data)
                if response.status_code == 200:
                    _LOGGER.info(f"Successfully configured port {port} speed to {speed_mode}")
                    return True
            except Exception as e:
                _LOGGER.warning(f"Failed to set port {port} speed via {endpoint}: {e}")
                continue
        
        _LOGGER.error(f"Failed to set port {port} speed - no working endpoint found")
        return False
        
    except Exception as e:
        _LOGGER.error(f"Exception in set_port_speed: {str(e)}")
        return False

