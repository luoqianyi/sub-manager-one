"""基于令牌的订阅分享 API - 允许用户通过唯一的订阅链接分享配置"""
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import User, Subscription, Node
from app.services import ClashConverter

router = APIRouter(prefix="/api/subscribe", tags=["subscribe"])


@router.get("/{subscription_token}/config")
def get_user_config_by_token(
    subscription_token: str,
    subscription_id: int = None,
    node_type: str = None,
    db: Session = Depends(get_db)
):
    """
    通过订阅令牌获取 Clash 配置（无需认证）

    这个端点允许用户通过一个唯一的令牌访问自己的订阅配置，
    无需提供 Bearer 令牌。令牌本身就代表了用户身份。

    Args:
        subscription_token: 用户的唯一订阅令牌
        subscription_id: 特定订阅ID（可选，必须属于该用户）
        node_type: 节点类型过滤（ss/vmess/vless/trojan，可选）

    Returns:
        Clash YAML 配置
    """
    # 验证订阅令牌，获取用户
    user = db.query(User).filter(
        User.subscription_token == subscription_token,
        User.is_active == True
    ).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="无效的订阅令牌"
        )

    # 获取用户启用的订阅
    query = db.query(Subscription).filter(
        Subscription.enabled == True,
        Subscription.user_id == user.id
    )

    if subscription_id:
        # 验证订阅属于当前用户
        subscription = db.query(Subscription).filter(
            Subscription.id == subscription_id,
            Subscription.user_id == user.id
        ).first()
        if not subscription:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="订阅不存在"
            )
        query = query.filter(Subscription.id == subscription_id)

    subscriptions = query.all()
    subscription_ids = [sub.id for sub in subscriptions]

    # 如果没有启用的订阅，返回空配置
    if not subscription_ids:
        return PlainTextResponse(
            "proxies: []\nproxy-groups: []\nrules: []",
            media_type="text/yaml",
            headers={
                "Content-Disposition": "attachment; filename=clash-config.yaml",
                "X-Content-Type-Options": "nosniff"
            }
        )

    # 获取所有节点
    node_query = db.query(Node).filter(Node.subscription_id.in_(subscription_ids))

    # 按类型过滤
    if node_type:
        node_query = node_query.filter(Node.type == node_type.lower())

    nodes = node_query.all()

    # 转换为标准格式
    node_dicts = [
        {
            "name": node.name,
            "type": node.type,
            "server": node.server,
            "port": node.port,
            "config": node.config or {},
        }
        for node in nodes
    ]

    # 生成 Clash 配置
    config_yaml = ClashConverter.nodes_to_clash_config(node_dicts)

    return PlainTextResponse(
        config_yaml,
        media_type="text/yaml",
        headers={
            "Content-Disposition": "attachment; filename=clash-config.yaml",
            "X-Content-Type-Options": "nosniff"
        }
    )


@router.get("/{subscription_token}/info")
def get_subscription_info_by_token(
    subscription_token: str,
    db: Session = Depends(get_db)
):
    """
    通过订阅令牌获取订阅信息（无需认证）

    返回用户的所有启用订阅的统计信息。

    Args:
        subscription_token: 用户的唯一订阅令牌

    Returns:
        订阅信息列表
    """
    # 验证订阅令牌，获取用户
    user = db.query(User).filter(
        User.subscription_token == subscription_token,
        User.is_active == True
    ).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="无效的订阅令牌"
        )

    # 获取用户所有启用的订阅
    subscriptions = db.query(Subscription).filter(
        Subscription.enabled == True,
        Subscription.user_id == user.id
    ).all()

    return {
        "subscriptions": [
            {
                "id": sub.id,
                "name": sub.name,
                "url": sub.url,
                "format_type": sub.format_type,
                "node_count": sub.node_count,
                "total_traffic": sub.total_traffic,
                "used_traffic": sub.used_traffic,
                "expire_time": sub.expire_time,
                "last_updated": sub.last_updated,
            }
            for sub in subscriptions
        ],
        "total_subscriptions": len(subscriptions),
        "total_nodes": sum(sub.node_count for sub in subscriptions),
    }
