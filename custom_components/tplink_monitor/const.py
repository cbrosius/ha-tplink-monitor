DOMAIN = "tplink_monitor"
DEFAULT_SCAN_INTERVAL = 15  # Default polling interval (seconds)
DEFAULT_MTU = 1500  # Default Ethernet frame size
DEFAULT_POE_SCAN_INTERVAL = 30  # PoE data updates less frequently
DEFAULT_PORT_CONTROL_TIMEOUT = 10  # Timeout for control operations

# Configuration options
CONF_IP = "ip"
CONF_USERNAME = "username"
CONF_PASSWORD = "password"
CONF_SCAN_INTERVAL = "scan_interval"
CONF_MTU = "mtu"
CONF_POE_MONITORING = "poe_monitoring"
CONF_PORT_CONTROL = "port_control"
CONF_POE_SCAN_INTERVAL = "poe_scan_interval"
CONF_PORT_CONTROL_TIMEOUT = "port_control_timeout"

# PoE Status Constants
POE_STATUS_DELIVERING = "Delivering"
POE_STATUS_FAULT = "Fault"
POE_STATUS_DISABLED = "Disabled"
POE_STATUS_OVERLOAD = "Overload"

# Port Control Constants
TP_PORT_STATE = {0: 'Disabled', 1: 'Enabled'}
TP_PORT_SPEED = {
    0: "Auto",
    1: "10M Half",
    2: "10M Full",
    3: "100M Half",
    4: "100M Full",
    5: "1000M Full"
}
