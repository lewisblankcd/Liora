"""Dashboard configuration and API mode management"""

import json
import logging
from pathlib import Path
from typing import Dict, Any

logger = logging.getLogger(__name__)


class DashboardConfig:
    """Manage dashboard configuration including API mode switching"""

    def __init__(self, config_file: str = "dashboard/config.json"):
        self.config_file = Path(config_file)
        self.config_file.parent.mkdir(parents=True, exist_ok=True)
        self.settings = self._load_config()

    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from file or create defaults"""
        if self.config_file.exists():
            try:
                with open(self.config_file, 'r') as f:
                    return json.load(f)
            except Exception as e:
                logger.warning(f"Failed to load config: {e}, using defaults")

        return self._get_defaults()

    def _get_defaults(self) -> Dict[str, Any]:
        """Get default configuration"""
        return {
            "api_mode": "synthetic",  # synthetic or real_sensors
            "data_source": "system_orchestrator",
            "api_host": "localhost",
            "api_port": 8000,
            "auto_switch_on_startup": False,
            "telemetry_refresh_interval_ms": 100,
            "features": {
                "show_help": True,
                "show_instructions": True,
                "show_api_mode_switcher": True,
                "show_telemetry_debug": False
            },
            "api_endpoints": {
                "telemetry": "/api/telemetry",
                "health": "/health",
                "config_status": "/api/config/status",
                "config_switch": "/api/config/switch",
                "rul_summary": "/api/rul/summary",
                "help_instructions": "/api/help/instructions"
            }
        }

    def save_config(self):
        """Save configuration to file"""
        try:
            with open(self.config_file, 'w') as f:
                json.dump(self.settings, f, indent=2)
            logger.info(f"Config saved to {self.config_file}")
        except Exception as e:
            logger.error(f"Failed to save config: {e}")

    def get(self, key: str, default: Any = None) -> Any:
        """Get configuration value"""
        keys = key.split('.')
        value = self.settings
        for k in keys:
            value = value.get(k, default) if isinstance(value, dict) else default
        return value

    def set(self, key: str, value: Any):
        """Set configuration value"""
        keys = key.split('.')
        config = self.settings
        for k in keys[:-1]:
            config = config.setdefault(k, {})
        config[keys[-1]] = value
        self.save_config()

    def switch_api_mode(self, mode: str) -> bool:
        """Switch API mode and save"""
        if mode not in ["synthetic", "real_sensors"]:
            logger.error(f"Invalid API mode: {mode}")
            return False

        self.set("api_mode", mode)
        logger.info(f"API mode switched to: {mode}")
        return True

    def get_api_url(self, endpoint: str) -> str:
        """Get full API URL for an endpoint"""
        host = self.get("api_host", "localhost")
        port = self.get("api_port", 8000)
        endpoints = self.get("api_endpoints", {})
        path = endpoints.get(endpoint, endpoint)
        return f"http://{host}:{port}{path}"


# Global config instance
_dashboard_config = None


def get_dashboard_config() -> DashboardConfig:
    """Get or create global dashboard config"""
    global _dashboard_config
    if _dashboard_config is None:
        _dashboard_config = DashboardConfig()
    return _dashboard_config
