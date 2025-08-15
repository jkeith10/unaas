"""
Memory Manager for UNAAS.

This module provides comprehensive memory management capabilities including
episodic memory (task execution records), procedural memory (learned skills),
and semantic memory (facts and knowledge).
"""

import asyncio
import json
import pickle
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple, Union
from uuid import uuid4

import numpy as np
from sentence_transformers import SentenceTransformer

from ..core.config import get_settings
from ..core.database import (
    get_async_db_session,
    EpisodicMemory,
    ProceduralMemory,
    SemanticMemory,
)
from ..core.exceptions import (
    MemoryError,
    MemoryStorageError,
    MemoryRetrievalError,
    MemoryCorruptionError,
)
from ..core.logging import get_logger, performance_monitor


class MemoryType:
    """Memory type constants."""
    EPISODIC = "episodic"
    PROCEDURAL = "procedural"
    SEMANTIC = "semantic"


class EpisodicMemoryEntry:
    """Episodic memory entry model."""
    
    def __init__(
        self,
        episode_id: str,
        task_id: str,
        agent_id: str,
        episode_type: str,
        context: Dict[str, Any],
        actions: List[Dict[str, Any]],
        outcomes: Dict[str, Any],
        success: bool,
        duration: Optional[float] = None,
        timestamp: Optional[datetime] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        self.episode_id = episode_id
        self.task_id = task_id
        self.agent_id = agent_id
        self.episode_type = episode_type
        self.context = context
        self.actions = actions
        self.outcomes = outcomes
        self.success = success
        self.duration = duration
        self.timestamp = timestamp or datetime.utcnow()
        self.metadata = metadata or {}
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "episode_id": self.episode_id,
            "task_id": self.task_id,
            "agent_id": self.agent_id,
            "episode_type": self.episode_type,
            "context": self.context,
            "actions": self.actions,
            "outcomes": self.outcomes,
            "success": self.success,
            "duration": self.duration,
            "timestamp": self.timestamp.isoformat(),
            "metadata": self.metadata,
        }


class ProceduralMemoryEntry:
    """Procedural memory entry model."""
    
    def __init__(
        self,
        skill_id: str,
        name: str,
        description: str,
        skill_type: str,
        procedure: Dict[str, Any],
        success_rate: float = 0.0,
        usage_count: int = 0,
        last_used: Optional[datetime] = None,
        version: int = 1,
        tags: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        self.skill_id = skill_id
        self.name = name
        self.description = description
        self.skill_type = skill_type
        self.procedure = procedure
        self.success_rate = success_rate
        self.usage_count = usage_count
        self.last_used = last_used
        self.version = version
        self.tags = tags or []
        self.metadata = metadata or {}
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "skill_id": self.skill_id,
            "name": self.name,
            "description": self.description,
            "skill_type": self.skill_type,
            "procedure": self.procedure,
            "success_rate": self.success_rate,
            "usage_count": self.usage_count,
            "last_used": self.last_used.isoformat() if self.last_used else None,
            "version": self.version,
            "tags": self.tags,
            "metadata": self.metadata,
        }


class SemanticMemoryEntry:
    """Semantic memory entry model."""
    
    def __init__(
        self,
        fact_id: str,
        subject: str,
        predicate: str,
        object: str,
        confidence: float = 1.0,
        source: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
        verified: bool = False,
        verification_date: Optional[datetime] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        self.fact_id = fact_id
        self.subject = subject
        self.predicate = predicate
        self.object = object
        self.confidence = confidence
        self.source = source
        self.context = context or {}
        self.verified = verified
        self.verification_date = verification_date
        self.metadata = metadata or {}
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "fact_id": self.fact_id,
            "subject": self.subject,
            "predicate": self.predicate,
            "object": self.object,
            "confidence": self.confidence,
            "source": self.source,
            "context": self.context,
            "verified": self.verified,
            "verification_date": self.verification_date.isoformat() if self.verification_date else None,
            "metadata": self.metadata,
        }


class MemorySearchResult:
    """Memory search result model."""
    
    def __init__(
        self,
        memory_type: str,
        entry: Union[EpisodicMemoryEntry, ProceduralMemoryEntry, SemanticMemoryEntry],
        similarity_score: float,
        relevance_score: float,
    ):
        self.memory_type = memory_type
        self.entry = entry
        self.similarity_score = similarity_score
        self.relevance_score = relevance_score
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "memory_type": self.memory_type,
            "entry": self.entry.to_dict(),
            "similarity_score": self.similarity_score,
            "relevance_score": self.relevance_score,
        }


class MemoryManager:
    """
    Comprehensive memory management system for UNAAS.
    
    Provides three types of memory:
    1. Episodic Memory: Records of task executions and experiences
    2. Procedural Memory: Learned skills and procedures
    3. Semantic Memory: Facts, knowledge, and relationships
    
    Features:
    - Persistent storage with database backend
    - Semantic search using embeddings
    - Memory consolidation and compression
    - Automatic cleanup and retention policies
    - Performance optimization and caching
    """
    
    def __init__(self):
        self.settings = get_settings()
        self.logger = get_logger(__name__)
        
        # Initialize embedding model for semantic search
        self.embedding_model = None
        self._embedding_lock = asyncio.Lock()
        
        # Memory caches
        self._episodic_cache: Dict[str, EpisodicMemoryEntry] = {}
        self._procedural_cache: Dict[str, ProceduralMemoryEntry] = {}
        self._semantic_cache: Dict[str, SemanticMemoryEntry] = {}
        
        # Cache locks
        self._episodic_lock = asyncio.Lock()
        self._procedural_lock = asyncio.Lock()
        self._semantic_lock = asyncio.Lock()
        
        # Background tasks
        self._cleanup_task: Optional[asyncio.Task] = None
        self._consolidation_task: Optional[asyncio.Task] = None
        self._shutdown_event = asyncio.Event()
        
        self.logger.info("Memory Manager initialized")
    
    async def start(self):
        """Start the memory manager and background tasks."""
        # Initialize embedding model
        await self._initialize_embedding_model()
        
        # Start background tasks
        self._cleanup_task = asyncio.create_task(self._cleanup_loop())
        self._consolidation_task = asyncio.create_task(self._consolidation_loop())
        
        self.logger.info("Memory Manager started")
    
    async def stop(self):
        """Stop the memory manager and cleanup resources."""
        self._shutdown_event.set()
        
        # Cancel background tasks
        if self._cleanup_task:
            self._cleanup_task.cancel()
        if self._consolidation_task:
            self._consolidation_task.cancel()
        
        # Wait for tasks to complete
        await asyncio.gather(
            self._cleanup_task,
            self._consolidation_task,
            return_exceptions=True
        )
        
        self.logger.info("Memory Manager stopped")
    
    async def _initialize_embedding_model(self):
        """Initialize the sentence embedding model."""
        try:
            async with self._embedding_lock:
                if self.embedding_model is None:
                    model_name = self.settings.memory.embedding_model
                    self.embedding_model = SentenceTransformer(model_name)
                    self.logger.info(f"Embedding model loaded: {model_name}")
        except Exception as e:
            self.logger.exception(f"Failed to load embedding model: {e}")
            raise MemoryError(f"Failed to initialize embedding model: {str(e)}")
    
    # Episodic Memory Methods
    
    @performance_monitor("episodic_memory_store")
    async def store_episodic_memory(
        self,
        task_id: str,
        agent_id: str,
        episode_type: str,
        context: Dict[str, Any],
        actions: List[Dict[str, Any]],
        outcomes: Dict[str, Any],
        success: bool,
        duration: Optional[float] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Store an episodic memory entry."""
        episode_id = str(uuid4())
        
        entry = EpisodicMemoryEntry(
            episode_id=episode_id,
            task_id=task_id,
            agent_id=agent_id,
            episode_type=episode_type,
            context=context,
            actions=actions,
            outcomes=outcomes,
            success=success,
            duration=duration,
            metadata=metadata,
        )
        
        try:
            # Store in database
            async with get_async_db_session() as session:
                db_entry = EpisodicMemory(
                    id=episode_id,
                    task_id=task_id,
                    agent_id=agent_id,
                    episode_type=episode_type,
                    context=context,
                    actions=actions,
                    outcomes=outcomes,
                    success=success,
                    duration=duration,
                    metadata=metadata or {},
                )
                session.add(db_entry)
                await session.commit()
            
            # Store in cache
            async with self._episodic_lock:
                self._episodic_cache[episode_id] = entry
            
            self.logger.debug(f"Episodic memory stored: {episode_id}")
            return episode_id
        
        except Exception as e:
            self.logger.exception(f"Failed to store episodic memory: {e}")
            raise MemoryStorageError(f"Failed to store episodic memory: {str(e)}")
    
    async def retrieve_episodic_memory(
        self,
        episode_id: str,
    ) -> Optional[EpisodicMemoryEntry]:
        """Retrieve a specific episodic memory entry."""
        try:
            # Check cache first
            async with self._episodic_lock:
                if episode_id in self._episodic_cache:
                    return self._episodic_cache[episode_id]
            
            # Query database
            async with get_async_db_session() as session:
                db_entry = await session.get(EpisodicMemory, episode_id)
                if db_entry:
                    entry = EpisodicMemoryEntry(
                        episode_id=db_entry.id,
                        task_id=db_entry.task_id,
                        agent_id=db_entry.agent_id,
                        episode_type=db_entry.episode_type,
                        context=db_entry.context,
                        actions=db_entry.actions,
                        outcomes=db_entry.outcomes,
                        success=db_entry.success,
                        duration=db_entry.duration,
                        timestamp=db_entry.created_at,
                        metadata=db_entry.metadata,
                    )
                    
                    # Cache the entry
                    async with self._episodic_lock:
                        self._episodic_cache[episode_id] = entry
                    
                    return entry
            
            return None
        
        except Exception as e:
            self.logger.exception(f"Failed to retrieve episodic memory: {e}")
            raise MemoryRetrievalError(f"Failed to retrieve episodic memory: {str(e)}")
    
    async def search_episodic_memory(
        self,
        query: str,
        agent_id: Optional[str] = None,
        episode_type: Optional[str] = None,
        success_only: bool = False,
        limit: int = 10,
    ) -> List[MemorySearchResult]:
        """Search episodic memory using semantic similarity."""
        try:
            # Generate query embedding
            query_embedding = await self._get_embedding(query)
            
            # Build database query
            async with get_async_db_session() as session:
                query_obj = session.query(EpisodicMemory)
                
                if agent_id:
                    query_obj = query_obj.filter(EpisodicMemory.agent_id == agent_id)
                if episode_type:
                    query_obj = query_obj.filter(EpisodicMemory.episode_type == episode_type)
                if success_only:
                    query_obj = query_obj.filter(EpisodicMemory.success == True)
                
                # Get recent entries (last 30 days by default)
                cutoff_date = datetime.utcnow() - timedelta(days=30)
                query_obj = query_obj.filter(EpisodicMemory.created_at >= cutoff_date)
                
                db_entries = query_obj.limit(limit * 2).all()  # Get more for filtering
            
            # Calculate similarity scores
            results = []
            for db_entry in db_entries:
                # Create text representation for similarity calculation
                text_repr = self._create_episodic_text_representation(db_entry)
                entry_embedding = await self._get_embedding(text_repr)
                
                similarity_score = self._calculate_similarity(query_embedding, entry_embedding)
                
                if similarity_score >= self.settings.memory.similarity_threshold:
                    entry = EpisodicMemoryEntry(
                        episode_id=db_entry.id,
                        task_id=db_entry.task_id,
                        agent_id=db_entry.agent_id,
                        episode_type=db_entry.episode_type,
                        context=db_entry.context,
                        actions=db_entry.actions,
                        outcomes=db_entry.outcomes,
                        success=db_entry.success,
                        duration=db_entry.duration,
                        timestamp=db_entry.created_at,
                        metadata=db_entry.metadata,
                    )
                    
                    # Calculate relevance score (combination of similarity and recency)
                    recency_score = self._calculate_recency_score(db_entry.created_at)
                    relevance_score = (similarity_score * 0.7) + (recency_score * 0.3)
                    
                    results.append(MemorySearchResult(
                        memory_type=MemoryType.EPISODIC,
                        entry=entry,
                        similarity_score=similarity_score,
                        relevance_score=relevance_score,
                    ))
            
            # Sort by relevance score and limit results
            results.sort(key=lambda x: x.relevance_score, reverse=True)
            return results[:limit]
        
        except Exception as e:
            self.logger.exception(f"Failed to search episodic memory: {e}")
            raise MemoryRetrievalError(f"Failed to search episodic memory: {str(e)}")
    
    # Procedural Memory Methods
    
    @performance_monitor("procedural_memory_store")
    async def store_procedural_memory(
        self,
        name: str,
        description: str,
        skill_type: str,
        procedure: Dict[str, Any],
        tags: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Store a procedural memory entry (skill)."""
        skill_id = str(uuid4())
        
        entry = ProceduralMemoryEntry(
            skill_id=skill_id,
            name=name,
            description=description,
            skill_type=skill_type,
            procedure=procedure,
            tags=tags,
            metadata=metadata,
        )
        
        try:
            # Store in database
            async with get_async_db_session() as session:
                db_entry = ProceduralMemory(
                    id=skill_id,
                    name=name,
                    description=description,
                    skill_type=skill_type,
                    procedure=procedure,
                    tags=tags or [],
                    metadata=metadata or {},
                )
                session.add(db_entry)
                await session.commit()
            
            # Store in cache
            async with self._procedural_lock:
                self._procedural_cache[skill_id] = entry
            
            self.logger.debug(f"Procedural memory stored: {skill_id}")
            return skill_id
        
        except Exception as e:
            self.logger.exception(f"Failed to store procedural memory: {e}")
            raise MemoryStorageError(f"Failed to store procedural memory: {str(e)}")
    
    async def retrieve_procedural_memory(
        self,
        skill_id: str,
    ) -> Optional[ProceduralMemoryEntry]:
        """Retrieve a specific procedural memory entry."""
        try:
            # Check cache first
            async with self._procedural_lock:
                if skill_id in self._procedural_cache:
                    return self._procedural_cache[skill_id]
            
            # Query database
            async with get_async_db_session() as session:
                db_entry = await session.get(ProceduralMemory, skill_id)
                if db_entry:
                    entry = ProceduralMemoryEntry(
                        skill_id=db_entry.id,
                        name=db_entry.name,
                        description=db_entry.description,
                        skill_type=db_entry.skill_type,
                        procedure=db_entry.procedure,
                        success_rate=db_entry.success_rate,
                        usage_count=db_entry.usage_count,
                        last_used=db_entry.last_used,
                        version=db_entry.version,
                        tags=db_entry.tags,
                        metadata=db_entry.metadata,
                    )
                    
                    # Cache the entry
                    async with self._procedural_lock:
                        self._procedural_cache[skill_id] = entry
                    
                    return entry
            
            return None
        
        except Exception as e:
            self.logger.exception(f"Failed to retrieve procedural memory: {e}")
            raise MemoryRetrievalError(f"Failed to retrieve procedural memory: {str(e)}")
    
    async def search_procedural_memory(
        self,
        query: str,
        skill_type: Optional[str] = None,
        min_success_rate: float = 0.0,
        limit: int = 10,
    ) -> List[MemorySearchResult]:
        """Search procedural memory using semantic similarity."""
        try:
            # Generate query embedding
            query_embedding = await self._get_embedding(query)
            
            # Build database query
            async with get_async_db_session() as session:
                query_obj = session.query(ProceduralMemory)
                
                if skill_type:
                    query_obj = query_obj.filter(ProceduralMemory.skill_type == skill_type)
                if min_success_rate > 0:
                    query_obj = query_obj.filter(ProceduralMemory.success_rate >= min_success_rate)
                
                db_entries = query_obj.limit(limit * 2).all()
            
            # Calculate similarity scores
            results = []
            for db_entry in db_entries:
                # Create text representation for similarity calculation
                text_repr = f"{db_entry.name} {db_entry.description} {' '.join(db_entry.tags)}"
                entry_embedding = await self._get_embedding(text_repr)
                
                similarity_score = self._calculate_similarity(query_embedding, entry_embedding)
                
                if similarity_score >= self.settings.memory.similarity_threshold:
                    entry = ProceduralMemoryEntry(
                        skill_id=db_entry.id,
                        name=db_entry.name,
                        description=db_entry.description,
                        skill_type=db_entry.skill_type,
                        procedure=db_entry.procedure,
                        success_rate=db_entry.success_rate,
                        usage_count=db_entry.usage_count,
                        last_used=db_entry.last_used,
                        version=db_entry.version,
                        tags=db_entry.tags,
                        metadata=db_entry.metadata,
                    )
                    
                    # Calculate relevance score (combination of similarity, success rate, and usage)
                    usage_score = min(db_entry.usage_count / 100.0, 1.0)  # Normalize usage count
                    relevance_score = (similarity_score * 0.5) + (db_entry.success_rate * 0.3) + (usage_score * 0.2)
                    
                    results.append(MemorySearchResult(
                        memory_type=MemoryType.PROCEDURAL,
                        entry=entry,
                        similarity_score=similarity_score,
                        relevance_score=relevance_score,
                    ))
            
            # Sort by relevance score and limit results
            results.sort(key=lambda x: x.relevance_score, reverse=True)
            return results[:limit]
        
        except Exception as e:
            self.logger.exception(f"Failed to search procedural memory: {e}")
            raise MemoryRetrievalError(f"Failed to search procedural memory: {str(e)}")
    
    async def update_skill_performance(
        self,
        skill_id: str,
        success: bool,
        duration: Optional[float] = None,
    ):
        """Update skill performance metrics."""
        try:
            async with get_async_db_session() as session:
                db_entry = await session.get(ProceduralMemory, skill_id)
                if db_entry:
                    # Update usage count
                    db_entry.usage_count += 1
                    db_entry.last_used = datetime.utcnow()
                    
                    # Update success rate
                    if success:
                        total_successes = db_entry.success_rate * (db_entry.usage_count - 1) + 1
                    else:
                        total_successes = db_entry.success_rate * (db_entry.usage_count - 1)
                    
                    db_entry.success_rate = total_successes / db_entry.usage_count
                    
                    await session.commit()
                    
                    # Update cache
                    async with self._procedural_lock:
                        if skill_id in self._procedural_cache:
                            cached_entry = self._procedural_cache[skill_id]
                            cached_entry.usage_count = db_entry.usage_count
                            cached_entry.last_used = db_entry.last_used
                            cached_entry.success_rate = db_entry.success_rate
        
        except Exception as e:
            self.logger.exception(f"Failed to update skill performance: {e}")
            raise MemoryStorageError(f"Failed to update skill performance: {str(e)}")
    
    # Semantic Memory Methods
    
    @performance_monitor("semantic_memory_store")
    async def store_semantic_memory(
        self,
        subject: str,
        predicate: str,
        object: str,
        confidence: float = 1.0,
        source: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Store a semantic memory entry (fact)."""
        fact_id = str(uuid4())
        
        entry = SemanticMemoryEntry(
            fact_id=fact_id,
            subject=subject,
            predicate=predicate,
            object=object,
            confidence=confidence,
            source=source,
            context=context,
            metadata=metadata,
        )
        
        try:
            # Store in database
            async with get_async_db_session() as session:
                db_entry = SemanticMemory(
                    id=fact_id,
                    subject=subject,
                    predicate=predicate,
                    object=object,
                    confidence=confidence,
                    source=source,
                    context=context or {},
                    metadata=metadata or {},
                )
                session.add(db_entry)
                await session.commit()
            
            # Store in cache
            async with self._semantic_lock:
                self._semantic_cache[fact_id] = entry
            
            self.logger.debug(f"Semantic memory stored: {fact_id}")
            return fact_id
        
        except Exception as e:
            self.logger.exception(f"Failed to store semantic memory: {e}")
            raise MemoryStorageError(f"Failed to store semantic memory: {str(e)}")
    
    async def retrieve_semantic_memory(
        self,
        fact_id: str,
    ) -> Optional[SemanticMemoryEntry]:
        """Retrieve a specific semantic memory entry."""
        try:
            # Check cache first
            async with self._semantic_lock:
                if fact_id in self._semantic_cache:
                    return self._semantic_cache[fact_id]
            
            # Query database
            async with get_async_db_session() as session:
                db_entry = await session.get(SemanticMemory, fact_id)
                if db_entry:
                    entry = SemanticMemoryEntry(
                        fact_id=db_entry.id,
                        subject=db_entry.subject,
                        predicate=db_entry.predicate,
                        object=db_entry.object,
                        confidence=db_entry.confidence,
                        source=db_entry.source,
                        context=db_entry.context,
                        verified=db_entry.verified,
                        verification_date=db_entry.verification_date,
                        metadata=db_entry.metadata,
                    )
                    
                    # Cache the entry
                    async with self._semantic_lock:
                        self._semantic_cache[fact_id] = entry
                    
                    return entry
            
            return None
        
        except Exception as e:
            self.logger.exception(f"Failed to retrieve semantic memory: {e}")
            raise MemoryRetrievalError(f"Failed to retrieve semantic memory: {str(e)}")
    
    async def search_semantic_memory(
        self,
        query: str,
        subject: Optional[str] = None,
        predicate: Optional[str] = None,
        min_confidence: float = 0.0,
        verified_only: bool = False,
        limit: int = 10,
    ) -> List[MemorySearchResult]:
        """Search semantic memory using semantic similarity."""
        try:
            # Generate query embedding
            query_embedding = await self._get_embedding(query)
            
            # Build database query
            async with get_async_db_session() as session:
                query_obj = session.query(SemanticMemory)
                
                if subject:
                    query_obj = query_obj.filter(SemanticMemory.subject.ilike(f"%{subject}%"))
                if predicate:
                    query_obj = query_obj.filter(SemanticMemory.predicate.ilike(f"%{predicate}%"))
                if min_confidence > 0:
                    query_obj = query_obj.filter(SemanticMemory.confidence >= min_confidence)
                if verified_only:
                    query_obj = query_obj.filter(SemanticMemory.verified == True)
                
                db_entries = query_obj.limit(limit * 2).all()
            
            # Calculate similarity scores
            results = []
            for db_entry in db_entries:
                # Create text representation for similarity calculation
                text_repr = f"{db_entry.subject} {db_entry.predicate} {db_entry.object}"
                entry_embedding = await self._get_embedding(text_repr)
                
                similarity_score = self._calculate_similarity(query_embedding, entry_embedding)
                
                if similarity_score >= self.settings.memory.similarity_threshold:
                    entry = SemanticMemoryEntry(
                        fact_id=db_entry.id,
                        subject=db_entry.subject,
                        predicate=db_entry.predicate,
                        object=db_entry.object,
                        confidence=db_entry.confidence,
                        source=db_entry.source,
                        context=db_entry.context,
                        verified=db_entry.verified,
                        verification_date=db_entry.verification_date,
                        metadata=db_entry.metadata,
                    )
                    
                    # Calculate relevance score (combination of similarity and confidence)
                    relevance_score = (similarity_score * 0.7) + (db_entry.confidence * 0.3)
                    
                    results.append(MemorySearchResult(
                        memory_type=MemoryType.SEMANTIC,
                        entry=entry,
                        similarity_score=similarity_score,
                        relevance_score=relevance_score,
                    ))
            
            # Sort by relevance score and limit results
            results.sort(key=lambda x: x.relevance_score, reverse=True)
            return results[:limit]
        
        except Exception as e:
            self.logger.exception(f"Failed to search semantic memory: {e}")
            raise MemoryRetrievalError(f"Failed to search semantic memory: {str(e)}")
    
    # Utility Methods
    
    async def _get_embedding(self, text: str) -> np.ndarray:
        """Get embedding for text using the sentence transformer model."""
        try:
            if self.embedding_model is None:
                await self._initialize_embedding_model()
            
            async with self._embedding_lock:
                embedding = self.embedding_model.encode(text, convert_to_numpy=True)
                return embedding
        
        except Exception as e:
            self.logger.exception(f"Failed to generate embedding: {e}")
            raise MemoryError(f"Failed to generate embedding: {str(e)}")
    
    def _calculate_similarity(self, embedding1: np.ndarray, embedding2: np.ndarray) -> float:
        """Calculate cosine similarity between two embeddings."""
        try:
            # Normalize embeddings
            norm1 = np.linalg.norm(embedding1)
            norm2 = np.linalg.norm(embedding2)
            
            if norm1 == 0 or norm2 == 0:
                return 0.0
            
            # Calculate cosine similarity
            similarity = np.dot(embedding1, embedding2) / (norm1 * norm2)
            return float(similarity)
        
        except Exception as e:
            self.logger.exception(f"Failed to calculate similarity: {e}")
            return 0.0
    
    def _calculate_recency_score(self, timestamp: datetime) -> float:
        """Calculate recency score based on timestamp."""
        try:
            now = datetime.utcnow()
            age_hours = (now - timestamp).total_seconds() / 3600
            
            # Exponential decay with half-life of 24 hours
            recency_score = np.exp(-age_hours / 24)
            return float(recency_score)
        
        except Exception as e:
            self.logger.exception(f"Failed to calculate recency score: {e}")
            return 0.0
    
    def _create_episodic_text_representation(self, db_entry: EpisodicMemory) -> str:
        """Create text representation of episodic memory for similarity calculation."""
        try:
            text_parts = [
                db_entry.episode_type,
                json.dumps(db_entry.context, default=str),
                json.dumps(db_entry.outcomes, default=str),
            ]
            
            # Add action descriptions
            for action in db_entry.actions:
                if isinstance(action, dict):
                    text_parts.append(json.dumps(action, default=str))
                else:
                    text_parts.append(str(action))
            
            return " ".join(text_parts)
        
        except Exception as e:
            self.logger.exception(f"Failed to create text representation: {e}")
            return ""
    
    # Background Tasks
    
    async def _cleanup_loop(self):
        """Background loop for cleaning up old memory entries."""
        while not self._shutdown_event.is_set():
            try:
                await self._cleanup_old_memories()
                await asyncio.sleep(3600)  # Run every hour
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.exception(f"Memory cleanup error: {e}")
                await asyncio.sleep(3600)
    
    async def _cleanup_old_memories(self):
        """Clean up old memory entries based on retention policies."""
        try:
            cutoff_date = datetime.utcnow() - timedelta(days=self.settings.memory.episodic_retention_days)
            
            async with get_async_db_session() as session:
                # Clean up old episodic memories
                old_episodes = session.query(EpisodicMemory).filter(
                    EpisodicMemory.created_at < cutoff_date
                ).all()
                
                for episode in old_episodes:
                    session.delete(episode)
                    
                    # Remove from cache
                    async with self._episodic_lock:
                        if episode.id in self._episodic_cache:
                            del self._episodic_cache[episode.id]
                
                await session.commit()
                
                if old_episodes:
                    self.logger.info(f"Cleaned up {len(old_episodes)} old episodic memories")
        
        except Exception as e:
            self.logger.exception(f"Failed to cleanup old memories: {e}")
    
    async def _consolidation_loop(self):
        """Background loop for memory consolidation."""
        while not self._shutdown_event.is_set():
            try:
                await self._consolidate_memories()
                await asyncio.sleep(86400)  # Run daily
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.exception(f"Memory consolidation error: {e}")
                await asyncio.sleep(86400)
    
    async def _consolidate_memories(self):
        """Consolidate memories by identifying patterns and creating skills."""
        try:
            # This is a simplified consolidation process
            # In a real implementation, this would use ML to identify patterns
            
            # Find successful episodic memories that could become skills
            async with get_async_db_session() as session:
                successful_episodes = session.query(EpisodicMemory).filter(
                    EpisodicMemory.success == True,
                    EpisodicMemory.created_at >= datetime.utcnow() - timedelta(days=7)
                ).all()
                
                # Group by episode type and look for patterns
                episode_groups = {}
                for episode in successful_episodes:
                    episode_type = episode.episode_type
                    if episode_type not in episode_groups:
                        episode_groups[episode_type] = []
                    episode_groups[episode_type].append(episode)
                
                # Create skills from patterns
                for episode_type, episodes in episode_groups.items():
                    if len(episodes) >= 3:  # Need at least 3 successful examples
                        await self._create_skill_from_episodes(episode_type, episodes)
        
        except Exception as e:
            self.logger.exception(f"Failed to consolidate memories: {e}")
    
    async def _create_skill_from_episodes(self, episode_type: str, episodes: List[EpisodicMemory]):
        """Create a skill from successful episodes."""
        try:
            # Check if skill already exists
            existing_skills = await self.search_procedural_memory(
                query=episode_type,
                skill_type=episode_type,
                limit=1
            )
            
            if existing_skills:
                # Skill already exists, update it
                return
            
            # Extract common patterns from episodes
            common_actions = []
            for episode in episodes:
                if episode.actions:
                    common_actions.extend(episode.actions)
            
            # Create skill procedure (simplified)
            procedure = {
                "type": episode_type,
                "steps": common_actions[:10],  # Limit to first 10 actions
                "success_examples": len(episodes),
                "created_from_consolidation": True,
            }
            
            # Store the new skill
            skill_id = await self.store_procedural_memory(
                name=f"Auto-generated skill for {episode_type}",
                description=f"Skill automatically generated from {len(episodes)} successful episodes",
                skill_type=episode_type,
                procedure=procedure,
                tags=["auto-generated", "consolidated"],
                metadata={
                    "source_episodes": [ep.id for ep in episodes],
                    "consolidation_date": datetime.utcnow().isoformat(),
                }
            )
            
            self.logger.info(f"Created skill from consolidation: {skill_id}")
        
        except Exception as e:
            self.logger.exception(f"Failed to create skill from episodes: {e}")
    
    # Statistics and Monitoring
    
    async def get_memory_statistics(self) -> Dict[str, Any]:
        """Get comprehensive memory statistics."""
        try:
            async with get_async_db_session() as session:
                # Count entries by type
                episodic_count = session.query(EpisodicMemory).count()
                procedural_count = session.query(ProceduralMemory).count()
                semantic_count = session.query(SemanticMemory).count()
                
                # Get success rates
                successful_episodes = session.query(EpisodicMemory).filter(
                    EpisodicMemory.success == True
                ).count()
                
                episodic_success_rate = successful_episodes / max(1, episodic_count)
                
                # Get average skill success rate
                avg_skill_success = session.query(
                    func.avg(ProceduralMemory.success_rate)
                ).scalar() or 0.0
            
            # Cache statistics
            cache_stats = {
                "episodic_cache_size": len(self._episodic_cache),
                "procedural_cache_size": len(self._procedural_cache),
                "semantic_cache_size": len(self._semantic_cache),
            }
            
            return {
                "episodic_memory": {
                    "total_entries": episodic_count,
                    "success_rate": episodic_success_rate,
                },
                "procedural_memory": {
                    "total_skills": procedural_count,
                    "average_success_rate": avg_skill_success,
                },
                "semantic_memory": {
                    "total_facts": semantic_count,
                },
                "cache_statistics": cache_stats,
                "embedding_model": self.settings.memory.embedding_model,
                "timestamp": datetime.utcnow().isoformat(),
            }
        
        except Exception as e:
            self.logger.exception(f"Failed to get memory statistics: {e}")
            return {}


# Global memory manager instance
memory_manager = MemoryManager()


def get_memory_manager() -> MemoryManager:
    """Get global memory manager instance."""
    return memory_manager

