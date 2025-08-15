"""
Database infrastructure for UNAAS.

This module provides comprehensive database management including connection pooling,
migrations, and ORM models for the UNAAS system.
"""

import asyncio
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime
from typing import Any, AsyncGenerator, Dict, Generator, List, Optional, Type, TypeVar
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    Integer,
    String,
    Text,
    JSON,
    ForeignKey,
    Index,
    UniqueConstraint,
    create_engine,
    event,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import Session, relationship, sessionmaker
from sqlalchemy.pool import QueuePool
from sqlalchemy.sql import func

from .config import get_settings
from .exceptions import DatabaseError, DatabaseConnectionError, DatabaseQueryError
from .logging import get_logger

logger = get_logger(__name__)

# Base model class
Base = declarative_base()

# Type variable for model classes
ModelType = TypeVar("ModelType", bound=Base)


class BaseModel(Base):
    """Base model class with common fields and methods."""
    
    __abstract__ = True
    
    id = Column(String, primary_key=True, default=lambda: str(uuid4()))
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert model instance to dictionary."""
        return {
            column.name: getattr(self, column.name)
            for column in self.__table__.columns
        }
    
    def update(self, **kwargs):
        """Update model instance with provided values."""
        for key, value in kwargs.items():
            if hasattr(self, key):
                setattr(self, key, value)
        self.updated_at = datetime.utcnow()


# Agent Models
class Agent(BaseModel):
    """Agent model for storing agent information."""
    
    __tablename__ = "agents"
    
    name = Column(String(255), nullable=False)
    type = Column(String(100), nullable=False)
    status = Column(String(50), default="inactive", nullable=False)
    capabilities = Column(JSON, default=list)
    configuration = Column(JSON, default=dict)
    last_heartbeat = Column(DateTime)
    metadata = Column(JSON, default=dict)
    
    # Relationships
    tasks = relationship("Task", back_populates="agent")
    
    __table_args__ = (
        Index("idx_agent_type", "type"),
        Index("idx_agent_status", "status"),
        Index("idx_agent_heartbeat", "last_heartbeat"),
    )


class Task(BaseModel):
    """Task model for storing task information."""
    
    __tablename__ = "tasks"
    
    agent_id = Column(String, ForeignKey("agents.id"), nullable=False)
    parent_task_id = Column(String, ForeignKey("tasks.id"), nullable=True)
    type = Column(String(100), nullable=False)
    status = Column(String(50), default="pending", nullable=False)
    priority = Column(Integer, default=0)
    input_data = Column(JSON, default=dict)
    output_data = Column(JSON, default=dict)
    error_data = Column(JSON, default=dict)
    started_at = Column(DateTime)
    completed_at = Column(DateTime)
    retry_count = Column(Integer, default=0)
    max_retries = Column(Integer, default=3)
    timeout_seconds = Column(Integer, default=300)
    metadata = Column(JSON, default=dict)
    
    # Relationships
    agent = relationship("Agent", back_populates="tasks")
    parent_task = relationship("Task", remote_side=[id])
    subtasks = relationship("Task", back_populates="parent_task")
    
    __table_args__ = (
        Index("idx_task_agent", "agent_id"),
        Index("idx_task_status", "status"),
        Index("idx_task_priority", "priority"),
        Index("idx_task_created", "created_at"),
        Index("idx_task_parent", "parent_task_id"),
    )


# Memory Models
class EpisodicMemory(BaseModel):
    """Episodic memory model for storing task execution records."""
    
    __tablename__ = "episodic_memory"
    
    task_id = Column(String, ForeignKey("tasks.id"), nullable=False)
    agent_id = Column(String, ForeignKey("agents.id"), nullable=False)
    episode_type = Column(String(100), nullable=False)
    context = Column(JSON, default=dict)
    actions = Column(JSON, default=list)
    outcomes = Column(JSON, default=dict)
    success = Column(Boolean, default=False)
    duration = Column(Float)
    metadata = Column(JSON, default=dict)
    
    __table_args__ = (
        Index("idx_episodic_task", "task_id"),
        Index("idx_episodic_agent", "agent_id"),
        Index("idx_episodic_type", "episode_type"),
        Index("idx_episodic_success", "success"),
        Index("idx_episodic_created", "created_at"),
    )


class ProceduralMemory(BaseModel):
    """Procedural memory model for storing learned skills."""
    
    __tablename__ = "procedural_memory"
    
    name = Column(String(255), nullable=False)
    description = Column(Text)
    skill_type = Column(String(100), nullable=False)
    procedure = Column(JSON, nullable=False)
    success_rate = Column(Float, default=0.0)
    usage_count = Column(Integer, default=0)
    last_used = Column(DateTime)
    version = Column(Integer, default=1)
    tags = Column(JSON, default=list)
    metadata = Column(JSON, default=dict)
    
    __table_args__ = (
        Index("idx_procedural_name", "name"),
        Index("idx_procedural_type", "skill_type"),
        Index("idx_procedural_success", "success_rate"),
        Index("idx_procedural_usage", "usage_count"),
        UniqueConstraint("name", "version", name="uq_procedural_name_version"),
    )


class SemanticMemory(BaseModel):
    """Semantic memory model for storing facts and knowledge."""
    
    __tablename__ = "semantic_memory"
    
    subject = Column(String(255), nullable=False)
    predicate = Column(String(255), nullable=False)
    object = Column(Text, nullable=False)
    confidence = Column(Float, default=1.0)
    source = Column(String(255))
    context = Column(JSON, default=dict)
    verified = Column(Boolean, default=False)
    verification_date = Column(DateTime)
    metadata = Column(JSON, default=dict)
    
    __table_args__ = (
        Index("idx_semantic_subject", "subject"),
        Index("idx_semantic_predicate", "predicate"),
        Index("idx_semantic_confidence", "confidence"),
        Index("idx_semantic_verified", "verified"),
        UniqueConstraint("subject", "predicate", "object", name="uq_semantic_triple"),
    )


# Communication Models
class Message(BaseModel):
    """Message model for inter-agent communication."""
    
    __tablename__ = "messages"
    
    sender_id = Column(String, nullable=False)
    receiver_id = Column(String, nullable=False)
    message_type = Column(String(100), nullable=False)
    content = Column(JSON, nullable=False)
    priority = Column(Integer, default=0)
    status = Column(String(50), default="pending", nullable=False)
    sent_at = Column(DateTime)
    received_at = Column(DateTime)
    processed_at = Column(DateTime)
    retry_count = Column(Integer, default=0)
    max_retries = Column(Integer, default=3)
    metadata = Column(JSON, default=dict)
    
    __table_args__ = (
        Index("idx_message_sender", "sender_id"),
        Index("idx_message_receiver", "receiver_id"),
        Index("idx_message_type", "message_type"),
        Index("idx_message_status", "status"),
        Index("idx_message_priority", "priority"),
        Index("idx_message_created", "created_at"),
    )


# Monitoring Models
class SystemMetric(BaseModel):
    """System metric model for monitoring."""
    
    __tablename__ = "system_metrics"
    
    metric_name = Column(String(255), nullable=False)
    metric_type = Column(String(50), nullable=False)
    value = Column(Float, nullable=False)
    unit = Column(String(50))
    tags = Column(JSON, default=dict)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    __table_args__ = (
        Index("idx_metric_name", "metric_name"),
        Index("idx_metric_type", "metric_type"),
        Index("idx_metric_timestamp", "timestamp"),
    )


class ErrorLog(BaseModel):
    """Error log model for tracking system errors."""
    
    __tablename__ = "error_logs"
    
    error_code = Column(String(100), nullable=False)
    error_message = Column(Text, nullable=False)
    error_category = Column(String(100), nullable=False)
    severity = Column(String(50), nullable=False)
    component = Column(String(255))
    stack_trace = Column(Text)
    context = Column(JSON, default=dict)
    resolved = Column(Boolean, default=False)
    resolution_notes = Column(Text)
    resolved_at = Column(DateTime)
    
    __table_args__ = (
        Index("idx_error_code", "error_code"),
        Index("idx_error_category", "error_category"),
        Index("idx_error_severity", "severity"),
        Index("idx_error_resolved", "resolved"),
        Index("idx_error_created", "created_at"),
    )


class DatabaseManager:
    """Database manager for handling connections and sessions."""
    
    def __init__(self):
        self.settings = get_settings()
        self._engine = None
        self._async_engine = None
        self._session_factory = None
        self._async_session_factory = None
    
    def get_engine(self):
        """Get synchronous database engine."""
        if self._engine is None:
            self._engine = create_engine(
                self.settings.get_database_url(),
                poolclass=QueuePool,
                pool_size=self.settings.database.pool_size,
                max_overflow=self.settings.database.max_overflow,
                pool_timeout=self.settings.database.pool_timeout,
                pool_recycle=self.settings.database.pool_recycle,
                echo=self.settings.database.echo,
            )
            
            # Add connection event listeners
            @event.listens_for(self._engine, "connect")
            def set_sqlite_pragma(dbapi_connection, connection_record):
                if "sqlite" in self.settings.get_database_url():
                    cursor = dbapi_connection.cursor()
                    cursor.execute("PRAGMA foreign_keys=ON")
                    cursor.close()
        
        return self._engine
    
    def get_async_engine(self):
        """Get asynchronous database engine."""
        if self._async_engine is None:
            # Convert sync URL to async URL
            url = self.settings.get_database_url()
            if url.startswith("sqlite:"):
                url = url.replace("sqlite:", "sqlite+aiosqlite:")
            elif url.startswith("postgresql:"):
                url = url.replace("postgresql:", "postgresql+asyncpg:")
            
            self._async_engine = create_async_engine(
                url,
                pool_size=self.settings.database.pool_size,
                max_overflow=self.settings.database.max_overflow,
                pool_timeout=self.settings.database.pool_timeout,
                pool_recycle=self.settings.database.pool_recycle,
                echo=self.settings.database.echo,
            )
        
        return self._async_engine
    
    def get_session_factory(self):
        """Get synchronous session factory."""
        if self._session_factory is None:
            self._session_factory = sessionmaker(
                bind=self.get_engine(),
                autocommit=False,
                autoflush=False,
            )
        return self._session_factory
    
    def get_async_session_factory(self):
        """Get asynchronous session factory."""
        if self._async_session_factory is None:
            self._async_session_factory = async_sessionmaker(
                bind=self.get_async_engine(),
                class_=AsyncSession,
                autocommit=False,
                autoflush=False,
            )
        return self._async_session_factory
    
    @contextmanager
    def get_session(self) -> Generator[Session, None, None]:
        """Get synchronous database session."""
        session = self.get_session_factory()()
        try:
            yield session
            session.commit()
        except Exception as e:
            session.rollback()
            logger.exception("Database session error", error=str(e))
            raise DatabaseError(f"Database operation failed: {str(e)}", cause=e)
        finally:
            session.close()
    
    @asynccontextmanager
    async def get_async_session(self) -> AsyncGenerator[AsyncSession, None]:
        """Get asynchronous database session."""
        session = self.get_async_session_factory()()
        try:
            yield session
            await session.commit()
        except Exception as e:
            await session.rollback()
            logger.exception("Async database session error", error=str(e))
            raise DatabaseError(f"Async database operation failed: {str(e)}", cause=e)
        finally:
            await session.close()
    
    def create_tables(self):
        """Create all database tables."""
        try:
            engine = self.get_engine()
            Base.metadata.create_all(engine)
            logger.info("Database tables created successfully")
        except Exception as e:
            logger.exception("Failed to create database tables", error=str(e))
            raise DatabaseError(f"Failed to create tables: {str(e)}", cause=e)
    
    def drop_tables(self):
        """Drop all database tables."""
        try:
            engine = self.get_engine()
            Base.metadata.drop_all(engine)
            logger.info("Database tables dropped successfully")
        except Exception as e:
            logger.exception("Failed to drop database tables", error=str(e))
            raise DatabaseError(f"Failed to drop tables: {str(e)}", cause=e)
    
    async def test_connection(self) -> bool:
        """Test database connection."""
        try:
            async with self.get_async_session() as session:
                await session.execute("SELECT 1")
            logger.info("Database connection test successful")
            return True
        except Exception as e:
            logger.exception("Database connection test failed", error=str(e))
            raise DatabaseConnectionError(f"Connection test failed: {str(e)}", cause=e)
    
    def close_connections(self):
        """Close all database connections."""
        if self._engine:
            self._engine.dispose()
        if self._async_engine:
            asyncio.create_task(self._async_engine.dispose())
        logger.info("Database connections closed")


# Global database manager instance
db_manager = DatabaseManager()


def get_db_manager() -> DatabaseManager:
    """Get global database manager instance."""
    return db_manager


@contextmanager
def get_db_session() -> Generator[Session, None, None]:
    """Get database session context manager."""
    with db_manager.get_session() as session:
        yield session


@asynccontextmanager
async def get_async_db_session() -> AsyncGenerator[AsyncSession, None]:
    """Get async database session context manager."""
    async with db_manager.get_async_session() as session:
        yield session


class Repository:
    """Base repository class for database operations."""
    
    def __init__(self, model_class: Type[ModelType]):
        self.model_class = model_class
        self.db_manager = get_db_manager()
    
    def create(self, **kwargs) -> ModelType:
        """Create a new model instance."""
        with self.db_manager.get_session() as session:
            instance = self.model_class(**kwargs)
            session.add(instance)
            session.flush()
            session.refresh(instance)
            return instance
    
    def get_by_id(self, id: str) -> Optional[ModelType]:
        """Get model instance by ID."""
        with self.db_manager.get_session() as session:
            return session.query(self.model_class).filter(self.model_class.id == id).first()
    
    def get_all(self, limit: int = 100, offset: int = 0) -> List[ModelType]:
        """Get all model instances with pagination."""
        with self.db_manager.get_session() as session:
            return (
                session.query(self.model_class)
                .offset(offset)
                .limit(limit)
                .all()
            )
    
    def update(self, id: str, **kwargs) -> Optional[ModelType]:
        """Update model instance by ID."""
        with self.db_manager.get_session() as session:
            instance = session.query(self.model_class).filter(self.model_class.id == id).first()
            if instance:
                instance.update(**kwargs)
                session.flush()
                session.refresh(instance)
            return instance
    
    def delete(self, id: str) -> bool:
        """Delete model instance by ID."""
        with self.db_manager.get_session() as session:
            instance = session.query(self.model_class).filter(self.model_class.id == id).first()
            if instance:
                session.delete(instance)
                return True
            return False
    
    def count(self) -> int:
        """Count total number of instances."""
        with self.db_manager.get_session() as session:
            return session.query(self.model_class).count()


# Repository instances
agent_repository = Repository(Agent)
task_repository = Repository(Task)
episodic_memory_repository = Repository(EpisodicMemory)
procedural_memory_repository = Repository(ProceduralMemory)
semantic_memory_repository = Repository(SemanticMemory)
message_repository = Repository(Message)
system_metric_repository = Repository(SystemMetric)
error_log_repository = Repository(ErrorLog)

