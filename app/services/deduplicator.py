"""节点去重模块 - 根据服务器地址和端口去重"""
import hashlib
import logging
from typing import List, Dict, Any, Set

logger = logging.getLogger(__name__)


class NodeDeduplicator:
    """节点去重器"""

    @staticmethod
    def calculate_hash(node: Dict[str, Any]) -> str:
        """
        计算节点的唯一哈希值

        Args:
            node: 节点信息字典

        Returns:
            哈希值（基于服务器、端口和类型）
        """
        # 使用服务器地址、端口和类型组合作为唯一标识
        key = f"{node.get('server', '')}:{node.get('port', 0)}:{node.get('type', '')}"
        return hashlib.md5(key.encode()).hexdigest()

    @staticmethod
    def deduplicate(nodes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        去除重复节点，保留第一个出现的

        Args:
            nodes: 节点列表

        Returns:
            去重后的节点列表
        """
        seen: Set[str] = set()
        result = []

        for node in nodes:
            node_hash = NodeDeduplicator.calculate_hash(node)

            if node_hash not in seen:
                seen.add(node_hash)
                result.append(node)
            else:
                logger.debug(
                    f"去除重复节点: {node.get('name', 'unknown')} "
                    f"({node.get('server', 'unknown')}:{node.get('port', 0)})"
                )

        logger.info(f"去重完成: {len(nodes)} -> {len(result)} 个节点")
        return result

    @staticmethod
    def get_duplicates(nodes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        获取重复的节点列表

        Args:
            nodes: 节点列表

        Returns:
            重复的节点列表
        """
        seen: Dict[str, List[Dict[str, Any]]] = {}

        for node in nodes:
            node_hash = NodeDeduplicator.calculate_hash(node)

            if node_hash not in seen:
                seen[node_hash] = []

            seen[node_hash].append(node)

        # 返回所有出现超过一次的节点
        duplicates = []
        for hash_val, node_list in seen.items():
            if len(node_list) > 1:
                duplicates.extend(node_list[1:])  # 保留第一个，其他作为重复

        return duplicates
