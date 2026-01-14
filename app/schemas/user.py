"""用户验证模式"""
from pydantic import BaseModel, Field, field_validator
from typing import Optional
from datetime import datetime


class UserBase(BaseModel):
    """用户基础模式"""
    username: str = Field(..., min_length=3, max_length=100, description="用户名")
    email: Optional[str] = Field(None, description="邮箱")

    @field_validator('email')
    @classmethod
    def validate_email(cls, v):
        """验证邮箱格式（仅在提供时验证）"""
        if v is None:
            return v
        # 简单的邮箱验证
        if '@' not in v or '.' not in v:
            raise ValueError('邮箱格式不正确')
        return v.lower()


class UserCreate(UserBase):
    """创建用户"""
    password: str = Field(..., min_length=6, max_length=100, description="密码")


class UserLogin(BaseModel):
    """用户登录"""
    username: str = Field(..., description="用户名")
    password: str = Field(..., description="密码")


class UserResponse(UserBase):
    """用户响应"""
    id: int
    is_active: bool
    is_admin: bool
    created_at: datetime

    class Config:
        from_attributes = True


class Token(BaseModel):
    """Token响应"""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int  # 秒


class TokenData(BaseModel):
    """Token数据"""
    user_id: Optional[int] = None
    username: Optional[str] = None
    is_admin: bool = False


class UserUpdate(BaseModel):
    """更新用户信息"""
    email: Optional[str] = None
    password: Optional[str] = Field(None, min_length=6, max_length=100, description="新密码")

    @field_validator('email')
    @classmethod
    def validate_email(cls, v):
        """验证邮箱格式（仅在提供时验证）"""
        if v is None:
            return v
        # 简单的邮箱验证
        if '@' not in v or '.' not in v:
            raise ValueError('邮箱格式不正确')
        return v.lower()
