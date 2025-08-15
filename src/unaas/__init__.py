"""
UNAAS - Unbreakable Non-Amnesia Agent System

A next-generation autonomous AI agent framework designed to overcome the fundamental 
limitations of current AI agent implementations through hierarchical multi-agent 
architecture, persistent memory, and advanced self-correction capabilities.
"""

__version__ = "1.0.0"
__author__ = "Manus AI"
__email__ = "ai@manus.com"
__license__ = "MIT"

from .core.config import Settings
from .core.exceptions import UNAASException
from .agents.conductor import ConductorAgent
from .agents.base import BaseAgent
from .memory.manager import MemoryManager
from .communication.message_bus import MessageBus

__all__ = [
    "Settings",
    "UNAASException", 
    "ConductorAgent",
    "BaseAgent",
    "MemoryManager",
    "MessageBus",
]

