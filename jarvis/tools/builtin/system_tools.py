"""System information tools for JARVIS."""
import logging
import platform
from datetime import datetime

import psutil

from jarvis.security import Permission
from jarvis.tools import BaseTool, ToolParameter, ToolResult
from jarvis.tools.tool_registry import ParameterType

logger = logging.getLogger(__name__)


class SystemInfoTool(BaseTool):
    """Get system information."""

    @property
    def name(self) -> str:
        return "system_info"

    @property
    def description(self) -> str:
        return "Get detailed system information (CPU, memory, disk, network)"

    @property
    def category(self) -> str:
        return "system"

    @property
    def required_permission(self) -> Permission:
        return Permission.READ

    def parameters(self) -> list[ToolParameter]:
        return [
            ToolParameter(
                name="detail_level",
                type=ParameterType.STRING,
                description="Level of detail: 'basic', 'detailed', or 'full'",
                required=False,
                default="detailed",
                validation=lambda x: x in ['basic', 'detailed', 'full']
            )
        ]

    def execute(self, **kwargs) -> ToolResult:
        """Get system information.

        Args:
            detail_level: Level of detail ('basic', 'detailed', 'full')

        Returns:
            ToolResult with system information
        """
        detail_level = kwargs.get('detail_level', 'detailed')

        try:
            info = {}

            # Basic info (always included)
            info['platform'] = {
                'system': platform.system(),
                'release': platform.release(),
                'version': platform.version(),
                'machine': platform.machine(),
                'processor': platform.processor(),
                'python_version': platform.python_version()
            }

            if detail_level in ['detailed', 'full']:
                # CPU info
                cpu_freq = psutil.cpu_freq()
                info['cpu'] = {
                    'physical_cores': psutil.cpu_count(logical=False),
                    'logical_cores': psutil.cpu_count(logical=True),
                    'current_freq_mhz': cpu_freq.current if cpu_freq else None,
                    'max_freq_mhz': cpu_freq.max if cpu_freq else None,
                    'usage_percent': psutil.cpu_percent(interval=1),
                    'per_cpu_usage': psutil.cpu_percent(interval=1, percpu=True)
                }

                # Memory info
                mem = psutil.virtual_memory()
                info['memory'] = {
                    'total_gb': round(mem.total / (1024**3), 2),
                    'available_gb': round(mem.available / (1024**3), 2),
                    'used_gb': round(mem.used / (1024**3), 2),
                    'percent_used': mem.percent
                }

                # Disk info
                disk = psutil.disk_usage('/')
                info['disk'] = {
                    'total_gb': round(disk.total / (1024**3), 2),
                    'used_gb': round(disk.used / (1024**3), 2),
                    'free_gb': round(disk.free / (1024**3), 2),
                    'percent_used': disk.percent
                }

            if detail_level == 'full':
                # Network info
                net_io = psutil.net_io_counters()
                info['network'] = {
                    'bytes_sent_mb': round(net_io.bytes_sent / (1024**2), 2),
                    'bytes_recv_mb': round(net_io.bytes_recv / (1024**2), 2),
                    'packets_sent': net_io.packets_sent,
                    'packets_recv': net_io.packets_recv
                }

                # Boot time
                boot_time = datetime.fromtimestamp(psutil.boot_time())
                info['boot_time'] = boot_time.isoformat()
                info['uptime_hours'] = round((datetime.now() - boot_time).total_seconds() / 3600, 2)

                # Disk partitions
                partitions = []
                for partition in psutil.disk_partitions():
                    try:
                        usage = psutil.disk_usage(partition.mountpoint)
                        partitions.append({
                            'device': partition.device,
                            'mountpoint': partition.mountpoint,
                            'fstype': partition.fstype,
                            'total_gb': round(usage.total / (1024**3), 2),
                            'used_gb': round(usage.used / (1024**3), 2),
                            'free_gb': round(usage.free / (1024**3), 2),
                            'percent_used': usage.percent
                        })
                    except PermissionError:
                        continue

                info['disk_partitions'] = partitions

            return self.format_success(
                data=info,
                metadata={
                    'detail_level': detail_level,
                    'timestamp': datetime.now().isoformat()
                }
            )

        except Exception as e:
            logger.error(f"Failed to get system info: {e}")
            return self.format_error(f"Failed to get system info: {e}")


class ProcessListTool(BaseTool):
    """List running processes."""

    @property
    def name(self) -> str:
        return "list_processes"

    @property
    def description(self) -> str:
        return "List running processes with resource usage"

    @property
    def category(self) -> str:
        return "system"

    @property
    def required_permission(self) -> Permission:
        return Permission.READ

    def parameters(self) -> list[ToolParameter]:
        return [
            ToolParameter(
                name="sort_by",
                type=ParameterType.STRING,
                description="Sort by: 'cpu', 'memory', 'pid', or 'name'",
                required=False,
                default="cpu",
                validation=lambda x: x in ['cpu', 'memory', 'pid', 'name']
            ),
            ToolParameter(
                name="limit",
                type=ParameterType.INTEGER,
                description="Maximum number of processes to return (0 = all)",
                required=False,
                default=10,
                validation=lambda x: x >= 0
            ),
            ToolParameter(
                name="filter_name",
                type=ParameterType.STRING,
                description="Filter processes by name (case-insensitive substring)",
                required=False,
                default=None
            )
        ]

    def execute(self, **kwargs) -> ToolResult:
        """List running processes.

        Args:
            sort_by: Sort by 'cpu', 'memory', 'pid', or 'name'
            limit: Maximum processes to return (0 = all)
            filter_name: Filter by process name

        Returns:
            ToolResult with process list
        """
        sort_by = kwargs.get('sort_by', 'cpu')
        limit = kwargs.get('limit', 10)
        filter_name = kwargs.get('filter_name')

        try:
            processes = []

            for proc in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_percent', 'status', 'create_time']):
                try:
                    info = proc.info

                    # Filter by name if requested
                    if filter_name:
                        if filter_name.lower() not in info['name'].lower():
                            continue

                    processes.append({
                        'pid': info['pid'],
                        'name': info['name'],
                        'cpu_percent': round(info['cpu_percent'] or 0, 2),
                        'memory_percent': round(info['memory_percent'] or 0, 2),
                        'status': info['status'],
                        'started': datetime.fromtimestamp(info['create_time']).isoformat()
                    })

                except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                    continue

            # Sort processes
            if sort_by == 'cpu':
                processes.sort(key=lambda x: x['cpu_percent'], reverse=True)
            elif sort_by == 'memory':
                processes.sort(key=lambda x: x['memory_percent'], reverse=True)
            elif sort_by == 'pid':
                processes.sort(key=lambda x: x['pid'])
            elif sort_by == 'name':
                processes.sort(key=lambda x: x['name'].lower())

            # Limit results
            total_count = len(processes)
            if limit > 0:
                processes = processes[:limit]

            return self.format_success(
                data=processes,
                metadata={
                    'total_processes': total_count,
                    'returned_processes': len(processes),
                    'sort_by': sort_by,
                    'filter_name': filter_name,
                    'timestamp': datetime.now().isoformat()
                }
            )

        except Exception as e:
            logger.error(f"Failed to list processes: {e}")
            return self.format_error(f"Failed to list processes: {e}")


class GetProcessInfoTool(BaseTool):
    """Get detailed information about a specific process."""

    @property
    def name(self) -> str:
        return "get_process_info"

    @property
    def description(self) -> str:
        return "Get detailed information about a specific process by PID"

    @property
    def category(self) -> str:
        return "system"

    @property
    def required_permission(self) -> Permission:
        return Permission.READ

    def parameters(self) -> list[ToolParameter]:
        return [
            ToolParameter(
                name="pid",
                type=ParameterType.INTEGER,
                description="Process ID (PID)",
                required=True,
                validation=lambda x: x > 0
            )
        ]

    def execute(self, **kwargs) -> ToolResult:
        """Get process information.

        Args:
            pid: Process ID

        Returns:
            ToolResult with process details
        """
        pid = kwargs.get('pid')

        try:
            proc = psutil.Process(pid)

            # Get process info
            with proc.oneshot():
                info = {
                    'pid': proc.pid,
                    'name': proc.name(),
                    'status': proc.status(),
                    'cpu_percent': round(proc.cpu_percent(interval=0.1), 2),
                    'memory_percent': round(proc.memory_percent(), 2),
                    'memory_mb': round(proc.memory_info().rss / (1024**2), 2),
                    'num_threads': proc.num_threads(),
                    'create_time': datetime.fromtimestamp(proc.create_time()).isoformat(),
                    'cwd': proc.cwd() if hasattr(proc, 'cwd') else None,
                    'exe': proc.exe() if hasattr(proc, 'exe') else None,
                    'cmdline': ' '.join(proc.cmdline()) if proc.cmdline() else None
                }

                # Try to get user (may fail on some systems)
                try:
                    info['username'] = proc.username()
                except (psutil.AccessDenied, AttributeError):
                    info['username'] = 'N/A'

                # Get connections count
                try:
                    info['connections_count'] = len(proc.connections())
                except (psutil.AccessDenied, psutil.NoSuchProcess):
                    info['connections_count'] = 'N/A'

                # Get open files count
                try:
                    info['open_files_count'] = len(proc.open_files())
                except (psutil.AccessDenied, psutil.NoSuchProcess):
                    info['open_files_count'] = 'N/A'

            return self.format_success(data=info)

        except psutil.NoSuchProcess:
            return self.format_error(f"Process with PID {pid} not found")
        except psutil.AccessDenied:
            return self.format_error(f"Access denied to process {pid}")
        except Exception as e:
            logger.error(f"Failed to get info for PID {pid}: {e}")
            return self.format_error(f"Failed to get process info: {e}")
