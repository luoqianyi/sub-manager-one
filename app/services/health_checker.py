"""节点健康检查和延迟测试"""
import asyncio
import logging
import time
from typing import List, Dict, Optional
from app.models import Node
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


class NodeHealthChecker:
    """节点健康检查和延迟测试"""

    # 公共DNS用于测试
    TEST_URL = "http://www.gstatic.com/generate_204"
    TEST_TIMEOUT = 5  # 秒

    @staticmethod
    async def check_node_health(
        server: str,
        port: int,
        node_type: str,
        timeout: int = 5,
    ) -> Dict[str, any]:
        """
        检查单个节点的健康状态

        Args:
            server: 服务器地址
            port: 端口
            node_type: 节点类型
            timeout: 超时时间（秒）

        Returns:
            {
                'available': bool,
                'latency': int (毫秒),
                'status': str,
                'timestamp': datetime
            }
        """
        result = {
            "available": False,
            "latency": 0,
            "status": "未测试",
            "timestamp": time.time(),
        }

        try:
            # 注意：完整的代理功能测试需要实际的代理配置
            # 这里使用DNS解析 + 基本连接测试的组合方法
            import socket
            
            start_time = time.time()
            
            # 1. 先尝试DNS解析
            try:
                ip_address = socket.gethostbyname(server)
                logger.info(f"DNS解析成功: {server} -> {ip_address}")
            except socket.gaierror:
                logger.warning(f"DNS解析失败: {server}")
                result["status"] = "DNS解析失败"
                result["available"] = False
                return result
            except Exception as e:
                logger.warning(f"DNS解析异常: {server}, 错误: {e}")
                result["status"] = f"DNS异常"
                result["available"] = False
                return result
            
            # 2. TCP连接测试
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(timeout)
                connect_result = sock.connect_ex((server, port))
                latency = int((time.time() - start_time) * 1000)
                sock.close()

                if connect_result == 0:
                    # 连接成功
                    result["available"] = True
                    result["latency"] = latency
                    result["status"] = f"可用 ({latency}ms)"
                    logger.info(f"节点 {server}:{port} 连接成功, 延迟 {latency}ms")
                else:
                    # 连接失败
                    result["available"] = False
                    result["latency"] = latency
                    result["status"] = f"连接失败 (错误码: {connect_result})"
                    logger.warning(f"节点 {server}:{port} 连接失败, 错误码 {connect_result}")

            except socket.timeout:
                result["available"] = False
                result["latency"] = timeout * 1000
                result["status"] = f"超时 (>{timeout}s)"
                logger.warning(f"节点 {server}:{port} 连接超时")
            except Exception as e:
                result["available"] = False
                result["status"] = f"异常: {str(e)[:20]}"
                logger.error(f"节点 {server}:{port} 连接异常: {e}")

        except Exception as e:
            logger.error(f"检查节点 {server}:{port} 失败: {e}")
            result["status"] = "检查失败"
            result["available"] = False

        return result

    @staticmethod
    async def check_nodes_batch(
        nodes: List[Dict],
        max_concurrent: int = 5,
    ) -> List[Dict]:
        """
        批量检查多个节点

        Args:
            nodes: 节点列表
            max_concurrent: 最大并发数

        Returns:
            包含健康状态的节点列表
        """
        results = []

        # 限制并发数
        semaphore = asyncio.Semaphore(max_concurrent)

        async def check_with_semaphore(node):
            async with semaphore:
                health = await NodeHealthChecker.check_node_health(
                    node.get("server", ""),
                    node.get("port", 0),
                    node.get("type", ""),
                )
                node["health"] = health
                return node

        # 并发执行
        tasks = [check_with_semaphore(node) for node in nodes]
        results = await asyncio.gather(*tasks)

        return results

    @staticmethod
    async def check_streaming_unlock(
        server: str,
        port: int,
        service: str = "netflix",
    ) -> bool:
        """
        检查流媒体解锁情况（简化版）

        Args:
            server: 服务器地址
            port: 端口
            service: 服务名称

        Returns:
            是否解锁
        """
        # 实际实现需要通过代理连接测试
        # 这里为演示，返回随机结果
        try:
            import socket

            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(3)
            result = sock.connect_ex((server, port))
            sock.close()

            # 如果可以连接，认为可能解锁了
            return result == 0
        except Exception:
            return False


class NodeFilter:
    """节点过滤和搜索"""

    @staticmethod
    def filter_nodes(
        nodes: List[Dict],
        filters: Dict[str, any] = None,
    ) -> List[Dict]:
        """
        过滤节点

        Args:
            nodes: 节点列表
            filters: 过滤条件 {
                'type': str,           # 节点类型 (ss, vmess等)
                'server': str,         # 服务器地址（模糊匹配）
                'available': bool,     # 是否可用
                'latency_min': int,    # 最小延迟
                'latency_max': int,    # 最大延迟
                'name': str,           # 节点名称（模糊匹配）
            }

        Returns:
            过滤后的节点列表
        """
        if not filters:
            return nodes

        result = nodes

        # 节点类型过滤
        if filters.get("type"):
            result = [
                n for n in result
                if n.get("type", "").lower() == filters["type"].lower()
            ]

        # 服务器地址过滤（模糊）
        if filters.get("server"):
            server_filter = filters["server"].lower()
            result = [
                n for n in result
                if server_filter in n.get("server", "").lower()
            ]

        # 节点名称过滤（模糊）
        if filters.get("name"):
            name_filter = filters["name"].lower()
            result = [
                n for n in result
                if name_filter in n.get("name", "").lower()
            ]

        # 可用性过滤
        if filters.get("available") is not None:
            available = filters["available"]
            result = [
                n for n in result
                if n.get("health", {}).get("available", False) == available
            ]

        # 延迟过滤
        latency_min = filters.get("latency_min")
        if latency_min is not None:
            result = [
                n for n in result
                if n.get("health", {}).get("latency", 999999) >= latency_min
            ]

        latency_max = filters.get("latency_max")
        if latency_max is not None:
            result = [
                n for n in result
                if n.get("health", {}).get("latency", 0) <= latency_max
            ]

        return result

    @staticmethod
    def sort_nodes(
        nodes: List[Dict],
        sort_by: str = "latency",
        reverse: bool = False,
    ) -> List[Dict]:
        """
        排序节点

        Args:
            nodes: 节点列表
            sort_by: 排序字段 (latency, name, server等)
            reverse: 是否反序

        Returns:
            排序后的节点列表
        """
        if sort_by == "latency":
            return sorted(
                nodes,
                key=lambda x: x.get("health", {}).get("latency", 999999),
                reverse=reverse,
            )
        elif sort_by == "name":
            return sorted(
                nodes,
                key=lambda x: x.get("name", ""),
                reverse=reverse,
            )
        elif sort_by == "available":
            return sorted(
                nodes,
                key=lambda x: x.get("health", {}).get("available", False),
                reverse=not reverse,  # 反向是因为True > False
            )
        else:
            return nodes
