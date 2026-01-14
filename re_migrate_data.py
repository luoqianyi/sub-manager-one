#!/usr/bin/env python3
"""
重新迁移脚本 - 修复多租户系统中的数据关联问题
用于处理旧租户数据未完全迁移到用户的情况
"""

from app.database import SessionLocal, engine
from app.models import User, Subscription, Node, Tenant, UserSession
from sqlalchemy import inspect
import hashlib
import sys


def print_status(message):
    """打印状态消息"""
    print(f"[INFO] {message}")


def print_warning(message):
    """打印警告"""
    print(f"[WARN] {message}")


def print_success(message):
    """打印成功消息"""
    print(f"[OK] {message}")


def print_error(message):
    """打印错误"""
    print(f"[ERROR] {message}")


def check_structure():
    """检查数据库结构"""
    print_status("检查数据库结构...")

    inspector = inspect(engine)

    # 检查是否存在 tenant_id 列
    sub_columns = [c['name'] for c in inspector.get_columns('subscriptions')]
    has_tenant_id = 'tenant_id' in sub_columns

    print_status(f"Subscriptions 表存在 tenant_id 列: {has_tenant_id}")

    return has_tenant_id


def migrate_data():
    """执行数据迁移"""
    db = SessionLocal()
    try:
        print_status("开始数据迁移...")

        # 获取所有租户
        tenants = db.query(Tenant).all()
        print_status(f"发现 {len(tenants)} 个租户")

        if not tenants:
            print_warning("未发现任何租户数据")
            return False

        migrated_count = 0
        subscription_count = 0

        for tenant in tenants:
            print_status(f"\n处理租户: {tenant.name} (ID: {tenant.id}, 标识符: {tenant.identifier})")

            # 查找或创建对应的用户
            user = db.query(User).filter(User.username == tenant.identifier).first()

            if not user:
                # 创建新用户
                user = User(
                    username=tenant.identifier,
                    email=f"{tenant.identifier}@migrated.local",
                    is_active=tenant.is_active,
                    is_admin=tenant.is_admin
                )
                temp_password = hashlib.md5(f"temp_{tenant.id}_{tenant.identifier}".encode()).hexdigest()[:10]
                user.set_password(temp_password)
                db.add(user)
                db.flush()
                print_success(f"  创建用户: {user.username} (密码: {temp_password})")
            else:
                print_status(f"  用户已存在: {user.username} (ID: {user.id})")

            # 获取该租户的所有订阅
            subscriptions = db.query(Subscription).filter(
                Subscription.tenant_id == tenant.id
            ).all()

            # 关联订阅到用户
            for sub in subscriptions:
                if sub.user_id != user.id:
                    sub.user_id = user.id
                    subscription_count += 1

            if subscriptions:
                print_success(f"  迁移了 {len(subscriptions)} 个订阅")
                migrated_count += 1
            else:
                print_warning(f"  该租户没有订阅")

        # 检查是否有未关联的订阅
        unassigned = db.query(Subscription).filter(Subscription.user_id == None).all()
        if unassigned:
            print_warning(f"\n发现 {len(unassigned)} 个未关联的订阅，尝试关联到管理员用户...")

            admin_user = db.query(User).filter(User.username == "admin").first()
            if admin_user:
                for sub in unassigned:
                    sub.user_id = admin_user.id
                    subscription_count += 1
                print_success(f"  已将 {len(unassigned)} 个订阅关联到管理员用户")
            else:
                print_error("  未发现管理员用户，无法关联")

        # 提交更改
        db.commit()

        print_success(f"\n迁移完成！")
        print_success(f"  - 处理租户: {migrated_count}")
        print_success(f"  - 迁移订阅: {subscription_count}")

        return True

    except Exception as e:
        db.rollback()
        print_error(f"迁移失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

    finally:
        db.close()


def cleanup_orphaned_data():
    """清理孤立数据"""
    db = SessionLocal()
    try:
        print_status("\n检查并清理孤立数据...")

        # 找出孤立的会话（用户已删除）
        orphaned_sessions = db.query(UserSession).filter(
            ~UserSession.user_id.in_(
                db.query(User.id)
            )
        ).all()

        if orphaned_sessions:
            print_warning(f"发现 {len(orphaned_sessions)} 个孤立的会话记录")
            for session in orphaned_sessions:
                db.delete(session)
            db.commit()
            print_success(f"已删除 {len(orphaned_sessions)} 个孤立会话")

        # 找出孤立的订阅（用户已删除）
        orphaned_subs = db.query(Subscription).filter(
            ~Subscription.user_id.in_(
                db.query(User.id)
            )
        ).all()

        if orphaned_subs:
            print_warning(f"发现 {len(orphaned_subs)} 个孤立的订阅")
            # 注意：不自动删除，让管理员手动处理

    finally:
        db.close()


def verify_migration():
    """验证迁移结果"""
    db = SessionLocal()
    try:
        print_status("\n验证迁移结果...")

        # 检查未关联的订阅
        unassigned = db.query(Subscription).filter(Subscription.user_id == None).all()

        if unassigned:
            print_warning(f"仍有 {len(unassigned)} 个未关联的订阅")
            return False
        else:
            print_success("所有订阅都已关联到用户")

        # 检查用户和租户的对应
        tenants = db.query(Tenant).all()
        for tenant in tenants:
            user = db.query(User).filter(User.username == tenant.identifier).first()
            if user:
                print_success(f"  ✓ 租户 {tenant.identifier} 对应用户 {user.username}")
            else:
                print_warning(f"  ✗ 租户 {tenant.identifier} 缺少对应用户")

        return True

    finally:
        db.close()


def main():
    """主函数"""
    print(f"\n{'='*60}")
    print("  多租户系统数据重新迁移工具")
    print(f"{'='*60}\n")

    # 检查数据库结构
    has_tenant_id = check_structure()

    if not has_tenant_id:
        print_warning("数据库不存在 tenant_id 列，无需迁移")
        return

    # 执行迁移
    if not migrate_data():
        sys.exit(1)

    # 清理孤立数据
    cleanup_orphaned_data()

    # 验证迁移结果
    if not verify_migration():
        print_warning("迁移验证不完全，请手动检查")

    print(f"\n{'='*60}")
    print("  迁移完成")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print_error(f"发生错误: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
