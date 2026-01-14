"""订阅源数据模型"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Float, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
from app.database.base import Base


class Subscription(Base):
    """订阅源模型"""

    __tablename__ = "subscriptions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True, comment="用户ID")
    name = Column(String(255), nullable=False)
    url = Column(String(2048), nullable=False)
    enabled = Column(Boolean, default=True)
    format_type = Column(String(50), default="unknown")  # 订阅格式类型：clash, v2ray, singbox等
    last_updated = Column(DateTime, nullable=True)
    node_count = Column(Integer, default=0)
    total_traffic = Column(Float, default=0)  # 总流量（单位：GB）
    used_traffic = Column(Float, default=0)   # 已用流量（单位：GB）
    expire_time = Column(DateTime, nullable=True)  # 到期时间
    created_at = Column(DateTime, default=datetime.utcnow)

    # 关系
    user = relationship("User", back_populates="subscriptions")
    nodes = relationship("Node", backref="subscription", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Subscription id={self.id} name={self.name} type={self.format_type} nodes={self.node_count} user={self.user_id}>"
