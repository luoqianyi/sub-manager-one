"""认证API端点"""
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from datetime import datetime, timedelta

from app.database import get_db
from app.models.user import User, UserSession
from app.schemas.user import (
    UserCreate,
    UserLogin,
    UserResponse,
    Token,
    TokenData,
    UserUpdate
)
from app.utils.auth import (
    get_password_hash,
    verify_password,
    create_token_pair,
    verify_token,
    generate_subscription_token
)
from app.api.dependencies import get_current_active_user

router = APIRouter(prefix="/api/auth", tags=["认证"])
security = HTTPBearer()


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(user_data: UserCreate, db: Session = Depends(get_db)):
    """用户注册"""
    # 检查用户名是否已存在
    existing_user = db.query(User).filter(User.username == user_data.username).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="用户名已存在"
        )

    # 检查邮箱是否已存在
    if user_data.email:
        existing_email = db.query(User).filter(User.email == user_data.email).first()
        if existing_email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="邮箱已被注册"
            )

    # 创建用户
    user = User(
        username=user_data.username,
        email=user_data.email,
        is_active=True,
        is_admin=False,  # 默认不是管理员
        subscription_token=generate_subscription_token()  # 生成订阅令牌
    )
    user.set_password(user_data.password)

    db.add(user)
    db.commit()
    db.refresh(user)

    return user


@router.post("/login", response_model=Token)
async def login(user_data: UserLogin, db: Session = Depends(get_db)):
    """用户登录"""
    # 查找用户
    user = db.query(User).filter(User.username == user_data.username).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误"
        )

    # 验证密码 - 处理旧数据库兼容性
    try:
        password_valid = user.verify_password(user_data.password)
    except Exception as e:
        # 处理密码哈希格式错误（来自旧数据库的数据）
        import logging
        logging.warning(f"用户 {user_data.username} 的密码哈希格式无效: {str(e)}")
        # 将错误视为密码错误，不会暴露具体的系统错误
        password_valid = False

    if not password_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误"
        )

    # 检查用户是否活跃
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="用户已被禁用"
        )

    # 创建令牌对
    token_data = create_token_pair(
        user_id=user.id,
        username=user.username,
        is_admin=user.is_admin
    )

    # 保存会话到数据库
    expires_at = datetime.utcnow() + timedelta(minutes=60 * 24)  # 24小时
    session = UserSession(
        user_id=user.id,
        token=token_data["access_token"],
        refresh_token=token_data["refresh_token"],
        expires_at=expires_at,
        is_active=True
    )
    db.add(session)
    db.commit()

    return token_data


@router.post("/refresh", response_model=Token)
async def refresh_token(refresh_token: str, db: Session = Depends(get_db)):
    """使用刷新令牌获取新的访问令牌"""
    payload = verify_token(refresh_token)

    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效的刷新令牌"
        )

    # 检查令牌类型
    if payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效的令牌类型"
        )

    user_id = payload.get("user_id")
    username = payload.get("username")
    is_admin = payload.get("is_admin", False)

    # 查找会话
    session = db.query(UserSession).filter(
        UserSession.user_id == user_id,
        UserSession.refresh_token == refresh_token,
        UserSession.is_active == True
    ).first()

    if not session:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="会话已失效"
        )

    # 检查过期时间
    if session.expires_at and session.expires_at.replace(tzinfo=None) < datetime.utcnow():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="刷新令牌已过期"
        )

    # 生成新的令牌对
    new_token_data = create_token_pair(
        user_id=user_id,
        username=username,
        is_admin=is_admin
    )

    # 更新会话
    session.token = new_token_data["access_token"]
    session.refresh_token = new_token_data["refresh_token"]
    session.expires_at = datetime.utcnow() + timedelta(minutes=60 * 24)
    db.commit()

    return new_token_data


@router.post("/logout")
async def logout(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """用户登出"""
    token = credentials.credentials
    payload = verify_token(token)

    if payload and payload.get("user_id"):
        # 使当前会话失效
        db.query(UserSession).filter(
            UserSession.user_id == payload["user_id"],
            UserSession.token == token
        ).update({"is_active": False})
        db.commit()

    return {"message": "已成功登出"}


@router.post("/logout-all")
async def logout_all(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """登出所有设备"""
    token = credentials.credentials
    payload = verify_token(token)

    if payload and payload.get("user_id"):
        # 使该用户的所有会话失效
        db.query(UserSession).filter(
            UserSession.user_id == payload["user_id"]
        ).update({"is_active": False})
        db.commit()

    return {"message": "已登出所有设备"}


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(
    current_user: User = Depends(get_current_active_user)
):
    """获取当前用户信息"""
    return current_user


@router.put("/me", response_model=UserResponse)
async def update_current_user(
    user_update: UserUpdate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """更新当前用户信息"""
    if user_update.email:
        # 检查邮箱是否已被其他用户使用
        existing = db.query(User).filter(
            User.email == user_update.email,
            User.id != current_user.id
        ).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="邮箱已被其他用户使用"
            )
        current_user.email = user_update.email

    if user_update.password:
        current_user.set_password(user_update.password)

    db.commit()
    db.refresh(current_user)
    return current_user


@router.delete("/me")
async def delete_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """删除当前用户账户"""
    # 使所有会话失效
    db.query(UserSession).filter(
        UserSession.user_id == current_user.id
    ).update({"is_active": False})

    # 删除用户
    db.delete(current_user)
    db.commit()

    return {"message": "账户已删除"}


@router.get("/subscription-token")
async def get_subscription_token(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """获取当前用户的订阅令牌

    订阅令牌可用于生成分享链接，允许无需认证就能访问用户的订阅配置。
    链接格式: /api/subscribe/{token}/config

    Returns:
        包含订阅令牌的对象
    """
    if not current_user.subscription_token:
        # 如果用户没有订阅令牌（旧用户），生成一个
        current_user.subscription_token = generate_subscription_token()
        db.commit()
        db.refresh(current_user)

    return {
        "subscription_token": current_user.subscription_token,
        "config_url": f"/api/subscribe/{current_user.subscription_token}/config",
        "info_url": f"/api/subscribe/{current_user.subscription_token}/info",
    }


@router.post("/subscription-token/refresh")
async def refresh_subscription_token(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """刷新用户的订阅令牌

    刷新订阅令牌会生成一个新的令牌，旧令牌将立即失效。
    这可用于撤销分享链接的访问权限。

    Returns:
        包含新的订阅令牌的对象
    """
    current_user.subscription_token = generate_subscription_token()
    db.commit()
    db.refresh(current_user)

    return {
        "subscription_token": current_user.subscription_token,
        "message": "订阅令牌已刷新，旧令牌已失效",
        "config_url": f"/api/subscribe/{current_user.subscription_token}/config",
        "info_url": f"/api/subscribe/{current_user.subscription_token}/info",
    }