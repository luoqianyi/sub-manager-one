"""租户模型"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text
from sqlalchemy.sql import func
from app.database.base import Base


class Tenant(Base):
    """租户表"""
    __tablename__ = "tenants"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False, index=True, comment="租户名称")
    identifier = Column(String(50), unique=True, nullable=False, index=True, comment="租户标识符(用于URL/Header)")
    description = Column(Text, nullable=True, comment="租户描述")
    is_active = Column(Boolean, default=True, comment="是否激活")
    is_admin = Column(Boolean, default=False, comment="是否为管理员租户")

    created_at = Column(DateTime, default=func.now(), comment="创建时间")
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), comment="更新时间")

    def __repr__(self):
        return f"<Tenant(id={self.id}, name='{self.name}', identifier='{self.identifier}')>"