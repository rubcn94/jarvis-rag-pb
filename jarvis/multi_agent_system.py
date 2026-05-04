"""Multi-agent orchestration system for JARVIS."""

import asyncio
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

logger = logging.getLogger(__name__)


class AgentRole(Enum):
    """Agent role types."""
    COORDINATOR = "coordinator"  # Coordinates other agents
    RESEARCHER = "researcher"    # Gathers information
    EXECUTOR = "executor"        # Executes tasks
    VALIDATOR = "validator"      # Validates results
    SPECIALIST = "specialist"    # Domain-specific expert


class AgentStatus(Enum):
    """Agent execution status."""
    IDLE = "idle"
    WORKING = "working"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class AgentTask:
    """Task for an agent."""
    id: str
    description: str
    agent_role: AgentRole
    priority: int = 5  # 1-10, higher = more urgent
    dependencies: list[str] = field(default_factory=list)  # Task IDs this depends on
    result: Any = None
    status: AgentStatus = AgentStatus.IDLE
    error: str | None = None


@dataclass
class Agent:
    """Individual agent in the system."""
    id: str
    name: str
    role: AgentRole
    capabilities: list[str]  # What this agent can do
    executor: Callable  # Function that executes tasks
    status: AgentStatus = AgentStatus.IDLE
    current_task: AgentTask | None = None


class MultiAgentOrchestrator:
    """Orchestrate multiple agents working together."""

    def __init__(self, max_concurrent: int = 3):
        """
        Initialize orchestrator.

        Args:
            max_concurrent: Max number of agents working concurrently
        """
        self.agents: dict[str, Agent] = {}
        self.tasks: dict[str, AgentTask] = {}
        self.max_concurrent = max_concurrent
        self.task_queue: list[AgentTask] = []

    def register_agent(self, agent: Agent):
        """Register an agent."""
        self.agents[agent.id] = agent
        logger.info(f"Registered agent: {agent.name} ({agent.role.value})")

    def add_task(self, task: AgentTask):
        """Add a task to the queue."""
        self.tasks[task.id] = task
        self.task_queue.append(task)
        logger.info(f"Added task: {task.description}")

    def get_available_agents(self, role: AgentRole | None = None) -> list[Agent]:
        """Get available agents, optionally filtered by role."""
        available = [a for a in self.agents.values() if a.status == AgentStatus.IDLE]

        if role:
            available = [a for a in available if a.role == role]

        return available

    def can_execute_task(self, task: AgentTask) -> bool:
        """Check if task dependencies are met."""
        for dep_id in task.dependencies:
            dep_task = self.tasks.get(dep_id)
            if not dep_task or dep_task.status != AgentStatus.COMPLETED:
                return False
        return True

    def assign_task(self, task: AgentTask, agent: Agent):
        """Assign task to agent."""
        agent.status = AgentStatus.WORKING
        agent.current_task = task
        task.status = AgentStatus.WORKING
        logger.info(f"Assigned task '{task.description}' to agent '{agent.name}'")

    def execute_task(self, task: AgentTask, agent: Agent) -> Any:
        """Execute a task with an agent."""
        try:
            logger.info(f"Agent {agent.name} executing: {task.description}")

            # Execute task using agent's executor function
            result = agent.executor(task)

            task.result = result
            task.status = AgentStatus.COMPLETED
            agent.status = AgentStatus.IDLE
            agent.current_task = None

            logger.info(f"Agent {agent.name} completed task successfully")
            return result

        except Exception as e:
            logger.error(f"Agent {agent.name} failed: {e}")
            task.status = AgentStatus.FAILED
            task.error = str(e)
            agent.status = AgentStatus.IDLE
            agent.current_task = None
            raise

    def run_sequential(self) -> dict[str, Any]:
        """
        Run tasks sequentially (one at a time).

        Returns:
            Dictionary mapping task IDs to results
        """
        results = {}

        # Sort tasks by priority
        sorted_tasks = sorted(self.task_queue, key=lambda t: t.priority, reverse=True)

        for task in sorted_tasks:
            if not self.can_execute_task(task):
                logger.warning(f"Skipping task {task.id}: dependencies not met")
                continue

            # Find suitable agent
            available = self.get_available_agents(task.agent_role)
            if not available:
                logger.warning(f"No available agent for task {task.id}")
                continue

            agent = available[0]
            self.assign_task(task, agent)

            try:
                result = self.execute_task(task, agent)
                results[task.id] = result
            except Exception as e:
                results[task.id] = {"error": str(e)}

        return results

    async def run_parallel(self) -> dict[str, Any]:
        """
        Run tasks in parallel (respecting dependencies and max_concurrent).

        Returns:
            Dictionary mapping task IDs to results
        """
        results = {}
        active_tasks = []

        # Sort by priority
        sorted_tasks = sorted(self.task_queue, key=lambda t: t.priority, reverse=True)
        pending_tasks = list(sorted_tasks)

        while pending_tasks or active_tasks:
            # Start new tasks if we have capacity
            while len(active_tasks) < self.max_concurrent and pending_tasks:
                # Find next executable task
                next_task = None
                for task in pending_tasks:
                    if self.can_execute_task(task):
                        available = self.get_available_agents(task.agent_role)
                        if available:
                            next_task = task
                            agent = available[0]
                            break

                if not next_task:
                    break  # No executable tasks right now

                # Assign and start task
                pending_tasks.remove(next_task)
                self.assign_task(next_task, agent)

                # Create async task
                async_task = asyncio.create_task(
                    self._execute_async(next_task, agent)
                )
                active_tasks.append((next_task.id, async_task))

            # Wait for at least one task to complete
            if active_tasks:
                done, pending = await asyncio.wait(
                    [t[1] for t in active_tasks],
                    return_when=asyncio.FIRST_COMPLETED
                )

                # Collect results
                for task_tuple in list(active_tasks):
                    task_id, async_task = task_tuple
                    if async_task in done:
                        try:
                            result = await async_task
                            results[task_id] = result
                        except Exception as e:
                            results[task_id] = {"error": str(e)}
                        active_tasks.remove(task_tuple)
            else:
                break  # No active tasks and can't start new ones

        return results

    async def _execute_async(self, task: AgentTask, agent: Agent) -> Any:
        """Execute task asynchronously."""
        # Run in executor to avoid blocking
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self.execute_task, task, agent)

    def get_status_summary(self) -> dict[str, Any]:
        """Get summary of orchestrator status."""
        return {
            "total_agents": len(self.agents),
            "total_tasks": len(self.tasks),
            "agents_working": len([a for a in self.agents.values() if a.status == AgentStatus.WORKING]),
            "tasks_completed": len([t for t in self.tasks.values() if t.status == AgentStatus.COMPLETED]),
            "tasks_failed": len([t for t in self.tasks.values() if t.status == AgentStatus.FAILED]),
            "tasks_pending": len([t for t in self.task_queue if t.status == AgentStatus.IDLE])
        }


# Example agent executor functions
def research_executor(task: AgentTask) -> dict:
    """Example researcher agent executor."""
    # Simulate research
    return {"findings": f"Research results for: {task.description}"}


def execution_executor(task: AgentTask) -> dict:
    """Example executor agent."""
    # Simulate execution
    return {"output": f"Executed: {task.description}"}


def validation_executor(task: AgentTask) -> dict:
    """Example validator agent."""
    # Simulate validation
    return {"valid": True, "message": "Validation passed"}
