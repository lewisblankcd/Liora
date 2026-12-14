"""Sliding windows and buffering for temporal features"""

from collections import deque
from typing import Dict, List, Any
import logging

logger = logging.getLogger(__name__)


class SlidingWindow:
    """Fixed-size sliding window buffer"""

    def __init__(self, window_size: int = 10):
        self.window_size = window_size
        self.buffer = deque(maxlen=window_size)

    def append(self, value: float):
        """Add new value"""
        self.buffer.append(value)

    def get_buffer(self) -> List[float]:
        """Get current buffer contents"""
        return list(self.buffer)

    def is_full(self) -> bool:
        """Check if buffer is full"""
        return len(self.buffer) == self.window_size

    def clear(self):
        """Clear buffer"""
        self.buffer.clear()


class CircularBuffer:
    """Ring buffer for continuous streaming"""

    def __init__(self, capacity: int = 1000):
        self.capacity = capacity
        self.buffer = [None] * capacity
        self.index = 0
        self.full = False

    def append(self, item: Any):
        """Add item, overwrite if full"""
        self.buffer[self.index] = item
        self.index = (self.index + 1) % self.capacity
        if self.index == 0:
            self.full = True

    def get_all(self) -> List[Any]:
        """Get all items in chronological order"""
        if not self.full:
            return self.buffer[:self.index]
        return self.buffer[self.index:] + self.buffer[:self.index]
