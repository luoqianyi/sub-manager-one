#!/usr/bin/env python3
"""
数据库迁移验证脚本
检查多租户系统中的登录、注册和数据关联是否正确
"""

from app.database import SessionLocal, engine
from app.models import User, Subscription, Node, Tenant, UserSession
from sqlalchemy import inspect, text
import sys


def print_header(text_content):
    """打印标题"""
    print(f"\n{'='*60}")
    print(f"  {text_content}")
    print(f"{'='*60}\n")


def check_database_structure():
    """检查数据库结构"""
    print_header("1. 检查数据库结构")

    inspector = inspect(engine)
    tables = inspector.get_table_names()
    print(f"数据库表列表: {tables}\n")

    # 检查重要表的列
    important_tables = {
        'users': ['id', 'username', 'password_hash', 'email', 'is_active', 'is_admin'],
        'user_sessions': ['id', 'user_id', 'token', 'refresh_token', 'expires_at', 'is_active'],
        'subscriptions': ['id', 'user_id', 'name', 'url'],
        'tenants': ['id', 'name', 'identifier']
    }

    for table_name, expected_cols in important_tables.items():
        if table_name in tables:
            columns = inspector.get_columns(table_name)
            col_names = [c['name'] for c in columns]
            print(f"表: {table_name}")
            print(f"  列: {col_names}")

            # 检查外键
            foreign_keys = inspector.get_foreign_keys(table_name)
            if foreign_keys:
                for fk in foreign_keys:
                    print(f"  外键: {fk['constrained_columns']} -> {fk['referred_table']}.{fk['referred_columns']}")
            print()


def check_users_and_sessions():
    """检查用户和会话数据"""
    print_header("2. 检查用户和会话数据")

    db = SessionLocal()
    try:
        # 统计用户
        user_count = db.query(User).count()
        print(f"用户总数: {user_count}\n")

        if user_count > 0:
            users = db.query(User).all()
            for user in users:
                print(f"用户: {user.username} (ID: {user.id})")
                print(f"  邮箱: {user.email}")
                print(f"  活跃: {user.is_active}")
                print(f"  管理员: {user.is_admin}")
                print(f"  创建时间: {user.created_at}")

                # 检查会话
                sessions = db.query(UserSession).filter(UserSession.user_id == user.id).all()
                print(f"  会话数: {len(sessions)}")
                for session in sessions:
                    print(f"    - Token有效: {session.is_active}, 过期时间: {session.expires_at}")
                print()

    finally:
        db.close()


def check_subscriptions():
    """检查订阅和用户关联"""
    print_header("3. 检查订阅和用户关联")

    db = SessionLocal()
    try:
        # 统计订阅
        sub_count = db.query(Subscription).count()
        print(f"订阅总数: {sub_count}\n")

        # 检查未关联的订阅
        unassigned = db.query(Subscription).filter(Subscription.user_id == None).all()
        if unassigned:
            print(f"⚠️  警告: 存在 {len(unassigned)} 个未关联用户的订阅!")
            for sub in unassigned[:5]:  # 只显示前5个
                print(f"  - {sub.name} (ID: {sub.id})")
        else:
            print("✅ 所有订阅都已关联到用户\n")

        # 按用户统计订阅
        print("按用户统计订阅:")
        users = db.query(User).all()
        for user in users:
            subs = db.query(Subscription).filter(Subscription.user_id == user.id).all()
            print(f"  {user.username}: {len(subs)} 个订阅")
            for sub in subs[:3]:  # 只显示前3个
                print(f"    - {sub.name} ({sub.format_type})")

    finally:
        db.close()


def check_tenants():
    """检查租户数据"""
    print_header("4. 检查租户数据（向后兼容）")

    db = SessionLocal()
    try:
        tenant_count = db.query(Tenant).count()
        print(f"租户总数: {tenant_count}\n")

        if tenant_count > 0:
            tenants = db.query(Tenant).all()
            for tenant in tenants:
                print(f"租户: {tenant.name} ({tenant.identifier})")
                print(f"  ID: {tenant.id}")
                print(f"  活跃: {tenant.is_active}")
                print(f"  管理员: {tenant.is_admin}\n")

            # 检查是否有对应的用户
            print("租户与用户对应情况:")
            for tenant in tenants:
                user = db.query(User).filter(User.username == tenant.identifier).first()
                if user:
                    print(f"  ✅ {tenant.identifier} -> User(ID: {user.id})")
                else:
                    print(f"  ❌ {tenant.identifier} -> 无对应用户")

    finally:
        db.close()


def check_password_hashes():
    """检查密码哈希格式"""
    print_header("5. 检查密码哈希格式")

    db = SessionLocal()
    try:
        from app.utils.auth import verify_password
        from passlib.exc import UnknownHashError

        users = db.query(User).all()
        invalid_count = 0

        print(f"检查 {len(users)} 个用户的密码哈希...\n")

        for user in users:
            try:
                # 尝试验证
                verify_password("test", user.password_hash)
                print(f"✅ {user.username}: 密码哈希格式正确")
            except (UnknownHashError, ValueError, AttributeError) as e:
                print(f"❌ {user.username}: 密码哈希格式无效 ({type(e).__name__})")
                invalid_count += 1

        if invalid_count > 0:
            print(f"\n⚠️  警告: 存在 {invalid_count} 个密码哈希格式无效的用户")
        else:
            print(f"\n✅ 所有用户的密码哈希格式都正确")

    finally:
        db.close()


def check_foreign_key_integrity():
    """检查外键完整性"""
    print_header("6. 检查外键完整性")

    db = SessionLocal()
    try:
        # 检查 UserSession 的外键
        orphaned_sessions = db.query(UserSession).filter(
            ~UserSession.user_id.in_(
                db.query(User.id)
            )
        ).all()

        if orphaned_sessions:
            print(f"⚠️  警告: 存在 {len(orphaned_sessions)} 个孤立的会话记录")
            for session in orphaned_sessions[:5]:
                print(f"  - UserSession(ID: {session.id}, user_id: {session.user_id})")
        else:
            print("✅ 所有会话都有对应的用户")

        # 检查 Subscription 的外键
        orphaned_subs = db.query(Subscription).filter(
            ~Subscription.user_id.in_(
                db.query(User.id)
            )
        ).all()

        if orphaned_subs:
            print(f"\n⚠️  警告: 存在 {len(orphaned_subs)} 个孤立的订阅")
            for sub in orphaned_subs[:5]:
                print(f"  - Subscription(ID: {sub.id}, user_id: {sub.user_id})")
        else:
            print("\n✅ 所有订阅都有对应的用户")

    finally:
        db.close()


def generate_report():
    """生成检查报告"""
    print_header("多租户系统数据库验证报告")

    check_database_structure()
    check_users_and_sessions()
    check_subscriptions()
    check_tenants()
    check_password_hashes()
    check_foreign_key_integrity()

    print_header("验证完成")
    print("""
建议:
1. 如果发现未关联的订阅，请运行重新迁移脚本
2. 如果发现密码哈希格式无效，需要重置用户密码
3. 如果发现孤立记录，应该进行数据清理

如需帮助，请查阅相关的迁移文档。
""")


if __name__ == "__main__":
    try:
        generate_report()
    except Exception as e:
        print(f"错误: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
