"""节点数据模型"""
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, JSON, Text
from datetime import datetime
from app.database.base import Base


class Node(Base):
    """节点模型"""

    __tablename__ = "nodes"

    id = Column(Integer, primary_key=True, index=True)
    subscription_id = Column(Integer, ForeignKey("subscriptions.id", ondelete="CASCADE"))
    name = Column(String(255), nullable=False)
    type = Column(String(50), nullable=False)  # ss, vmess, trojan, vless, etc.
    server = Column(String(255), nullable=False)
    port = Column(Integer, nullable=False)
    config = Column(JSON)  # 完整的节点配置
    created_at = Column(DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<Node id={self.id} name={self.name} type={self.type} server={self.server}:{self.port}>"
