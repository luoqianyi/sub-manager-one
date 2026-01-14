"""JWT认证工具函数"""
import os
import secrets
from datetime import datetime, timedelta
from typing import Optional
from jose import JWTError, jwt
from passlib.context import CryptContext

# 安全配置
SECRET_KEY = os.getenv("JWT_SECRET_KEY", secrets.token_urlsafe(64))
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 24小时
REFRESH_TOKEN_EXPIRE_DAYS = 7

# 密码哈希上下文 - 改用 pbkdf2_sha256，避免 bcrypt 兼容性问题
pwd_context = CryptContext(
    schemes=["pbkdf2_sha256", "bcrypt"],  # 优先使用 pbkdf2，回退到 bcrypt
    deprecated="auto"
)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    """创建访问令牌"""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire, "type": "access"})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def create_refresh_token(data: dict, expires_delta: Optional[timedelta] = None):
    """创建刷新令牌"""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    to_encode.update({"exp": expire, "type": "refresh"})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def verify_token(token: str) -> Optional[dict]:
    """验证令牌"""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        return None


def get_password_hash(password: str) -> str:
    """获取密码哈希"""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """验证密码"""
    return pwd_context.verify(plain_password, hashed_password)


def create_token_pair(user_id: int, username: str, is_admin: bool = False):
    """创建令牌对（访问令牌 + 刷新令牌）"""
    data = {
        "sub": str(user_id),
        "user_id": user_id,
        "username": username,
        "is_admin": is_admin
    }

    access_token = create_access_token(data)
    refresh_token = create_refresh_token(data)

    expires_in = ACCESS_TOKEN_EXPIRE_MINUTES * 60  # 转换为秒

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "expires_in": expires_in
    }


def generate_subscription_token() -> str:
    """生成订阅令牌（用于创建分享链接）

    Returns:
        64字符的随机安全令牌，可用于 /api/subscribe/{token} 端点
    """
    return secrets.token_urlsafe(48)  # 生成 64 字符的 URL 安全令牌