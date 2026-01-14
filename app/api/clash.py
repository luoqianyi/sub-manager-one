"""Clash订阅生成API"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from fastapi.responses import PlainTextResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from typing import Optional
from app.database import get_db
from app.models import Subscription, Node, User
from app.services import ClashConverter
from app.utils.auth import verify_token
from app.models.user import UserSession
from datetime import datetime

router = APIRouter(prefix="/api/clash", tags=["clash"])
security = HTTPBearer(auto_error=False)  # 可选认证


def get_optional_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    db: Session = Depends(get_db)
) -> Optional[User]:
    """获取当前用户（可选认证）- 如果提供了 Bearer token 则验证，否则返回 None"""
    if not credentials:
        return None

    token = credentials.credentials
    payload = verify_token(token)

    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效的令牌",
        )

    if payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效的令牌类型",
        )

    user_id = payload.get("user_id")
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="令牌中缺少用户ID",
        )

    # 查找用户
    user = db.query(User).filter(User.id == user_id, User.is_active == True).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户不存在或已被禁用",
        )

    # 检查会话是否有效
    session = db.query(UserSession).filter(
        UserSession.user_id == user_id,
        UserSession.token == token,
        UserSession.is_active == True
    ).first()

    if not session:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="会话已失效，请重新登录",
        )

    # 检查令牌是否过期
    if session.expires_at and session.expires_at.replace(tzinfo=None) < datetime.utcnow():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="令牌已过期",
        )

    return user


@router.get("/config")
def get_clash_config(
    subscription_id: int = None,
    node_type: str = None,
    token: Optional[str] = Query(None, description="订阅分享令牌（无需认证时使用）"),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user)  # 使用可选认证
):
    """
    生成Clash配置（YAML格式）

    支持两种访问方式：
    1. 认证模式：使用 Bearer token（需要登录）
       GET /api/clash/config
       Authorization: Bearer {access_token}

    2. 分享模式：使用订阅令牌（无需登录）
       GET /api/clash/config?token={subscription_token}

    Args:
        subscription_id: 特定订阅ID（可选）
        node_type: 节点类型过滤（ss/vmess/vless/trojan，可选）
        token: 订阅分享令牌（可选，无需认证时使用）
    """
    # 确定用户身份
    if token:
        # 分享模式：通过令牌获取用户
        user = db.query(User).filter(
            User.subscription_token == token,
            User.is_active == True
        ).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="无效的分享链接"
            )
    elif current_user:
        # 认证模式：使用当前认证用户
        user = current_user
    else:
        # 两种方式都不提供
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="需要认证或有效的分享令牌"
        )

    # 获取用户启用的订阅
    query = db.query(Subscription).filter(
        Subscription.enabled,
        Subscription.user_id == user.id
    )

    if subscription_id:
        # 验证订阅属于该用户
        subscription = db.query(Subscription).filter(
            Subscription.id == subscription_id,
            Subscription.user_id == user.id
        ).first()
        if not subscription:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="订阅不存在或无权限访问")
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

    # 生成Clash配置
    config_yaml = ClashConverter.nodes_to_clash_config(node_dicts)

    return PlainTextResponse(
        config_yaml,
        media_type="text/yaml",
        headers={
            "Content-Disposition": "attachment; filename=clash-config.yaml",
            "X-Content-Type-Options": "nosniff"
        }
    )


@router.get("/subscribe")
def get_clash_subscribe(
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user)
):
    """获取订阅信息"""
    if not current_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="需要认证"
        )

    # 获取当前用户所有启用的订阅
    subscriptions = db.query(Subscription).filter(
        Subscription.enabled,
        Subscription.user_id == current_user.id
    ).all()

    return {
        "subscriptions": [
            {
                "id": sub.id,
                "name": sub.name,
                "url": sub.url,
                "node_count": sub.node_count,
                "last_updated": sub.last_updated,
                "enabled": sub.enabled,
            }
            for sub in subscriptions
        ],
        "total_subscriptions": len(subscriptions),
        "total_nodes": sum(sub.node_count for sub in subscriptions),
    }
