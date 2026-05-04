"""System information tool."""
import logging
import platform
from datetime import datetime
from typing import Any

import psutil

logger = logging.getLogger(__name__)


class SystemTool:
    """Get system information."""

    def get_system_info(self) -> dict[str, Any]:
        """Get comprehensive system information."""
        try:
            return {
                "success": True,
                "platform": {
                    "system": platform.system(),
                    "release": platform.release(),
                    "version": platform.version(),
                    "machine": platform.machine(),
                    "processor": platform.processor(),
                    "hostname": platform.node(),
                },
                "cpu": {
                    "physical_cores": psutil.cpu_count(logical=False),
                    "logical_cores": psutil.cpu_count(logical=True),
                    "usage_percent": psutil.cpu_percent(interval=1),
                    "frequency_mhz": psutil.cpu_freq().current if psutil.cpu_freq() else None,
                },
                "memory": {
                    "total_gb": round(psutil.virtual_memory().total / (1024**3), 2),
                    "available_gb": round(psutil.virtual_memory().available / (1024**3), 2),
                    "used_gb": round(psutil.virtual_memory().used / (1024**3), 2),
                    "percent": psutil.virtual_memory().percent,
                },
                "disk": {
                    "total_gb": round(psutil.disk_usage('/').total / (1024**3), 2),
                    "used_gb": round(psutil.disk_usage('/').used / (1024**3), 2),
                    "free_gb": round(psutil.disk_usage('/').free / (1024**3), 2),
                    "percent": psutil.disk_usage('/').percent,
                },
                "timestamp": datetime.now().isoformat()
            }
        except Exception as e:
            logger.error(f"Failed to get system info: {e}")
            return {
                "success": False,
                "error": str(e)
            }

    def get_running_processes(self, limit: int = 10) -> dict[str, Any]:
        """
        Get list of running processes.

        Args:
            limit: Maximum number of processes to return

        Returns:
            Process list dict
        """
        try:
            processes = []
            for proc in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_percent']):
                try:
                    processes.append(proc.info)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue

            # Sort by CPU usage
            processes.sort(key=lambda x: x.get('cpu_percent', 0), reverse=True)

            return {
                "success": True,
                "processes": processes[:limit],
                "total_count": len(processes)
            }
        except Exception as e:
            logger.error(f"Failed to get processes: {e}")
            return {
                "success": False,
                "error": str(e)
            }

    def get_network_info(self) -> dict[str, Any]:
        """Get network interfaces information."""
        try:
            interfaces = {}
            for iface, addrs in psutil.net_if_addrs().items():
                interfaces[iface] = []
                for addr in addrs:
                    interfaces[iface].append({
                        "family": str(addr.family),
                        "address": addr.address,
                        "netmask": addr.netmask,
                    })

            stats = psutil.net_io_counters()

            return {
                "success": True,
                "interfaces": interfaces,
                "io_stats": {
                    "bytes_sent": stats.bytes_sent,
                    "bytes_recv": stats.bytes_recv,
                    "packets_sent": stats.packets_sent,
                    "packets_recv": stats.packets_recv,
                }
            }
        except Exception as e:
            logger.error(f"Failed to get network info: {e}")
            return {
                "success": False,
                "error": str(e)
            }
