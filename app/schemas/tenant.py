"""租户验证模式"""
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class TenantBase(BaseModel):
    """租户基础模式"""
    name: str = Field(..., description="租户名称")
    identifier: str = Field(..., description="租户标识符(用于URL/Header)")
    description: Optional[str] = Field(None, description="租户描述")
    is_active: bool = Field(default=True, description="是否激活")


class TenantCreate(TenantBase):
    """创建租户"""
    pass


class TenantResponse(TenantBase):
    """租户响应模式"""
    id: int
    is_admin: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class MigrationStatus(BaseModel):
    """迁移状态"""
    total_subscriptions: int
    total_nodes: int
    subscriptions_without_tenant: int
    nodes_without_subscription: int
    tenants: int
    migration_needed: bool