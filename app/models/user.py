"""用户数据模型"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, ForeignKey
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.database.base import Base
from datetime import datetime


class User(Base):
    """用户表 - 替换原有的Tenant概念"""

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(100), unique=True, nullable=False, index=True, comment="用户名")
    password_hash = Column(String(255), nullable=False, comment="密码哈希")
    email = Column(String(255), nullable=True, comment="邮箱")
    is_active = Column(Boolean, default=True, comment="是否激活")
    is_admin = Column(Boolean, default=False, comment="是否为管理员")
    subscription_token = Column(String(64), unique=True, nullable=True, index=True, comment="订阅链接令牌（用于分享订阅配置）")

    created_at = Column(DateTime, default=func.now(), comment="创建时间")
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), comment="更新时间")

    # 关系
    subscriptions = relationship("Subscription", back_populates="user", cascade="all, delete-orphan")
    sessions = relationship("UserSession", back_populates="user", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<User(id={self.id}, username='{self.username}', is_admin={self.is_admin})>"

    def set_password(self, password: str):
        """设置密码 - 使用 pbkdf2_sha256（避免 bcrypt 兼容性问题）"""
        from passlib.handlers.pbkdf2 import pbkdf2_sha256
        self.password_hash = pbkdf2_sha256.hash(password)

    def verify_password(self, password: str) -> bool:
        """验证密码"""
        if not self.password_hash:
            return False
        from passlib.handlers.pbkdf2 import pbkdf2_sha256
        from passlib.handlers.bcrypt import bcrypt

        try:
            # 首先尝试 pbkdf2_sha256
            if self.password_hash.startswith('$pbkdf2'):
                return pbkdf2_sha256.verify(password, self.password_hash)
            # 然后尝试 bcrypt（如果旧数据是 bcrypt 格式）
            elif self.password_hash.startswith('$2'):
                return bcrypt.verify(password, self.password_hash)
            else:
                # 未知格式
                return False
        except Exception:
            return False

    def to_dict(self):
        """转换为字典"""
        return {
            "id": self.id,
            "username": self.username,
            "email": self.email,
            "is_active": self.is_active,
            "is_admin": self.is_admin,
            "created_at": self.created_at,
        }


class UserSession(Base):
    """用户会话表 - 用于JWT token管理"""

    __tablename__ = "user_sessions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True, comment="用户ID")
    token = Column(String(500), unique=True, nullable=False, comment="JWT token")
    refresh_token = Column(String(500), unique=True, nullable=True, comment="刷新token")
    expires_at = Column(DateTime, nullable=False, comment="过期时间")
    is_active = Column(Boolean, default=True, comment="是否有效")

    created_at = Column(DateTime, default=func.now(), comment="创建时间")

    # 关系
    user = relationship("User", back_populates="sessions")

    def __repr__(self):
        return f"<UserSession(user_id={self.user_id}, expires_at={self.expires_at})>"
