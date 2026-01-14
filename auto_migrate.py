#!/usr/bin/env python3
"""自动迁移脚本 - 无需确认立即执行"""
from app.database import SessionLocal
from app.models import User, Tenant, Subscription
from app.utils.auth import get_password_hash
import hashlib

def auto_migrate():
    """自动迁移租户数据到用户系统"""
    db = SessionLocal()

    try:
        # 获取所有租户
        tenants = db.query(Tenant).all()

        if not tenants:
            print("没有发现旧的租户数据，无需迁移。")
            return

        print(f"发现 {len(tenants)} 个租户数据，开始自动迁移...")

        migrated_count = 0
        skipped_count = 0

        for tenant in tenants:
            # 检查是否已存在同名用户
            existing_user = db.query(User).filter(
                User.username == tenant.identifier
            ).first()

            if existing_user:
                print(f"⚠️  跳过租户 '{tenant.name}' (标识符: {tenant.identifier}) - 用户已存在")
                skipped_count += 1
                continue

            # 创建用户
            user = User(
                username=tenant.identifier,
                email=f"{tenant.identifier}@migrated.local",
                is_active=tenant.is_active,
                is_admin=tenant.is_admin
            )

            # 生成临时密码
            temp_password = hashlib.md5(f"temp_{tenant.id}_{tenant.identifier}".encode()).hexdigest()[:10]
            user.set_password(temp_password)

            db.add(user)
            db.flush()  # 获取user.id

            # 迁移订阅数据
            subscriptions = db.query(Subscription).filter(
                Subscription.tenant_id == tenant.id
            ).all()

            for sub in subscriptions:
                sub.user_id = user.id

            print(f"✓ 迁移租户 '{tenant.name}' -> 用户 '{user.username}' (密码: {temp_password})")
            print(f"  - 迁移了 {len(subscriptions)} 个订阅源")
            migrated_count += 1

        db.commit()

        print(f"\n迁移完成！")
        print(f"成功迁移: {migrated_count} 个租户")
        print(f"跳过: {skipped_count} 个租户")

        if migrated_count > 0:
            print(f"\n重要提示:")
            print("1. 请记录上述临时密码，用户需要使用这些密码登录")
            print("2. 建议用户登录后立即修改密码")
            print("3. 原有的租户数据仍然保留在数据库中，但不再使用")

    except Exception as e:
        db.rollback()
        print(f"迁移失败: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()

if __name__ == "__main__":
    auto_migrate()