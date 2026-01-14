"""订阅管理API"""
from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from typing import List
from datetime import datetime

from app.database import get_db
from app.models import Subscription, Node, User
from app.schemas import (
    SubscriptionCreate,
    SubscriptionUpdate,
    SubscriptionResponse,
)
from app.services import SubscriptionFetcher, SubscriptionParser
from app.services.user_info_extractor import UserInfoExtractor
from app.api.dependencies import get_current_active_user

router = APIRouter(prefix="/api/subscriptions", tags=["subscriptions"])


@router.get("", response_model=List[SubscriptionResponse])
def get_subscriptions(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """获取当前用户的所有订阅源"""
    subscriptions = db.query(Subscription).filter(Subscription.user_id == current_user.id).all()
    return subscriptions


@router.get("/{sub_id}", response_model=SubscriptionResponse)
def get_subscription(
    sub_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """获取单个订阅源"""
    subscription = db.query(Subscription).filter(
        Subscription.id == sub_id,
        Subscription.user_id == current_user.id
    ).first()
    if not subscription:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="订阅不存在或无权限访问")
    return subscription


@router.post("", response_model=SubscriptionResponse, status_code=status.HTTP_201_CREATED)
def create_subscription(
    subscription: SubscriptionCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """创建新的订阅源"""
    # 检查订阅名称是否已存在（在当前用户下）
    existing = db.query(Subscription).filter(
        Subscription.name == subscription.name,
        Subscription.user_id == current_user.id
    ).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="订阅名称已存在")

    db_subscription = Subscription(
        user_id=current_user.id,
        name=subscription.name,
        url=subscription.url,
        enabled=subscription.enabled,
    )
    db.add(db_subscription)
    db.commit()
    db.refresh(db_subscription)
    return db_subscription


@router.put("/{sub_id}", response_model=SubscriptionResponse)
def update_subscription(
    sub_id: int,
    subscription: SubscriptionUpdate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """更新订阅源"""
    db_subscription = db.query(Subscription).filter(
        Subscription.id == sub_id,
        Subscription.user_id == current_user.id
    ).first()
    if not db_subscription:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="订阅不存在或无权限访问")

    # 检查名称是否冲突（在当前用户下）
    if subscription.name:
        existing = db.query(Subscription).filter(
            Subscription.name == subscription.name,
            Subscription.user_id == current_user.id,
            Subscription.id != sub_id
        ).first()
        if existing:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="订阅名称已存在")

    if subscription.name:
        db_subscription.name = subscription.name
    if subscription.url:
        db_subscription.url = subscription.url
    if subscription.enabled is not None:
        db_subscription.enabled = subscription.enabled

    db.commit()
    db.refresh(db_subscription)
    return db_subscription


@router.delete("/{sub_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_subscription(
    sub_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """删除订阅源"""
    db_subscription = db.query(Subscription).filter(
        Subscription.id == sub_id,
        Subscription.user_id == current_user.id
    ).first()
    if not db_subscription:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="订阅不存在或无权限访问")

    # 删除关联的节点
    db.query(Node).filter(Node.subscription_id == sub_id).delete()

    db.delete(db_subscription)
    db.commit()


@router.post("/{sub_id}/update", response_model=SubscriptionResponse)
async def update_subscription_manual(
    sub_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """手动更新单个订阅源"""
    db_subscription = db.query(Subscription).filter(
        Subscription.id == sub_id,
        Subscription.user_id == current_user.id
    ).first()
    if not db_subscription:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="订阅不存在或无权限访问")

    # 获取订阅内容和响应头
    fetcher = SubscriptionFetcher()
    content, headers = await fetcher.fetch(db_subscription.url)

    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="无法获取订阅内容，请检查URL是否正确"
        )

    # 检测订阅格式
    format_type = SubscriptionParser.detect_format(content)
    
    # 提取用户信息（流量、到期时间等）
    user_info = UserInfoExtractor.extract_user_info(content, headers, format_type)
    
    # 解析节点
    nodes = SubscriptionParser.parse_nodes(content, format_type)
    if not nodes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="无法解析订阅内容，格式可能不支持"
        )


    # 清除旧节点
    db.query(Node).filter(Node.subscription_id == sub_id).delete()

    # 保存新节点
    for node in nodes:
        db_node = Node(
            subscription_id=sub_id,
            name=node.get("name", "Unknown"),
            type=node.get("type", "unknown"),
            server=node.get("server", ""),
            port=node.get("port", 0),
            config=node.get("config"),
        )
        db.add(db_node)

    # 更新订阅信息
    db_subscription.format_type = format_type
    db_subscription.node_count = len(nodes)
    db_subscription.last_updated = datetime.utcnow()
    
    # 保存用户信息
    if user_info['total_traffic'] is not None:
        db_subscription.total_traffic = user_info['total_traffic']
    if user_info['used_traffic'] is not None:
        db_subscription.used_traffic = user_info['used_traffic']
    if user_info['expire_time'] is not None:
        db_subscription.expire_time = user_info['expire_time']

    db.commit()
    db.refresh(db_subscription)

    return db_subscription
