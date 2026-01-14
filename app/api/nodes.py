"""节点查询API"""
from fastapi import APIRouter, Depends, Query, HTTPException, status
import asyncio
import logging
import time
from sqlalchemy.orm import Session
from typing import List, Optional, Dict, Any
from app.database import get_db
from app.models import Node, Subscription, User
from app.schemas import NodeResponse
from app.services.health_checker import NodeFilter, NodeHealthChecker
from app.api.dependencies import get_current_active_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/nodes", tags=["nodes"])

# 内存缓存存储节点健康状态
health_cache: Dict[int, Dict[str, Any]] = {}


@router.post("/{node_id}/health-check")
async def check_node_health(node_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """检查单个节点的健康状态"""
    # 查找节点并验证用户权限
    node = db.query(Node).join(Subscription, Node.subscription_id == Subscription.id).filter(
        Node.id == node_id,
        Subscription.user_id == current_user.id
    ).first()
    if not node:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="节点不存在或无权限访问")

    # 执行健康检查
    health = await NodeHealthChecker.check_node_health(
        server=node.server,
        port=node.port,
        node_type=node.type,
    )

    # 更新缓存
    health_cache[node_id] = health

    return {
        "node_id": node.id,
        "name": node.name,
        "server": node.server,
        "port": node.port,
        "type": node.type,
        **health  # 包含 available, latency, status, timestamp
    }


@router.get("")
async def get_nodes(
    subscription_id: Optional[int] = None,
    node_type: Optional[str] = None,
    server: Optional[str] = None,
    name: Optional[str] = None,
    sort_by: str = Query("name", description="排序字段: name, latency, available"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """获取节点列表（立即返回，后台进行健康检查）"""
    query = db.query(
        Node.id,
        Node.subscription_id,
        Node.name,
        Node.type,
        Node.server,
        Node.port,
        Node.config,
        Node.created_at,
        Subscription.name.label("subscription_name"),
    ).join(Subscription, Node.subscription_id == Subscription.id).filter(
        Subscription.user_id == current_user.id
    )

    if subscription_id:
        # 验证订阅属于当前用户
        subscription = db.query(Subscription).filter(
            Subscription.id == subscription_id,
            Subscription.user_id == current_user.id
        ).first()
        if not subscription:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="订阅不存在或无权限访问")
        query = query.filter(Node.subscription_id == subscription_id)

    nodes = query.all()

    # 转换为字典格式
    result = []
    for node in nodes:
        # 从缓存获取健康状态，如果没有则返回"未测试"状态
        cached_health = health_cache.get(node.id)
        if cached_health:
            health = cached_health
        else:
            health = {
                "available": None,  # None 表示未测试
                "latency": 0,
                "status": "未测试",
                "timestamp": 0
            }

        node_dict = {
            "id": node.id,
            "subscription_id": node.subscription_id,
            "subscription_name": node.subscription_name,
            "name": node.name,
            "type": node.type,
            "server": node.server,
            "port": node.port,
            "config": node.config,
            "created_at": node.created_at,
            "health": health
        }
        result.append(node_dict)

    # 应用客户端过滤
    filters = {}
    if node_type:
        filters["type"] = node_type
    if server:
        filters["server"] = server
    if name:
        filters["name"] = name

    if filters:
        result = NodeFilter.filter_nodes(result, filters)

    # 排序（如果有健康数据则按健康数据排序，否则按名称）
    if sort_by == "latency" and any(n.get("health", {}).get("latency", 0) > 0 for n in result):
        result = NodeFilter.sort_nodes(result, sort_by=sort_by)
    else:
        result = NodeFilter.sort_nodes(result, sort_by="name")

    return result


async def background_health_check(nodes: List[Dict]):
    """后台执行健康检查，每个节点测试完成后立即更新缓存"""
    try:
        logger.info(f"开始后台健康检查，共 {len(nodes)} 个节点")

        # 为每个节点创建独立的任务，测试完成后立即更新缓存
        tasks = []
        for node in nodes:
            task = asyncio.create_task(check_single_node_health(node))
            tasks.append(task)

        # 等待所有任务完成（但每个任务会独立更新缓存）
        await asyncio.gather(*tasks, return_exceptions=True)

        logger.info(f"后台健康检查完成，共 {len(nodes)} 个节点")

    except Exception as e:
        logger.error(f"后台健康检查失败: {e}")


async def check_single_node_health(node: Dict):
    """检查单个节点健康状态，完成后立即更新缓存"""
    try:
        node_id = node.get("id")
        node_name = node.get("name")

        # 执行健康检查
        health = await NodeHealthChecker.check_node_health(
            server=node.get("server"),
            port=node.get("port"),
            node_type=node.get("type"),
        )

        # 立即更新缓存
        health_cache[node_id] = health
        logger.info(f"节点 {node_name} 测试完成: {health['status']} (延迟: {health.get('latency', 'N/A')}ms)")

    except Exception as e:
        logger.error(f"节点 {node.get('name')} 测试失败: {e}")
        # 即使失败也更新缓存，标记为不可用
        health_cache[node.get("id")] = {
            "available": False,
            "latency": 0,
            "status": f"测试失败: {str(e)}",
            "timestamp": int(time.time())
        }


# 存储当前正在进行的批量检查任务，用于支持中断
batch_check_tasks: Dict[int, Dict[str, Any]] = {}


async def batch_health_check_with_concurrency_limit(node_list: List[Dict], user_id: int):
    """
    批量检查节点，限制并发数为5个
    每个批次完成后实时更新缓存和数据库
    """
    try:
        max_concurrent = 5
        semaphore = asyncio.Semaphore(max_concurrent)
        task_id = id(asyncio.current_task())

        # 记录任务
        batch_check_tasks[user_id] = {
            "task_id": task_id,
            "total": len(node_list),
            "completed": 0,
            "cancelled": False
        }

        logger.info(f"开始批量健康检查，共 {len(node_list)} 个节点，最大并发数: {max_concurrent}")

        async def check_with_semaphore(node):
            """检查单个节点，使用信号量限制并发"""
            async with semaphore:
                # 检查是否被中断
                if batch_check_tasks.get(user_id, {}).get("cancelled"):
                    health_cache[node["id"]] = {
                        "available": None,
                        "latency": 0,
                        "status": "[Request interrupted by user]",
                        "timestamp": int(time.time())
                    }
                    logger.info(f"节点 {node['name']} 测试已被用户中断")
                    return node

                # 执行健康检查
                health = await NodeHealthChecker.check_node_health(
                    server=node.get("server"),
                    port=node.get("port"),
                    node_type=node.get("type"),
                )

                # 立即更新缓存
                health_cache[node["id"]] = health

                # 更新任务进度
                if user_id in batch_check_tasks:
                    batch_check_tasks[user_id]["completed"] += 1
                    logger.info(
                        f"节点 {node['name']} 测试完成: {health['status']} "
                        f"({batch_check_tasks[user_id]['completed']}/{batch_check_tasks[user_id]['total']})"
                    )

                return node

        # 并发执行所有检查，Semaphore 会自动限制并发为5个
        tasks = [check_with_semaphore(node) for node in node_list]
        await asyncio.gather(*tasks, return_exceptions=True)

        # 完成后删除任务记录
        if user_id in batch_check_tasks:
            del batch_check_tasks[user_id]

        logger.info(f"批量健康检查完成，共 {len(node_list)} 个节点")

    except Exception as e:
        logger.error(f"批量健康检查失败: {e}")
        # 标记所有未完成的节点为失败
        for node in node_list:
            if node["id"] in health_cache and health_cache[node["id"]].get("status") == "正在测试...":
                health_cache[node["id"]] = {
                    "available": False,
                    "latency": 0,
                    "status": f"检查失败: {str(e)[:30]}",
                    "timestamp": int(time.time())
                }


@router.post("/batch-health-check")
async def batch_health_check(
    node_ids: str = Query(None, description="节点ID列表，用逗号分隔，为空则测试所有节点"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """触发批量健康检查 - 立即返回，后台执行，并发限制为5"""
    if not node_ids:
        # 测试当前用户的所有节点
        nodes = db.query(Node).join(Subscription, Node.subscription_id == Subscription.id).filter(
            Subscription.user_id == current_user.id
        ).all()
    else:
        # 测试指定节点
        try:
            ids = [int(id_str) for id_str in node_ids.split(",")]
            nodes = db.query(Node).join(Subscription, Node.subscription_id == Subscription.id).filter(
                Node.id.in_(ids),
                Subscription.user_id == current_user.id
            ).all()
        except ValueError:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="无效的节点ID格式")

    if not nodes:
        return {"message": "没有找到要测试的节点", "count": 0}

    # 转换为字典格式
    node_list = []
    for node in nodes:
        node_list.append({
            "id": node.id,
            "name": node.name,
            "server": node.server,
            "port": node.port,
            "type": node.type
        })

    # 为每个节点设置初始状态为"正在测试..."
    for node in node_list:
        health_cache[node["id"]] = {
            "available": None,
            "latency": 0,
            "status": "正在测试...",
            "timestamp": int(time.time())
        }

    # 启动后台任务，使用并发控制（最多5个并发）
    asyncio.create_task(batch_health_check_with_concurrency_limit(node_list, current_user.id))

    logger.info(f"批量健康检查已启动，共 {len(node_list)} 个节点，最大并发数: 5")
    return {
        "message": "批量测试已启动",
        "count": len(node_list),
        "nodes": [{"id": n["id"], "name": n["name"]} for n in node_list]
    }


@router.post("/batch-health-check/cancel")
async def cancel_batch_health_check(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """取消当前用户的批量健康检查任务"""
    if current_user.id in batch_check_tasks:
        batch_check_tasks[current_user.id]["cancelled"] = True
        logger.info(f"用户 {current_user.username} 已取消批量健康检查")
        return {
            "message": "批量检查已被取消",
            "cancelled": True
        }
    else:
        return {
            "message": "没有进行中的批量检查任务",
            "cancelled": False
        }


@router.get("/health-status")
async def get_health_status(
    node_ids: str = Query(None, description="节点ID列表，用逗号分隔"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """获取指定节点的最新健康状态"""
    # 如果没有指定节点ID，返回当前用户所有节点的健康状态
    if not node_ids:
        # 获取当前用户的所有节点ID
        nodes = db.query(Node.id).join(Subscription, Node.subscription_id == Subscription.id).filter(
            Subscription.user_id == current_user.id
        ).all()
        result = {}
        for node in nodes:
            node_id = node.id
            if node_id in health_cache:
                result[node_id] = health_cache[node_id]
            else:
                result[node_id] = {
                    "available": None,
                    "latency": 0,
                    "status": "未测试",
                    "timestamp": 0
                }
        return result

    try:
        ids = [int(id_str) for id_str in node_ids.split(",")]
        # 验证这些节点属于当前用户
        valid_nodes = db.query(Node.id).join(Subscription, Node.subscription_id == Subscription.id).filter(
            Node.id.in_(ids),
            Subscription.user_id == current_user.id
        ).all()
        valid_ids = {node.id for node in valid_nodes}

        result = {}
        for node_id in ids:
            if node_id not in valid_ids:
                result[node_id] = {
                    "error": "节点不存在或无权限访问"
                }
            elif node_id in health_cache:
                result[node_id] = health_cache[node_id]
            else:
                result[node_id] = {
                    "available": None,
                    "latency": 0,
                    "status": "未测试",
                    "timestamp": 0
                }
        return result
    except ValueError:
        return {"error": "无效的节点ID格式"}


@router.get("/stats")
def get_nodes_stats(db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """获取节点统计信息"""
    # 只统计当前用户的数据
    total_nodes = db.query(Node).join(Subscription, Node.subscription_id == Subscription.id).filter(
        Subscription.user_id == current_user.id
    ).count()
    total_subscriptions = db.query(Subscription).filter(Subscription.user_id == current_user.id).count()
    enabled_subscriptions = db.query(Subscription).filter(
        Subscription.user_id == current_user.id,
        Subscription.enabled
    ).count()

    # 按类型统计当前用户的节点
    type_stats = {}
    nodes = db.query(Node).join(Subscription, Node.subscription_id == Subscription.id).filter(
        Subscription.user_id == current_user.id
    ).all()
    for node in nodes:
        node_type = node.type.upper()
        type_stats[node_type] = type_stats.get(node_type, 0) + 1

    # 统计当前用户节点的健康状态
    user_node_ids = {node.id for node in nodes}
    healthy_count = sum(1 for node_id, h in health_cache.items() if node_id in user_node_ids and h.get("available") is True)
    unhealthy_count = sum(1 for node_id, h in health_cache.items() if node_id in user_node_ids and h.get("available") is False)
    testing_count = len(user_node_ids) - healthy_count - unhealthy_count

    return {
        "total_nodes": total_nodes,
        "total_subscriptions": total_subscriptions,
        "enabled_subscriptions": enabled_subscriptions,
        "nodes_by_type": type_stats,
        "health_stats": {
            "available": healthy_count,
            "unavailable": unhealthy_count,
            "testing": testing_count,
            "cached": len(user_node_ids)
        }
    }


@router.get("/{node_id}")
def get_node(node_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """获取单个节点详细信息"""
    # 查找节点并验证用户权限
    node = db.query(Node).join(Subscription, Node.subscription_id == Subscription.id).filter(
        Node.id == node_id,
        Subscription.user_id == current_user.id
    ).first()
    if not node:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="节点不存在或无权限访问")

    # 获取订阅信息
    subscription = db.query(Subscription).filter(Subscription.id == node.subscription_id).first()

    # 获取健康状态
    health = health_cache.get(node_id, {
        "available": None,
        "latency": 0,
        "status": "未测试",
        "timestamp": 0
    })

    return {
        "id": node.id,
        "subscription_id": node.subscription_id,
        "subscription_name": subscription.name if subscription else "Unknown",
        "name": node.name,
        "type": node.type,
        "server": node.server,
        "port": node.port,
        "config": node.config,
        "created_at": node.created_at,
        "health": health
    }