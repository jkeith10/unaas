"""
Message bus system for UNAAS inter-agent communication.

This module provides a robust message passing system that enables reliable
communication between agents with features like message routing, delivery
guarantees, and failure handling.
"""

import asyncio
import json
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Callable, Awaitable
from uuid import uuid4

import redis.asyncio as redis
from pydantic import BaseModel, Field

from ..core.config import get_settings
from ..core.exceptions import (
    CommunicationError,
    MessageDeliveryError,
    MessageFormatError,
)
from ..core.logging import get_logger


class MessagePriority(Enum):
    """Message priority levels."""
    LOW = 0
    NORMAL = 1
    HIGH = 2
    CRITICAL = 3


class MessageStatus(Enum):
    """Message status enumeration."""
    PENDING = "pending"
    SENT = "sent"
    DELIVERED = "delivered"
    PROCESSED = "processed"
    FAILED = "failed"
    EXPIRED = "expired"


class Message(BaseModel):
    """Message model for inter-agent communication."""
    
    id: str = Field(default_factory=lambda: str(uuid4()))
    sender_id: str
    receiver_id: str
    message_type: str
    content: Dict[str, Any] = Field(default_factory=dict)
    priority: MessagePriority = MessagePriority.NORMAL
    status: MessageStatus = MessageStatus.PENDING
    created_at: datetime = Field(default_factory=datetime.utcnow)
    sent_at: Optional[datetime] = None
    delivered_at: Optional[datetime] = None
    processed_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    retry_count: int = 0
    max_retries: int = 3
    correlation_id: Optional[str] = None
    reply_to: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    
    def is_expired(self) -> bool:
        """Check if message has expired."""
        if self.expires_at:
            return datetime.utcnow() > self.expires_at
        return False
    
    def can_retry(self) -> bool:
        """Check if message can be retried."""
        return self.retry_count < self.max_retries and not self.is_expired()


class MessageHandler:
    """Base class for message handlers."""
    
    def __init__(self, message_type: str, handler_func: Callable[[Message], Awaitable[None]]):
        self.message_type = message_type
        self.handler_func = handler_func
    
    async def handle(self, message: Message):
        """Handle a message."""
        await self.handler_func(message)


class MessageBus:
    """
    Message bus for inter-agent communication.
    
    Provides reliable message passing between agents with features like:
    - Message routing and delivery
    - Priority-based message handling
    - Retry mechanisms for failed deliveries
    - Message persistence and recovery
    - Broadcast and multicast capabilities
    """
    
    def __init__(self, redis_url: Optional[str] = None):
        self.settings = get_settings()
        self.logger = get_logger(__name__)
        
        # Redis connection for message persistence
        self.redis_url = redis_url or self.settings.get_redis_url()
        self.redis_client: Optional[redis.Redis] = None
        
        # Agent registry
        self.agents: Dict[str, Any] = {}  # agent_id -> agent instance
        self.agent_subscriptions: Dict[str, Set[str]] = {}  # agent_id -> message_types
        
        # Message handlers
        self.message_handlers: Dict[str, List[MessageHandler]] = {}
        
        # Message queues
        self.message_queues: Dict[str, List[Message]] = {}  # agent_id -> messages
        self.pending_messages: Dict[str, Message] = {}  # message_id -> message
        
        # Background tasks
        self._message_processor_task: Optional[asyncio.Task] = None
        self._retry_processor_task: Optional[asyncio.Task] = None
        self._cleanup_task: Optional[asyncio.Task] = None
        self._shutdown_event = asyncio.Event()
        
        # Synchronization
        self._message_lock = asyncio.Lock()
        self._agent_lock = asyncio.Lock()
    
    async def start(self):
        """Start the message bus."""
        # Initialize Redis connection
        self.redis_client = redis.from_url(self.redis_url)
        
        try:
            await self.redis_client.ping()
            self.logger.info("Connected to Redis for message persistence")
        except Exception as e:
            self.logger.warning(f"Redis connection failed: {e}, using in-memory storage")
            self.redis_client = None
        
        # Start background tasks
        self._message_processor_task = asyncio.create_task(self._message_processor_loop())
        self._retry_processor_task = asyncio.create_task(self._retry_processor_loop())
        self._cleanup_task = asyncio.create_task(self._cleanup_loop())
        
        self.logger.info("Message bus started")
    
    async def stop(self):
        """Stop the message bus."""
        self._shutdown_event.set()
        
        # Cancel background tasks
        if self._message_processor_task:
            self._message_processor_task.cancel()
        if self._retry_processor_task:
            self._retry_processor_task.cancel()
        if self._cleanup_task:
            self._cleanup_task.cancel()
        
        # Wait for tasks to complete
        await asyncio.gather(
            self._message_processor_task,
            self._retry_processor_task,
            self._cleanup_task,
            return_exceptions=True
        )
        
        # Close Redis connection
        if self.redis_client:
            await self.redis_client.close()
        
        self.logger.info("Message bus stopped")
    
    async def register_agent(self, agent):
        """Register an agent with the message bus."""
        async with self._agent_lock:
            self.agents[agent.agent_id] = agent
            self.message_queues[agent.agent_id] = []
            self.agent_subscriptions[agent.agent_id] = set()
        
        self.logger.info(f"Agent registered: {agent.agent_id}")
    
    async def unregister_agent(self, agent_id: str):
        """Unregister an agent from the message bus."""
        async with self._agent_lock:
            if agent_id in self.agents:
                del self.agents[agent_id]
            if agent_id in self.message_queues:
                del self.message_queues[agent_id]
            if agent_id in self.agent_subscriptions:
                del self.agent_subscriptions[agent_id]
        
        self.logger.info(f"Agent unregistered: {agent_id}")
    
    async def subscribe(self, agent_id: str, message_types: List[str]):
        """Subscribe an agent to specific message types."""
        async with self._agent_lock:
            if agent_id not in self.agent_subscriptions:
                self.agent_subscriptions[agent_id] = set()
            
            self.agent_subscriptions[agent_id].update(message_types)
        
        self.logger.debug(f"Agent {agent_id} subscribed to: {message_types}")
    
    async def unsubscribe(self, agent_id: str, message_types: List[str]):
        """Unsubscribe an agent from specific message types."""
        async with self._agent_lock:
            if agent_id in self.agent_subscriptions:
                self.agent_subscriptions[agent_id].difference_update(message_types)
        
        self.logger.debug(f"Agent {agent_id} unsubscribed from: {message_types}")
    
    async def send_message(self, message: Message) -> str:
        """Send a message to a specific agent."""
        # Validate message
        await self._validate_message(message)
        
        # Set message timestamps
        message.sent_at = datetime.utcnow()
        if not message.expires_at:
            message.expires_at = datetime.utcnow() + timedelta(hours=24)
        
        # Store message
        await self._store_message(message)
        
        async with self._message_lock:
            # Add to pending messages
            self.pending_messages[message.id] = message
            
            # Add to receiver's queue
            if message.receiver_id in self.message_queues:
                self.message_queues[message.receiver_id].append(message)
                # Sort by priority
                self.message_queues[message.receiver_id].sort(
                    key=lambda m: m.priority.value, reverse=True
                )
            else:
                # Receiver not registered, store for later delivery
                self.logger.warning(f"Receiver {message.receiver_id} not registered")
        
        self.logger.debug(
            f"Message sent: {message.id} from {message.sender_id} to {message.receiver_id}"
        )
        
        return message.id
    
    async def broadcast_message(self, message: Message, exclude_sender: bool = True) -> List[str]:
        """Broadcast a message to all registered agents."""
        message_ids = []
        
        async with self._agent_lock:
            for agent_id in self.agents.keys():
                if exclude_sender and agent_id == message.sender_id:
                    continue
                
                # Create a copy of the message for each recipient
                broadcast_message = message.copy()
                broadcast_message.id = str(uuid4())
                broadcast_message.receiver_id = agent_id
                
                message_id = await self.send_message(broadcast_message)
                message_ids.append(message_id)
        
        self.logger.info(f"Message broadcast to {len(message_ids)} agents")
        return message_ids
    
    async def multicast_message(self, message: Message, receiver_ids: List[str]) -> List[str]:
        """Send a message to multiple specific agents."""
        message_ids = []
        
        for receiver_id in receiver_ids:
            # Create a copy of the message for each recipient
            multicast_message = message.copy()
            multicast_message.id = str(uuid4())
            multicast_message.receiver_id = receiver_id
            
            message_id = await self.send_message(multicast_message)
            message_ids.append(message_id)
        
        self.logger.info(f"Message multicast to {len(receiver_ids)} agents")
        return message_ids
    
    async def get_message_status(self, message_id: str) -> Optional[MessageStatus]:
        """Get the status of a specific message."""
        if message_id in self.pending_messages:
            return self.pending_messages[message_id].status
        
        # Check Redis if available
        if self.redis_client:
            try:
                message_data = await self.redis_client.get(f"message:{message_id}")
                if message_data:
                    message = Message.parse_raw(message_data)
                    return message.status
            except Exception as e:
                self.logger.exception(f"Error retrieving message status: {e}")
        
        return None
    
    async def register_handler(self, message_type: str, handler_func: Callable[[Message], Awaitable[None]]):
        """Register a message handler for a specific message type."""
        if message_type not in self.message_handlers:
            self.message_handlers[message_type] = []
        
        handler = MessageHandler(message_type, handler_func)
        self.message_handlers[message_type].append(handler)
        
        self.logger.debug(f"Handler registered for message type: {message_type}")
    
    async def _validate_message(self, message: Message):
        """Validate a message before sending."""
        if not message.sender_id:
            raise MessageFormatError("Message sender_id is required")
        
        if not message.receiver_id:
            raise MessageFormatError("Message receiver_id is required")
        
        if not message.message_type:
            raise MessageFormatError("Message type is required")
        
        if message.is_expired():
            raise MessageFormatError("Message has already expired")
    
    async def _store_message(self, message: Message):
        """Store message for persistence."""
        if self.redis_client:
            try:
                await self.redis_client.setex(
                    f"message:{message.id}",
                    86400,  # 24 hours TTL
                    message.json()
                )
            except Exception as e:
                self.logger.exception(f"Error storing message: {e}")
    
    async def _message_processor_loop(self):
        """Background loop for processing messages."""
        while not self._shutdown_event.is_set():
            try:
                await self._process_messages()
                await asyncio.sleep(0.1)  # Brief pause between processing cycles
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.exception(f"Message processor error: {e}")
                await asyncio.sleep(1)
    
    async def _process_messages(self):
        """Process pending messages."""
        async with self._message_lock:
            for agent_id, message_queue in self.message_queues.items():
                if not message_queue:
                    continue
                
                # Get agent instance
                agent = self.agents.get(agent_id)
                if not agent:
                    continue
                
                # Process messages in priority order
                messages_to_remove = []
                for message in message_queue[:]:  # Copy to avoid modification during iteration
                    try:
                        # Check if message has expired
                        if message.is_expired():
                            message.status = MessageStatus.EXPIRED
                            messages_to_remove.append(message)
                            continue
                        
                        # Deliver message to agent
                        await agent.handle_message(message)
                        
                        # Mark as delivered
                        message.status = MessageStatus.DELIVERED
                        message.delivered_at = datetime.utcnow()
                        
                        # Process with registered handlers
                        await self._process_message_handlers(message)
                        
                        # Mark as processed
                        message.status = MessageStatus.PROCESSED
                        message.processed_at = datetime.utcnow()
                        
                        messages_to_remove.append(message)
                        
                        self.logger.debug(f"Message processed: {message.id}")
                    
                    except Exception as e:
                        message.status = MessageStatus.FAILED
                        message.retry_count += 1
                        
                        self.logger.exception(
                            f"Message processing failed: {message.id}, error: {e}"
                        )
                        
                        if not message.can_retry():
                            messages_to_remove.append(message)
                
                # Remove processed/failed messages
                for message in messages_to_remove:
                    if message in message_queue:
                        message_queue.remove(message)
                    
                    # Remove from pending if completed
                    if message.status in [MessageStatus.PROCESSED, MessageStatus.EXPIRED]:
                        if message.id in self.pending_messages:
                            del self.pending_messages[message.id]
    
    async def _process_message_handlers(self, message: Message):
        """Process message with registered handlers."""
        handlers = self.message_handlers.get(message.message_type, [])
        
        for handler in handlers:
            try:
                await handler.handle(message)
            except Exception as e:
                self.logger.exception(
                    f"Message handler error: {handler.message_type}, error: {e}"
                )
    
    async def _retry_processor_loop(self):
        """Background loop for retrying failed messages."""
        while not self._shutdown_event.is_set():
            try:
                await self._retry_failed_messages()
                await asyncio.sleep(5)  # Check every 5 seconds
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.exception(f"Retry processor error: {e}")
                await asyncio.sleep(10)
    
    async def _retry_failed_messages(self):
        """Retry failed messages that can be retried."""
        async with self._message_lock:
            for message in list(self.pending_messages.values()):
                if message.status == MessageStatus.FAILED and message.can_retry():
                    # Reset message status for retry
                    message.status = MessageStatus.PENDING
                    
                    # Add back to receiver's queue
                    if message.receiver_id in self.message_queues:
                        self.message_queues[message.receiver_id].append(message)
                        self.message_queues[message.receiver_id].sort(
                            key=lambda m: m.priority.value, reverse=True
                        )
                    
                    self.logger.info(f"Message queued for retry: {message.id}")
    
    async def _cleanup_loop(self):
        """Background loop for cleaning up expired messages."""
        while not self._shutdown_event.is_set():
            try:
                await self._cleanup_expired_messages()
                await asyncio.sleep(60)  # Check every minute
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.exception(f"Cleanup processor error: {e}")
                await asyncio.sleep(60)
    
    async def _cleanup_expired_messages(self):
        """Clean up expired messages."""
        async with self._message_lock:
            expired_message_ids = []
            
            for message_id, message in self.pending_messages.items():
                if message.is_expired():
                    message.status = MessageStatus.EXPIRED
                    expired_message_ids.append(message_id)
            
            # Remove expired messages
            for message_id in expired_message_ids:
                del self.pending_messages[message_id]
            
            if expired_message_ids:
                self.logger.info(f"Cleaned up {len(expired_message_ids)} expired messages")
    
    async def get_statistics(self) -> Dict[str, Any]:
        """Get message bus statistics."""
        async with self._message_lock:
            total_pending = len(self.pending_messages)
            total_queued = sum(len(queue) for queue in self.message_queues.values())
            
            status_counts = {}
            for message in self.pending_messages.values():
                status = message.status.value
                status_counts[status] = status_counts.get(status, 0) + 1
        
        async with self._agent_lock:
            total_agents = len(self.agents)
        
        return {
            "total_agents": total_agents,
            "total_pending_messages": total_pending,
            "total_queued_messages": total_queued,
            "message_status_counts": status_counts,
            "redis_connected": self.redis_client is not None,
        }


# Global message bus instance
message_bus = MessageBus()


def get_message_bus() -> MessageBus:
    """Get global message bus instance."""
    return message_bus

