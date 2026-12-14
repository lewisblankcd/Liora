"""Synchronization and timestamping utilities"""

from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class TimeSync:
    """Time synchronization across multiple sensors"""

    def __init__(self):
        self.reference_time = None

    def set_reference(self):
        """Set reference time"""
        self.reference_time = datetime.now()

    def get_elapsed(self) -> float:
        """Get elapsed time in seconds since reference"""
        if self.reference_time is None:
            self.set_reference()
            return 0.0
        return (datetime.now() - self.reference_time).total_seconds()

    def reset(self):
        """Reset reference time"""
        self.reference_time = None


class TimestampedValue:
    """Value with timestamp for ordering"""

    def __init__(self, value: float, timestamp: float = None):
        self.value = value
        self.timestamp = timestamp or datetime.now().timestamp()

    def __repr__(self):
        return f"TimestampedValue({self.value}, {self.timestamp})"
