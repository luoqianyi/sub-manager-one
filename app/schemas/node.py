"""节点数据验证模式"""
from pydantic import BaseModel
from datetime import datetime
from typing import Optional, Dict, Any


class NodeBase(BaseModel):
    """节点基础模式"""

    name: str
    type: str  # ss, vmess, trojan, vless等
    server: str
    port: int
    config: Optional[Dict[str, Any]] = None


class NodeCreate(NodeBase):
    """创建节点"""

    subscription_id: int


class NodeResponse(NodeBase):
    """节点响应模式"""

    id: int
    subscription_id: int
    created_at: datetime

    class Config:
        from_attributes = True
