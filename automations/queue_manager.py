import redis
import json
import asyncio
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from enum import Enum
import uuid
from config import config
from models.automation_spec import AutomationSpec, AutomationExecution, AutomationJob

logger = logging.getLogger(__name__)


class JobStatus(str, Enum):
    """Job execution status"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    RETRYING = "retrying"


class JobPriority(int, Enum):
    """Job priority levels"""
    LOW = 0
    NORMAL = 5
    HIGH = 10
    URGENT = 15


@dataclass
class JobResult:
    """Result of job execution"""
    job_id: str
    status: JobStatus
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    execution_time: Optional[float] = None
    completed_at: Optional[datetime] = None


class RedisQueueManager:
    """Redis-based queue manager for automation jobs"""
    
    def __init__(self):
        self.redis_client = None
        self.connected = False
        self._initialize_redis()
    
    def _initialize_redis(self):
        """Initialize Redis connection"""
        try:
            # Try Upstash Redis first (recommended for serverless)
            if config.UPSTASH_REDIS_URL:
                self.redis_client = redis.from_url(
                    config.UPSTASH_REDIS_URL,
                    decode_responses=True
                )
                logger.info("Connected to Upstash Redis")
            elif config.UPSTASH_REDIS_HOST and config.UPSTASH_REDIS_TOKEN:
                self.redis_client = redis.Redis(
                    host=config.UPSTASH_REDIS_HOST,
                    port=config.UPSTASH_REDIS_PORT,
                    password=config.UPSTASH_REDIS_TOKEN,
                    decode_responses=True
                )
                logger.info("Connected to Upstash Redis with token")
            elif config.REDIS_HOST:
                self.redis_client = redis.Redis(
                    host=config.REDIS_HOST,
                    port=config.REDIS_PORT,
                    db=config.REDIS_DB,
                    password=config.REDIS_PASSWORD,
                    decode_responses=True
                )
                logger.info("Connected to local Redis")
            else:
                logger.warning("No Redis configuration found - using in-memory fallback")
                self.redis_client = None
                return
            
            # Test connection
            self.redis_client.ping()
            self.connected = True
            
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            self.redis_client = None
            self.connected = False
    
    async def enqueue_job(
        self, 
        job: AutomationJob, 
        priority: JobPriority = JobPriority.NORMAL
    ) -> str:
        """Enqueue a job for execution"""
        try:
            if not self.connected:
                return await self._enqueue_in_memory(job, priority)
            
            job_id = job.id
            job_data = {
                "job_id": job_id,
                "automation_id": job.automation_id,
                "execution_id": job.execution_id,
                "priority": priority.value,
                "scheduled_at": job.scheduled_at.isoformat() if job.scheduled_at else None,
                "created_at": job.created_at.isoformat(),
                "retry_count": job.retry_count,
                "max_retries": job.max_retries,
                "data": json.dumps(job.__dict__)
            }
            
            # Use Redis sorted set for priority queue
            score = priority.value + (job.scheduled_at.timestamp() if job.scheduled_at else datetime.utcnow().timestamp())
            self.redis_client.zadd("automation_queue", {job_id: score})
            
            # Store job data
            self.redis_client.hset(f"job:{job_id}", mapping=job_data)
            
            # Set job status
            self.redis_client.hset(f"job_status:{job_id}", mapping={
                "status": JobStatus.PENDING.value,
                "created_at": datetime.utcnow().isoformat(),
                "updated_at": datetime.utcnow().isoformat()
            })
            
            logger.info(f"Enqueued job {job_id} with priority {priority.value}")
            return job_id
            
        except Exception as e:
            logger.error(f"Error enqueuing job: {e}")
            return await self._enqueue_in_memory(job, priority)
    
    async def dequeue_job(self) -> Optional[AutomationJob]:
        """Dequeue the highest priority job"""
        try:
            if not self.connected:
                return await self._dequeue_in_memory()
            
            # Get highest priority job
            result = self.redis_client.zpopmin("automation_queue", count=1)
            if not result:
                return None
            
            job_id, score = result[0]
            
            # Get job data
            job_data = self.redis_client.hgetall(f"job:{job_id}")
            if not job_data:
                logger.warning(f"Job data not found for {job_id}")
                return None
            
            # Update status to running
            self.redis_client.hset(f"job_status:{job_id}", mapping={
                "status": JobStatus.RUNNING.value,
                "started_at": datetime.utcnow().isoformat(),
                "updated_at": datetime.utcnow().isoformat()
            })
            
            # Reconstruct job object
            job = AutomationJob(
                id=job_data["job_id"],
                automation_id=job_data["automation_id"],
                execution_id=job_data["execution_id"],
                priority=int(job_data["priority"]),
                scheduled_at=datetime.fromisoformat(job_data["scheduled_at"]) if job_data["scheduled_at"] else None,
                created_at=datetime.fromisoformat(job_data["created_at"]),
                retry_count=int(job_data["retry_count"]),
                max_retries=int(job_data["max_retries"])
            )
            
            logger.info(f"Dequeued job {job_id}")
            return job
            
        except Exception as e:
            logger.error(f"Error dequeuing job: {e}")
            return await self._dequeue_in_memory()
    
    async def update_job_status(
        self, 
        job_id: str, 
        status: JobStatus, 
        result: Optional[JobResult] = None
    ):
        """Update job status and result"""
        try:
            if not self.connected:
                await self._update_job_status_in_memory(job_id, status, result)
                return
            
            status_data = {
                "status": status.value,
                "updated_at": datetime.utcnow().isoformat()
            }
            
            if result:
                status_data.update({
                    "completed_at": result.completed_at.isoformat() if result.completed_at else None,
                    "execution_time": result.execution_time,
                    "error": result.error
                })
                
                # Store result
                if result.result:
                    self.redis_client.hset(f"job_result:{job_id}", mapping={
                        "result": json.dumps(result.result),
                        "status": status.value
                    })
            
            self.redis_client.hset(f"job_status:{job_id}", mapping=status_data)
            
            # Clean up completed/failed jobs after some time
            if status in [JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED]:
                # Set expiration for cleanup (24 hours)
                self.redis_client.expire(f"job:{job_id}", 86400)
                self.redis_client.expire(f"job_status:{job_id}", 86400)
                if result and result.result:
                    self.redis_client.expire(f"job_result:{job_id}", 86400)
            
            logger.info(f"Updated job {job_id} status to {status.value}")
            
        except Exception as e:
            logger.error(f"Error updating job status: {e}")
            await self._update_job_status_in_memory(job_id, status, result)
    
    async def get_job_status(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Get job status and result"""
        try:
            if not self.connected:
                return await self._get_job_status_in_memory(job_id)
            
            status_data = self.redis_client.hgetall(f"job_status:{job_id}")
            if not status_data:
                return None
            
            result_data = self.redis_client.hgetall(f"job_result:{job_id}")
            
            return {
                "job_id": job_id,
                "status": status_data.get("status"),
                "created_at": status_data.get("created_at"),
                "started_at": status_data.get("started_at"),
                "completed_at": status_data.get("completed_at"),
                "updated_at": status_data.get("updated_at"),
                "execution_time": status_data.get("execution_time"),
                "error": status_data.get("error"),
                "result": json.loads(result_data.get("result", "{}")) if result_data.get("result") else None
            }
            
        except Exception as e:
            logger.error(f"Error getting job status: {e}")
            return await self._get_job_status_in_memory(job_id)
    
    async def cancel_job(self, job_id: str) -> bool:
        """Cancel a pending job"""
        try:
            if not self.connected:
                return await self._cancel_job_in_memory(job_id)
            
            # Remove from queue if still pending
            removed = self.redis_client.zrem("automation_queue", job_id)
            
            # Update status
            await self.update_job_status(job_id, JobStatus.CANCELLED)
            
            logger.info(f"Cancelled job {job_id}")
            return removed > 0
            
        except Exception as e:
            logger.error(f"Error cancelling job: {e}")
            return await self._cancel_job_in_memory(job_id)
    
    async def retry_job(self, job_id: str, delay_seconds: int = 60) -> bool:
        """Retry a failed job"""
        try:
            if not self.connected:
                return await self._retry_job_in_memory(job_id, delay_seconds)
            
            # Get job data
            job_data = self.redis_client.hgetall(f"job:{job_id}")
            if not job_data:
                return False
            
            # Increment retry count
            retry_count = int(job_data["retry_count"]) + 1
            max_retries = int(job_data["max_retries"])
            
            if retry_count > max_retries:
                logger.warning(f"Job {job_id} exceeded max retries ({max_retries})")
                await self.update_job_status(job_id, JobStatus.FAILED)
                return False
            
            # Update retry count
            job_data["retry_count"] = str(retry_count)
            self.redis_client.hset(f"job:{job_id}", mapping=job_data)
            
            # Schedule retry
            retry_time = datetime.utcnow() + timedelta(seconds=delay_seconds)
            score = datetime.utcnow().timestamp() + delay_seconds
            
            self.redis_client.zadd("automation_queue", {job_id: score})
            
            # Update status
            await self.update_job_status(job_id, JobStatus.RETRYING)
            
            logger.info(f"Scheduled retry {retry_count}/{max_retries} for job {job_id} in {delay_seconds}s")
            return True
            
        except Exception as e:
            logger.error(f"Error retrying job: {e}")
            return await self._retry_job_in_memory(job_id, delay_seconds)
    
    # === IN-MEMORY FALLBACK METHODS ===
    
    _in_memory_queue: List[Dict[str, Any]] = []
    _in_memory_jobs: Dict[str, Dict[str, Any]] = {}
    _in_memory_status: Dict[str, Dict[str, Any]] = {}
    
    async def _enqueue_in_memory(self, job: AutomationJob, priority: JobPriority) -> str:
        """Fallback in-memory job enqueueing"""
        job_data = {
            "job": job,
            "priority": priority.value,
            "enqueued_at": datetime.utcnow()
        }
        
        # Insert in priority order
        inserted = False
        for i, item in enumerate(self._in_memory_queue):
            if priority.value > item["priority"]:
                self._in_memory_queue.insert(i, job_data)
                inserted = True
                break
        
        if not inserted:
            self._in_memory_queue.append(job_data)
        
        self._in_memory_jobs[job.id] = job_data
        self._in_memory_status[job.id] = {
            "status": JobStatus.PENDING.value,
            "created_at": datetime.utcnow().isoformat(),
            "updated_at": datetime.utcnow().isoformat()
        }
        
        logger.info(f"Enqueued job {job.id} in memory with priority {priority.value}")
        return job.id
    
    async def _dequeue_in_memory(self) -> Optional[AutomationJob]:
        """Fallback in-memory job dequeuing"""
        if not self._in_memory_queue:
            return None
        
        job_data = self._in_memory_queue.pop(0)
        job = job_data["job"]
        
        # Update status
        self._in_memory_status[job.id].update({
            "status": JobStatus.RUNNING.value,
            "started_at": datetime.utcnow().isoformat(),
            "updated_at": datetime.utcnow().isoformat()
        })
        
        logger.info(f"Dequeued job {job.id} from memory")
        return job
    
    async def _update_job_status_in_memory(
        self, 
        job_id: str, 
        status: JobStatus, 
        result: Optional[JobResult] = None
    ):
        """Fallback in-memory status update"""
        if job_id not in self._in_memory_status:
            return
        
        status_data = {
            "status": status.value,
            "updated_at": datetime.utcnow().isoformat()
        }
        
        if result:
            status_data.update({
                "completed_at": result.completed_at.isoformat() if result.completed_at else None,
                "execution_time": result.execution_time,
                "error": result.error
            })
        
        self._in_memory_status[job_id].update(status_data)
        logger.info(f"Updated job {job_id} status to {status.value} in memory")
    
    async def _get_job_status_in_memory(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Fallback in-memory status retrieval"""
        return self._in_memory_status.get(job_id)
    
    async def _cancel_job_in_memory(self, job_id: str) -> bool:
        """Fallback in-memory job cancellation"""
        # Remove from queue
        for i, job_data in enumerate(self._in_memory_queue):
            if job_data["job"].id == job_id:
                del self._in_memory_queue[i]
                await self._update_job_status_in_memory(job_id, JobStatus.CANCELLED)
                return True
        
        return False
    
    async def _retry_job_in_memory(self, job_id: str, delay_seconds: int) -> bool:
        """Fallback in-memory job retry"""
        if job_id not in self._in_memory_jobs:
            return False
        
        job_data = self._in_memory_jobs[job_id]
        job = job_data["job"]
        
        # Increment retry count
        job.retry_count += 1
        
        if job.retry_count > job.max_retries:
            await self._update_job_status_in_memory(job_id, JobStatus.FAILED)
            return False
        
        # Re-enqueue with delay
        retry_time = datetime.utcnow() + timedelta(seconds=delay_seconds)
        job_data["enqueued_at"] = retry_time
        
        # Insert in priority order
        inserted = False
        for i, item in enumerate(self._in_memory_queue):
            if job_data["priority"] > item["priority"]:
                self._in_memory_queue.insert(i, job_data)
                inserted = True
                break
        
        if not inserted:
            self._in_memory_queue.append(job_data)
        
        await self._update_job_status_in_memory(job_id, JobStatus.RETRYING)
        return True


class AutomationWorker:
    """Worker for processing automation jobs"""
    
    def __init__(self, queue_manager: RedisQueueManager):
        self.queue_manager = queue_manager
        self.running = False
        self.workers = []
        self.max_workers = 5
        self.poll_interval = 1.0  # seconds
    
    async def start(self, num_workers: int = 3):
        """Start worker processes"""
        if self.running:
            logger.warning("Worker is already running")
            return
        
        self.running = True
        self.max_workers = num_workers
        
        # Start worker tasks
        for i in range(num_workers):
            worker_task = asyncio.create_task(self._worker_loop(f"worker-{i}"))
            self.workers.append(worker_task)
        
        logger.info(f"Started {num_workers} automation workers")
    
    async def stop(self):
        """Stop worker processes"""
        if not self.running:
            return
        
        self.running = False
        
        # Cancel all worker tasks
        for worker in self.workers:
            worker.cancel()
        
        # Wait for workers to finish
        await asyncio.gather(*self.workers, return_exceptions=True)
        self.workers.clear()
        
        logger.info("Stopped automation workers")
    
    async def _worker_loop(self, worker_name: str):
        """Main worker loop"""
        logger.info(f"Worker {worker_name} started")
        
        while self.running:
            try:
                # Try to get a job
                job = await self.queue_manager.dequeue_job()
                
                if job:
                    await self._process_job(job, worker_name)
                else:
                    # No jobs available, wait before polling again
                    await asyncio.sleep(self.poll_interval)
                
            except asyncio.CancelledError:
                logger.info(f"Worker {worker_name} cancelled")
                break
            except Exception as e:
                logger.error(f"Error in worker {worker_name}: {e}")
                await asyncio.sleep(self.poll_interval)
        
        logger.info(f"Worker {worker_name} stopped")
    
    async def _process_job(self, job: AutomationJob, worker_name: str):
        """Process a single job"""
        start_time = datetime.utcnow()
        logger.info(f"Worker {worker_name} processing job {job.id}")
        
        try:
            # Import here to avoid circular imports
            from agents.automation_executor import AutomationExecutor
            
            executor = AutomationExecutor()
            result = await executor.execute_automation(job)
            
            execution_time = (datetime.utcnow() - start_time).total_seconds()
            
            job_result = JobResult(
                job_id=job.id,
                status=JobStatus.COMPLETED,
                result=result,
                execution_time=execution_time,
                completed_at=datetime.utcnow()
            )
            
            await self.queue_manager.update_job_status(job.id, JobStatus.COMPLETED, job_result)
            logger.info(f"Worker {worker_name} completed job {job.id} in {execution_time:.2f}s")
            
        except Exception as e:
            execution_time = (datetime.utcnow() - start_time).total_seconds()
            logger.error(f"Worker {worker_name} failed job {job.id}: {e}")
            
            job_result = JobResult(
                job_id=job.id,
                status=JobStatus.FAILED,
                error=str(e),
                execution_time=execution_time,
                completed_at=datetime.utcnow()
            )
            
            await self.queue_manager.update_job_status(job.id, JobStatus.FAILED, job_result)
            
            # Try to retry if retries are available
            if job.retry_count < job.max_retries:
                retry_delay = min(60 * (2 ** job.retry_count), 3600)  # Exponential backoff, max 1 hour
                await self.queue_manager.retry_job(job.id, retry_delay)


# Global instances
queue_manager = RedisQueueManager()
automation_worker = AutomationWorker(queue_manager)
