import logging
import asyncio
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
)
from datetime import timedelta
from homeassistant.components.switch import SwitchEntity
from .const import (
    DOMAIN, CONF_IP, CONF_USERNAME, CONF_PASSWORD, 
    CONF_SCAN_INTERVAL, CONF_MTU, CONF_POE_MONITORING, 
    CONF_PORT_CONTROL, CONF_POE_SCAN_INTERVAL
)
from .tplink_monitor import (
    fetch_port_statistics, fetch_system_info, 
    fetch_poe_statistics, fetch_port_config
)

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities):
    """Set up TP-Link sensors from a config entry."""
    config = hass.data[DOMAIN][entry.entry_id]

    ip = config[CONF_IP]
    username = config[CONF_USERNAME]
    password = config[CONF_PASSWORD]
    scan_interval = config.get(CONF_SCAN_INTERVAL, 60)  # Default to 60s
    mtu = config.get(CONF_MTU, 1500)  # Default MTU
    poe_monitoring = config.get(CONF_POE_MONITORING, False)
    port_control = config.get(CONF_PORT_CONTROL, False)
    poe_scan_interval = config.get(CONF_POE_SCAN_INTERVAL, 30)

    coordinator = TPLinkCoordinator(hass, ip, username, password, scan_interval, mtu, poe_scan_interval)

    _LOGGER.debug("Fetching system info for device registration...")
    system_info = await hass.async_add_executor_job(fetch_system_info, ip, username, password)

    if not system_info or "mac_address" not in system_info:
        _LOGGER.error("⚠️ Failed to retrieve system info. Device will NOT be registered.")
        return

    _LOGGER.info(f"✅ System Info Retrieved: {system_info}")

    # Register the device in Home Assistant's device registry
    device_registry = dr.async_get(hass)
    device_entry = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, system_info["mac_address"])},
        manufacturer="TP-Link",
        name=f"TP-Link Switch ({system_info['device_model']})",
        model=system_info["device_model"],
        sw_version=system_info["firmware_version"],
        hw_version=system_info["hardware_version"],
        configuration_url=f"http://{system_info['ip_address']}",
    )

    _LOGGER.info(f"✅ Device registered: {device_entry.name}")

    # Wait for first coordinator update to get port data
    await coordinator.async_config_entry_first_refresh()

    # Dynamically detect available ports from the actual data
    available_ports = []
    if coordinator.data:
        available_ports = list(coordinator.data.keys())
        _LOGGER.info(f"🔍 Detected {len(available_ports)} ports: {sorted(available_ports)}")
    else:
        _LOGGER.warning("⚠️ No port data available, falling back to default 16 ports")
        available_ports = list(range(1, 17))  # Fallback to 16 ports

    # Create sensors only for detected/available ports
    sensors = [TplinkPortSensor(coordinator, port, system_info["mac_address"]) for port in available_ports]

    # Add PoE sensors if enabled
    if poe_monitoring:
        poe_coordinator = TPLinkPoECoordinator(hass, ip, username, password, poe_scan_interval)
        await poe_coordinator.async_config_entry_first_refresh()
        
        # Add PoE system sensors
        poe_sensors = [
            TPLinkPoETotalPowerSensor(poe_coordinator, system_info["mac_address"]),
            TPLinkPoEAvailablePowerSensor(poe_coordinator, system_info["mac_address"]),
            TPLinkPoEStatusSensor(poe_coordinator, system_info["mac_address"])
        ]
        
        # Add PoE port sensors for detected PoE ports
        if poe_coordinator.data and "poe_ports" in poe_coordinator.data:
            poe_ports = list(poe_coordinator.data["poe_ports"].keys())
            poe_port_sensors = [
                TPLinkPoEPortPowerSensor(poe_coordinator, port, system_info["mac_address"]) 
                for port in poe_ports
            ]
            poe_sensors.extend(poe_port_sensors)
            
        sensors.extend(poe_sensors)

    # Add port control switches if enabled
    if port_control:
        port_switches = [
            TPLinkPortControlSwitch(coordinator, port, system_info["mac_address"]) 
            for port in available_ports
        ]
        sensors.extend(port_switches)

    async_add_entities(sensors, True)

    _LOGGER.info(f"✅ Created {len(sensors)} sensors total")


class TPLinkCoordinator(DataUpdateCoordinator):
    """Fetch TP-Link switch data at a configured interval asynchronously."""

    def __init__(self, hass, ip, username, password, scan_interval, mtu, poe_scan_interval=30):
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name="TP-Link Bandwidth Monitor",
            update_interval=timedelta(seconds=scan_interval),
        )
        self.hass = hass
        self.ip = ip
        self.username = username
        self.password = password
        self.mtu = mtu
        self.poe_scan_interval = poe_scan_interval
        self.system_info = None
        self.detected_ports = set()  # Track detected ports

    async def _async_update_data(self):
        """Fetch latest switch statistics asynchronously using `requests`."""
        try:
            port_stats = await self.hass.async_add_executor_job(
                fetch_port_statistics, self.ip, self.username, self.password
            )
            
            # Track newly detected ports for logging
            if port_stats:
                new_ports = set(port_stats.keys()) - self.detected_ports
                if new_ports:
                    _LOGGER.info(f"🔍 New ports detected: {sorted(new_ports)}")
                    self.detected_ports.update(new_ports)
                    
        except Exception as e:
            _LOGGER.error(f"Error fetching port statistics: {e}")
            return None

        # Fetch system info only once
        if not self.system_info:
            try:
                _LOGGER.debug("Attempting to fetch system info...")
                self.system_info = await self.hass.async_add_executor_job(
                    fetch_system_info, self.ip, self.username, self.password
                )
                if not self.system_info:
                    _LOGGER.error("System info returned empty!")
                else:
                    _LOGGER.info(f"System Info Retrieved: {self.system_info}")
            except Exception as e:
                _LOGGER.error(f"Error fetching system info: {e}")
                self.system_info = None  # Explicitly set to None on failure

        return port_stats


class TPLinkPoECoordinator(DataUpdateCoordinator):
    """Fetch PoE data at a separate interval."""

    def __init__(self, hass, ip, username, password, poe_scan_interval):
        """Initialize the PoE coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name="TP-Link PoE Monitor",
            update_interval=timedelta(seconds=poe_scan_interval),
        )
        self.hass = hass
        self.ip = ip
        self.username = username
        self.password = password

    async def _async_update_data(self):
        """Fetch PoE data asynchronously."""
        try:
            poe_data = await self.hass.async_add_executor_job(
                fetch_poe_statistics, self.ip, self.username, self.password
            )
            return poe_data
        except Exception as e:
            _LOGGER.error(f"Error fetching PoE statistics: {e}")
            return None


class TplinkPortSensor(CoordinatorEntity, Entity):
    """Representation of a TP-Link Switch Port Sensor."""

    def __init__(self, coordinator, port, device_mac):
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._port = port
        self._device_mac = device_mac  # Link this port to the device MAC
        self._attr_name = f"Port {port} Bandwidth"
        self._prev_rx_good = None
        self._prev_tx_good = None
        self._rx_mbps = 0
        self._tx_mbps = 0
        self._attr_unit_of_measurement = "Mbps"
        self._attr_device_class = "data_rate"
        self._attr_state_class = "measurement"

    @property
    def unique_id(self):
        """Return a unique ID for this sensor."""
        return f"{self._device_mac}_port_{self._port}"

    @property
    def device_info(self) -> DeviceInfo:
        """Return device information for the TP-Link switch."""
        system_info = self.coordinator.system_info

        if not system_info:
            _LOGGER.warning("⚠️ System Info is missing, device will not be registered.")
            return None

        return DeviceInfo(
            identifiers={(DOMAIN, self._device_mac)},  # Use device MAC for linking
            name="TP-Link Smart Switch",
            manufacturer="TP-Link",
            model=system_info["device_model"],
            sw_version=system_info["firmware_version"],
            hw_version=system_info["hardware_version"],
            connections={(("mac", self._device_mac))},
            configuration_url=f"http://{system_info['ip_address']}",
        )

    @property
    def available(self):
        """Return True if the port data is available."""
        return (
            self.coordinator.data is not None 
            and self._port in self.coordinator.data
        )

    @property
    def state(self):
        """Return the calculated bandwidth in Mbps."""
        data = self.coordinator.data
        if not data or self._port not in data:
            return 0

        # Get current packet count
        rx_good = data[self._port]["rx_good"]
        tx_good = data[self._port]["tx_good"]

        # Use the polling interval for time_diff
        time_diff = self.coordinator.update_interval.total_seconds()

        if self._prev_rx_good is None or self._prev_tx_good is None:
            self._prev_rx_good = rx_good
            self._prev_tx_good = tx_good
            return 0  # No bandwidth calculation yet

        # Calculate bandwidth
        mtu = self.coordinator.mtu
        self._rx_mbps = (rx_good - self._prev_rx_good) * mtu * 8 / (time_diff * 1e6)
        self._tx_mbps = (tx_good - self._prev_tx_good) * mtu * 8 / (time_diff * 1e6)

        self._prev_rx_good = rx_good
        self._prev_tx_good = tx_good

        return round(self._rx_mbps + self._tx_mbps, 2)

    @property
    def extra_state_attributes(self):
        """Return additional switch statistics."""
        data = self.coordinator.data
        if not data or self._port not in data:
            return {}

        return {
            "state": data[self._port]["state"],
            "link_status": data[self._port]["link_status"],
            "rx_good": data[self._port]["rx_good"],
            "tx_good": data[self._port]["tx_good"],
            "rx_bad": data[self._port]["rx_bad"],
            "tx_bad": data[self._port]["rx_bad"],
            "rx_mbps": round(self._rx_mbps, 2),
            "tx_mbps": round(self._tx_mbps, 2),
        }


class TPLinkPoEPortSensor(CoordinatorEntity, Entity):
    """PoE power monitoring for specific port."""

    def __init__(self, coordinator, port, device_mac):
        """Initialize PoE sensor."""
        super().__init__(coordinator)
        self._port = port
        self._device_mac = device_mac
        self._attr_name = f"Port {port} PoE Power"
        self._attr_unit_of_measurement = "W"
        self._attr_device_class = "power"
        self._attr_state_class = "measurement"

    @property
    def unique_id(self):
        """Return a unique ID for this sensor."""
        return f"{self._device_mac}_port_{self._port}_poe_power"

    @property
    def device_info(self) -> DeviceInfo:
        """Return device information."""
        return DeviceInfo(
            identifiers={(DOMAIN, self._device_mac)},
            name="TP-Link Smart Switch",
            manufacturer="TP-Link",
        )

    @property
    def available(self):
        """Return True if PoE data is available."""
        return (
            self.coordinator.data is not None 
            and "poe_ports" in self.coordinator.data
            and self._port in self.coordinator.data["poe_ports"]
        )

    @property
    def state(self):
        """Return the power consumption in watts."""
        if not self.available:
            return 0

        poe_port_data = self.coordinator.data["poe_ports"][self._port]
        return round(poe_port_data.get("power_consumption", 0.0), 2)

    @property
    def extra_state_attributes(self):
        """Return additional PoE port attributes."""
        if not self.available:
            return {}

        poe_port_data = self.coordinator.data["poe_ports"][self._port]
        return {
            "poe_enabled": poe_port_data.get("poe_enabled", False),
            "poe_status": poe_port_data.get("poe_status", "Unknown"),
            "poe_class": poe_port_data.get("poe_class", 0),
            "voltage": poe_port_data.get("voltage", 0.0),
            "current": round(poe_port_data.get("current", 0.0), 3),
            "max_power": poe_port_data.get("max_power", 0.0),
        }


class TPLinkPoEPortPowerSensor(TPLinkPoEPortSensor):
    """PoE power sensor for specific port."""

    pass  # Inherits all functionality from base class


class TPLinkPoETotalPowerSensor(CoordinatorEntity, Entity):
    """Total PoE power consumption sensor."""

    def __init__(self, coordinator, device_mac):
        """Initialize total PoE power sensor."""
        super().__init__(coordinator)
        self._device_mac = device_mac
        self._attr_name = "Total PoE Power"
        self._attr_unit_of_measurement = "W"
        self._attr_device_class = "power"
        self._attr_state_class = "measurement"

    @property
    def unique_id(self):
        """Return a unique ID for this sensor."""
        return f"{self._device_mac}_total_poe_power"

    @property
    def device_info(self) -> DeviceInfo:
        """Return device information."""
        return DeviceInfo(
            identifiers={(DOMAIN, self._device_mac)},
            name="TP-Link Smart Switch",
            manufacturer="TP-Link",
        )

    @property
    def available(self):
        """Return True if PoE system data is available."""
        return (
            self.coordinator.data is not None 
            and "poe_system" in self.coordinator.data
        )

    @property
    def state(self):
        """Return the total consumed power in watts."""
        if not self.available:
            return 0

        return round(self.coordinator.data["poe_system"].get("consumed_power", 0.0), 2)


class TPLinkPoEAvailablePowerSensor(CoordinatorEntity, Entity):
    """Available PoE power budget sensor."""

    def __init__(self, coordinator, device_mac):
        """Initialize available PoE power sensor."""
        super().__init__(coordinator)
        self._device_mac = device_mac
        self._attr_name = "Available PoE Power"
        self._attr_unit_of_measurement = "W"
        self._attr_device_class = "power"
        self._attr_state_class = "measurement"

    @property
    def unique_id(self):
        """Return a unique ID for this sensor."""
        return f"{self._device_mac}_available_poe_power"

    @property
    def device_info(self) -> DeviceInfo:
        """Return device information."""
        return DeviceInfo(
            identifiers={(DOMAIN, self._device_mac)},
            name="TP-Link Smart Switch",
            manufacturer="TP-Link",
        )

    @property
    def available(self):
        """Return True if PoE system data is available."""
        return (
            self.coordinator.data is not None 
            and "poe_system" in self.coordinator.data
        )

    @property
    def state(self):
        """Return the available power in watts."""
        if not self.available:
            return 0

        return round(self.coordinator.data["poe_system"].get("available_power", 0.0), 2)


class TPLinkPoEStatusSensor(CoordinatorEntity, Entity):
    """PoE system status sensor."""

    def __init__(self, coordinator, device_mac):
        """Initialize PoE status sensor."""
        super().__init__(coordinator)
        self._device_mac = device_mac
        self._attr_name = "PoE System Status"
        self._attr_icon = "mdi:power-plug"

    @property
    def unique_id(self):
        """Return a unique ID for this sensor."""
        return f"{self._device_mac}_poe_status"

    @property
    def device_info(self) -> DeviceInfo:
        """Return device information."""
        return DeviceInfo(
            identifiers={(DOMAIN, self._device_mac)},
            name="TP-Link Smart Switch",
            manufacturer="TP-Link",
        )

    @property
    def available(self):
        """Return True if PoE system data is available."""
        return (
            self.coordinator.data is not None 
            and "poe_system" in self.coordinator.data
        )

    @property
    def state(self):
        """Return PoE system status."""
        if not self.available:
            return "Unknown"

        poe_system = self.coordinator.data["poe_system"]
        
        # Determine overall status
        if "poe_ports" in self.coordinator.data:
            poe_ports = self.coordinator.data["poe_ports"]
            total_ports = len(poe_ports)
            active_ports = sum(1 for port_data in poe_ports.values() if port_data.get("poe_enabled", False))
            
            if active_ports == 0:
                return "No PoE Devices"
            elif active_ports == total_ports:
                return "All Ports Active"
            else:
                return f"{active_ports}/{total_ports} Ports Active"
        
        return "System Active"

    @property
    def extra_state_attributes(self):
        """Return additional PoE system attributes."""
        if not self.available:
            return {}

        poe_system = self.coordinator.data["poe_system"]
        return {
            "total_power_budget": poe_system.get("total_power_budget", 0.0),
            "consumed_power": poe_system.get("consumed_power", 0.0),
            "available_power": poe_system.get("available_power", 0.0),
            "poe_ports_count": poe_system.get("poe_ports_count", 0),
            "power_management": poe_system.get("power_management", "Unknown"),
        }


class TPLinkPortControlSwitch(CoordinatorEntity, SwitchEntity):
    """Port enable/disable control switch."""

    def __init__(self, coordinator, port, device_mac):
        """Initialize port control switch."""
        super().__init__(coordinator)
        self._port = port
        self._device_mac = device_mac
        self._attr_name = f"Port {port} Control"
        self._attr_icon = "mdi:ethernet"

    @property
    def unique_id(self):
        """Return a unique ID for this switch."""
        return f"{self._device_mac}_port_{self._port}_control"

    @property
    def device_info(self) -> DeviceInfo:
        """Return device information."""
        # We don't have system_info in the port control coordinator
        # So we'll get it from the main coordinator if available
        coordinator_system_info = getattr(self.coordinator, 'system_info', None)
        
        if coordinator_system_info:
            return DeviceInfo(
                identifiers={(DOMAIN, self._device_mac)},
                name="TP-Link Smart Switch",
                manufacturer="TP-Link",
                model=coordinator_system_info.get("device_model", "Unknown"),
                sw_version=coordinator_system_info.get("firmware_version", "Unknown"),
                connections={(("mac", self._device_mac))},
                configuration_url=f"http://{coordinator_system_info.get('ip_address', '')}",
            )
        
        return DeviceInfo(
            identifiers={(DOMAIN, self._device_mac)},
            name="TP-Link Smart Switch",
            manufacturer="TP-Link",
        )

    @property
    def available(self):
        """Return True if port data is available."""
        return (
            self.coordinator.data is not None 
            and self._port in self.coordinator.data
        )

    @property
    def is_on(self):
        """Return True if port is enabled."""
        if not self.available:
            return None

        port_data = self.coordinator.data[self._port]
        return port_data.get("state", "Disabled") == "Enabled"

    async def async_turn_on(self):
        """Enable the port."""
        from .tplink_monitor import set_port_state
        
        try:
            ip = getattr(self.coordinator, 'ip', '')
            username = getattr(self.coordinator, 'username', '')
            password = getattr(self.coordinator, 'password', '')
            
            success = await self.hass.async_add_executor_job(
                set_port_state, ip, username, password, self._port, True
            )
            
            if success:
                _LOGGER.info(f"Successfully enabled port {self._port}")
                # Update the state
                await self.coordinator.async_request_refresh()
            else:
                _LOGGER.error(f"Failed to enable port {self._port}")
                
        except Exception as e:
            _LOGGER.error(f"Error enabling port {self._port}: {e}")

    async def async_turn_off(self):
        """Disable the port."""
        from .tplink_monitor import set_port_state
        
        try:
            ip = getattr(self.coordinator, 'ip', '')
            username = getattr(self.coordinator, 'username', '')
            password = getattr(self.coordinator, 'password', '')
            
            success = await self.hass.async_add_executor_job(
                set_port_state, ip, username, password, self._port, False
            )
            
            if success:
                _LOGGER.info(f"Successfully disabled port {self._port}")
                # Update the state
                await self.coordinator.async_request_refresh()
            else:
                _LOGGER.error(f"Failed to disable port {self._port}")
                
        except Exception as e:
            _LOGGER.error(f"Error disabling port {self._port}: {e}")