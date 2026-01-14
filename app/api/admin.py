"""管理API - 管理员功能"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from sqlalchemy import text
from datetime import datetime

from app.database import get_db
from app.models import User, Subscription, Tenant
from app.schemas import TenantCreate, TenantResponse, MigrationStatus
from app.api.dependencies import get_current_admin_user
from app.utils.auth import get_password_hash, generate_subscription_token

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.post("/migrate", status_code=status.HTTP_200_OK)
def migrate_data(current_user: User = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    """
    执行数据迁移到用户系统

    将所有现有数据绑定到管理员用户
    """
    try:
        # 检查users表是否存在
        result = db.execute(text("SELECT name FROM sqlite_master WHERE type='table' AND name='users'"))
        users_table_exists = result.fetchone() is not None

        if not users_table_exists:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="users表不存在，请先初始化数据库"
            )

        # 检查是否存在admin用户
        result = db.execute(text("SELECT id FROM users WHERE username = 'admin'"))
        admin_user = result.fetchone()

        if not admin_user:
            # 创建admin用户
            password_hash = get_password_hash("admin123")
            db.execute(text(
                "INSERT INTO users (username, password_hash, email, is_active, is_admin, created_at, updated_at) "
                "VALUES (:username, :password_hash, :email, :is_active, :is_admin, :created_at, :updated_at)"
            ), {
                "username": "admin",
                "password_hash": password_hash,
                "email": "admin@example.com",
                "is_active": 1,
                "is_admin": 1,
                "created_at": datetime.now().isoformat(),
                "updated_at": datetime.now().isoformat()
            })
            db.commit()

            result = db.execute(text("SELECT id FROM users WHERE username = 'admin'"))
            admin_user = result.fetchone()

        admin_user_id = admin_user.id

        # 检查subscriptions表结构
        result = db.execute(text("PRAGMA table_info(subscriptions)"))
        columns = result.fetchall()
        has_user_id = any(col[1] == 'user_id' for col in columns)

        # 如果没有user_id字段，添加
        if not has_user_id:
            db.execute(text("ALTER TABLE subscriptions ADD COLUMN user_id INTEGER"))
            db.commit()

        # 获取所有订阅
        result = db.execute(text("SELECT id, name, user_id FROM subscriptions"))
        subscriptions = result.fetchall()

        migrated_count = 0
        already_migrated_count = 0

        for sub in subscriptions:
            sub_id = sub.id
            sub_name = sub.name
            sub_user_id = getattr(sub, 'user_id', None)

            if sub_user_id is not None:
                already_migrated_count += 1
                continue

            # 迁移到admin用户
            db.execute(text("UPDATE subscriptions SET user_id = :user_id WHERE id = :sub_id"), {
                "user_id": admin_user_id,
                "sub_id": sub_id
            })
            migrated_count += 1

        db.commit()

        # 获取迁移后统计
        result = db.execute(text("SELECT COUNT(*) FROM subscriptions WHERE user_id = :user_id"), {
            "user_id": admin_user_id
        })
        admin_subs = result.scalar()

        result = db.execute(text("SELECT COUNT(*) FROM subscriptions"))
        total_subs = result.scalar()

        return {
            "users_migrated": 1,
            "subscriptions_migrated": migrated_count,
            "already_migrated": already_migrated_count,
            "admin_user_id": admin_user_id,
            "admin_total_subs": admin_subs,
            "system_total_subs": total_subs
        }

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"迁移失败: {str(e)}"
        )


@router.get("/migration-status", response_model=dict)
def get_migration_status(current_user: User = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    """获取迁移状态"""
    try:
        # 检查users表
        result = db.execute(text("SELECT name FROM sqlite_master WHERE type='table' AND name='users'"))
        users_table_exists = result.fetchone() is not None

        # 检查subscriptions表
        result = db.execute(text("SELECT name FROM sqlite_master WHERE type='table' AND name='subscriptions'"))
        subscriptions_table_exists = result.fetchone() is not None

        user_count = 0
        subscription_count = 0
        migrated = False

        if users_table_exists:
            result = db.execute(text("SELECT COUNT(*) FROM users"))
            user_count = result.scalar()

            # 检查是否有用户
            if user_count > 0:
                migrated = True

        if subscriptions_table_exists:
            result = db.execute(text("SELECT COUNT(*) FROM subscriptions"))
            subscription_count = result.scalar()

            # 检查订阅是否有user_id
            result = db.execute(text("PRAGMA table_info(subscriptions)"))
            columns = result.fetchall()
            has_user_id = any(col[1] == 'user_id' for col in columns)

            if has_user_id:
                result = db.execute(text("SELECT COUNT(*) FROM subscriptions WHERE user_id IS NOT NULL"))
                migrated_subs = result.scalar()
                if migrated_subs > 0:
                    migrated = True

        return {
            "db_exists": True,
            "users_table_exists": users_table_exists,
            "subscriptions_table_exists": subscriptions_table_exists,
            "user_count": user_count,
            "subscription_count": subscription_count,
            "migrated": migrated
        }

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"检查状态失败: {str(e)}"
        )


@router.get("/users", response_model=List[dict])
def list_users(current_user: User = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    """列出所有用户"""
    try:
        users = db.query(User).all()
        return [{
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "is_admin": user.is_admin,
            "is_active": user.is_active,
            "subscription_token": user.subscription_token,
            "subscriptions_count": db.query(Subscription).filter(Subscription.user_id == user.id).count(),
            "created_at": user.created_at
        } for user in users]
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取用户列表失败: {str(e)}"
        )


@router.get("/users/{user_id}", response_model=dict)
def get_user(
    user_id: int,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """获取单个用户详情"""
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="用户不存在"
            )
        return {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "is_admin": user.is_admin,
            "is_active": user.is_active,
            "subscription_token": user.subscription_token,
            "created_at": user.created_at
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取用户信息失败: {str(e)}"
        )


@router.put("/users/{user_id}")
def update_user(
    user_id: int,
    user_data: dict,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """更新用户信息"""
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="用户不存在"
            )

        # 更新邮箱
        if "email" in user_data and user_data["email"]:
            # 检查邮箱是否已被其他用户使用
            existing = db.query(User).filter(
                User.email == user_data["email"],
                User.id != user_id
            ).first()
            if existing:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="邮箱已被其他用户使用"
                )
            user.email = user_data["email"]

        # 更新密码
        if "password" in user_data and user_data["password"]:
            if len(user_data["password"]) < 6:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="密码长度至少6位"
                )
            user.set_password(user_data["password"])

        # 更新管理员权限（只有admin可以修改）
        if "is_admin" in user_data:
            user.is_admin = user_data["is_admin"]

        db.commit()
        db.refresh(user)

        return {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "is_admin": user.is_admin,
            "is_active": user.is_active,
            "subscription_token": user.subscription_token,
            "message": "用户信息已更新"
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"更新用户失败: {str(e)}"
        )



@router.post("/users", status_code=status.HTTP_201_CREATED)
def create_user(
    user_data: dict,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """创建新用户"""
    try:
        username = user_data.get("username")
        password = user_data.get("password")
        email = user_data.get("email", "")
        is_admin = user_data.get("is_admin", False)

        if not username or not password:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="用户名和密码为必填项"
            )

        # 检查用户名是否已存在
        existing = db.query(User).filter(User.username == username).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="用户名已存在"
            )

        # 创建用户
        user = User(
            username=username,
            email=email,
            is_active=True,
            is_admin=is_admin,
            subscription_token=generate_subscription_token()
        )
        user.set_password(password)

        db.add(user)
        db.commit()
        db.refresh(user)

        return {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "is_admin": user.is_admin,
            "is_active": user.is_active,
            "subscription_token": user.subscription_token,
            "message": "用户创建成功"
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"创建用户失败: {str(e)}"
        )


@router.get("/subscriptions", response_model=List[dict])
def list_all_subscriptions(current_user: User = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    """列出所有用户的订阅（管理员专用）"""
    try:
        subscriptions = db.query(Subscription).all()

        return [{
            "id": sub.id,
            "name": sub.name,
            "url": sub.url,
            "user_id": sub.user_id,
            "enabled": sub.enabled,
            "nodes_count": sub.node_count,
            "format_type": sub.format_type,
            "last_updated": sub.last_updated,
            "created_at": sub.created_at
        } for sub in subscriptions]

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取订阅列表失败: {str(e)}"
        )


@router.get("/tenants", response_model=List[dict])
def list_all_tenants(current_user: User = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    """列出所有租户（兼容旧版本）"""
    try:
        # 检查租户表是否存在
        result = db.execute(text("SELECT name FROM sqlite_master WHERE type='table' AND name='tenants'"))
        tenant_table_exists = result.fetchone() is not None

        if not tenant_table_exists:
            # 返回用户作为租户的映射
            users = db.query(User).all()
            return [{
                "id": user.id,
                "name": user.username,
                "identifier": f"user_{user.id}",
                "description": f"用户 {user.username} 的租户",
                "is_active": user.is_active,
                "is_admin": user.is_admin,
                "subscriptions_count": db.query(Subscription).filter(Subscription.user_id == user.id).count()
            } for user in users]

        # 如果有租户表，返回租户信息
        tenants = db.query(Tenant).all()
        return [{
            "id": tenant.id,
            "name": tenant.name,
            "identifier": tenant.identifier,
            "description": tenant.description,
            "is_active": tenant.is_active,
            "is_admin": tenant.is_admin,
            "subscriptions_count": len(tenant.subscriptions) if hasattr(tenant, 'subscriptions') else 0
        } for tenant in tenants]

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取租户列表失败: {str(e)}"
        )


@router.post("/tenants", status_code=status.HTTP_201_CREATED)
def create_tenant(
    tenant_data: TenantCreate,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """创建新租户（兼容旧版本）"""
    try:
        # 检查租户表是否存在
        result = db.execute(text("SELECT name FROM sqlite_master WHERE type='table' AND name='tenants'"))
        tenant_table_exists = result.fetchone() is not None

        if not tenant_table_exists:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="租户表不存在，当前版本使用用户系统"
            )

        # 检查标识符是否已存在
        existing = db.query(Tenant).filter(Tenant.identifier == tenant_data.identifier).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"租户标识符 {tenant_data.identifier} 已存在"
            )

        tenant = Tenant(
            name=tenant_data.name,
            identifier=tenant_data.identifier,
            description=tenant_data.description,
            is_active=True,
            is_admin=False
        )

        db.add(tenant)
        db.commit()
        db.refresh(tenant)

        return {
            "id": tenant.id,
            "name": tenant.name,
            "identifier": tenant.identifier,
            "description": tenant.description,
            "is_active": tenant.is_active,
            "is_admin": tenant.is_admin
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"创建租户失败: {str(e)}"
        )


@router.put("/tenants/{tenant_id}/activate")
def activate_tenant(
    tenant_id: int,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """激活租户"""
    try:
        tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
        if not tenant:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="租户不存在"
            )

        tenant.is_active = True
        db.commit()

        return {"success": True, "message": f"租户 {tenant.name} 已激活"}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"激活失败: {str(e)}"
        )


@router.put("/tenants/{tenant_id}/deactivate")
def deactivate_tenant(
    tenant_id: int,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """停用租户"""
    try:
        tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
        if not tenant:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="租户不存在"
            )

        if tenant.is_admin:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="不能停用管理员租户"
            )

        tenant.is_active = False
        db.commit()

        return {"success": True, "message": f"租户 {tenant.name} 已停用"}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"停用失败: {str(e)}"
        )


@router.delete("/tenants/{tenant_id}")
def delete_tenant(
    tenant_id: int,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """删除租户"""
    try:
        tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
        if not tenant:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="租户不存在"
            )

        if tenant.is_admin:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="不能删除管理员租户"
            )

        # 检查是否有订阅
        if hasattr(tenant, 'subscriptions') and tenant.subscriptions:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="租户下仍有订阅，请先删除所有订阅"
            )

        db.delete(tenant)
        db.commit()

        return {"success": True, "message": f"租户 {tenant.name} 已删除"}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"删除失败: {str(e)}"
        )


# ===== 用户管理功能 =====

@router.delete("/users/{user_id}")
def delete_user(
    user_id: int,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """删除用户"""
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="用户不存在"
            )

        if user.is_admin and user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="不能删除其他管理员账户"
            )

        # 删除用户的所有订阅
        db.query(Subscription).filter(Subscription.user_id == user_id).delete()
        # 删除用户
        db.delete(user)
        db.commit()

        return {"success": True, "message": f"用户 {user.username} 已删除"}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"删除失败: {str(e)}"
        )


@router.put("/users/{user_id}/status")
def toggle_user_status(
    user_id: int,
    status_data: dict,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """启用/禁用用户"""
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="用户不存在"
            )

        is_active = status_data.get("is_active", user.is_active)
        user.is_active = is_active
        db.commit()

        status_text = "已激活" if is_active else "已禁用"
        return {"success": True, "message": f"用户 {user.username} {status_text}"}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"更新失败: {str(e)}"
        )


@router.post("/users/{user_id}/reset-password")
def reset_user_password(
    user_id: int,
    password_data: dict,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """重置用户密码"""
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="用户不存在"
            )

        new_password = password_data.get("password")
        if not new_password or len(new_password) < 6:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="密码长度至少6位"
            )

        user.set_password(new_password)
        db.commit()

        return {"success": True, "message": f"用户 {user.username} 的密码已重置"}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"重置失败: {str(e)}"
        )


@router.post("/users/{user_id}/refresh-subscription-token")
def refresh_user_subscription_token(
    user_id: int,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """刷新用户的订阅令牌"""
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="用户不存在"
            )

        user.subscription_token = generate_subscription_token()
        db.commit()
        db.refresh(user)

        return {
            "success": True,
            "message": f"用户 {user.username} 的订阅令牌已刷新",
            "subscription_token": user.subscription_token
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"刷新失败: {str(e)}"
        )