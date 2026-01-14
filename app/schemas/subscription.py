"""Pydantic数据验证模式"""
from pydantic import BaseModel, HttpUrl, Field
from datetime import datetime
from typing import Optional


class SubscriptionBase(BaseModel):
    """订阅源基础模式"""

    name: str = Field(..., min_length=1, max_length=255)
    url: str = Field(..., max_length=2048)
    enabled: bool = True


class SubscriptionCreate(SubscriptionBase):
    """创建订阅源"""
    # tenant_id 通过请求头或上下文自动获取，不需要在请求体中指定
    pass


class SubscriptionUpdate(BaseModel):
    """更新订阅源"""

    name: Optional[str] = Field(None, min_length=1, max_length=255)
    url: Optional[str] = Field(None, max_length=2048)
    enabled: Optional[bool] = None


class SubscriptionResponse(SubscriptionBase):
    """订阅源响应模式"""

    id: int
    format_type: str = "unknown"  # 订阅格式类型：clash, v2ray, singbox等
    last_updated: Optional[datetime]
    node_count: int
    total_traffic: float = 0  # 总流量（GB）
    used_traffic: float = 0   # 已用流量（GB）
    expire_time: Optional[datetime] = None  # 到期时间
    created_at: datetime

    class Config:
        from_attributes = True
