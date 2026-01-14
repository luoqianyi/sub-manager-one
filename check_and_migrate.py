#!/usr/bin/env python3
"""检查数据库状态并执行迁移的脚本"""
import sys
import os
from pathlib import Path
from datetime import datetime

# 添加项目路径
project_dir = Path(__file__).parent
sys.path.insert(0, str(project_dir))

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

def check_database():
    """检查数据库当前状态"""
    print("=" * 60)
    print("数据库状态检查")
    print("=" * 60)

    # 连接数据库
    db_path = project_dir / "data" / "subscriptions.db"
    if not db_path.exists():
        print(f"[ERROR] 数据库文件不存在: {db_path}")
        return None

    print(f"[OK] 数据库文件存在: {db_path}")

    engine = create_engine(f"sqlite:///{db_path}")
    Session = sessionmaker(bind=engine)
    session = Session()

    try:
        # 检查表是否存在
        inspector = engine.dialect.has_table

        # 检查用户表
        with engine.connect() as conn:
            result = conn.execute(text("SELECT name FROM sqlite_master WHERE type='table' AND name='users'"))
            user_table_exists = result.fetchone() is not None

            if user_table_exists:
                print("[OK] users 表存在")
                # 统计用户数量
                result = conn.execute(text("SELECT COUNT(*) FROM users"))
                user_count = result.scalar()
                print(f"   - 用户数量: {user_count}")

                # 查看用户列表
                result = conn.execute(text("SELECT id, username, is_admin FROM users"))
                users = result.fetchall()
                print("   - 用户列表:")
                for user in users:
                    print(f"     ID: {user.id}, 用户名: {user.username}, 管理员: {user.is_admin}")
            else:
                print("[ERROR] users 表不存在")

            # 检查订阅表
            result = conn.execute(text("SELECT name FROM sqlite_master WHERE type='table' AND name='subscriptions'"))
            sub_table_exists = result.fetchone() is not None

            if sub_table_exists:
                print("[OK] subscriptions 表存在")
                # 统计订阅数量
                result = conn.execute(text("SELECT COUNT(*) FROM subscriptions"))
                sub_count = result.scalar()
                print(f"   - 订阅数量: {sub_count}")

                # 检查是否有user_id字段
                result = conn.execute(text("PRAGMA table_info(subscriptions)"))
                columns = result.fetchall()
                has_user_id = any(col.name == 'user_id' for col in columns)
                has_tenant_id = any(col.name == 'tenant_id' for col in columns)

                print(f"   - user_id 字段: {'存在' if has_user_id else '不存在'}")
                print(f"   - tenant_id 字段: {'存在' if has_tenant_id else '不存在'}")

                if has_tenant_id and not has_user_id:
                    print("   [WARNING]  需要迁移: 存在tenant_id但缺少user_id")

                # 查看订阅列表
                result = conn.execute(text("SELECT id, name, user_id, tenant_id FROM subscriptions"))
                subscriptions = result.fetchall()
                print("   - 订阅列表:")
                for sub in subscriptions:
                    user_id = getattr(sub, 'user_id', None)
                    tenant_id = getattr(sub, 'tenant_id', None)
                    print(f"     ID: {sub.id}, 名称: {sub.name}, user_id: {user_id}, tenant_id: {tenant_id}")

            else:
                print("[ERROR] subscriptions 表不存在")

            # 检查租户表（可能已废弃）
            result = conn.execute(text("SELECT name FROM sqlite_master WHERE type='table' AND name='tenants'"))
            tenant_table_exists = result.fetchone() is not None
            if tenant_table_exists:
                print("[WARNING]  tenants 表存在 (可能需要清理)")
                result = conn.execute(text("SELECT COUNT(*) FROM tenants"))
                tenant_count = result.scalar()
                print(f"   - 租户数量: {tenant_count}")

        return engine

    except Exception as e:
        print(f"[ERROR] 检查数据库时出错: {e}")
        return None
    finally:
        session.close()

def perform_migration():
    """执行数据迁移"""
    print("\n" + "=" * 60)
    print("执行数据迁移")
    print("=" * 60)

    db_path = project_dir / "data" / "subscriptions.db"
    engine = create_engine(f"sqlite:///{db_path}")

    try:
        with engine.connect() as conn:
            # 1. 检查users表是否存在
            print("\n1. 检查users表...")
            result = conn.execute(text("SELECT name FROM sqlite_master WHERE type='table' AND name='users'"))
            users_table_exists = result.fetchone() is not None

            if not users_table_exists:
                print("   [ERROR] users表不存在，需要先创建")
                print("   请先运行应用，让系统自动创建users表")
                return

            # 2. 检查是否存在admin用户
            print("\n2. 检查admin用户...")
            result = conn.execute(text("SELECT id, username FROM users WHERE username = 'admin'"))
            admin_user = result.fetchone()

            if not admin_user:
                print("   创建admin用户...")
                # 创建admin用户（使用简单的密码哈希，后续可以修改）
                import hashlib
                password_hash = hashlib.sha256("admin123".encode()).hexdigest()

                conn.execute(text(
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
                conn.commit()

                # 获取新创建的admin用户ID
                result = conn.execute(text("SELECT id FROM users WHERE username = 'admin'"))
                admin_user_id = result.scalar()
                print(f"   [OK] 创建admin用户成功，ID: {admin_user_id}, 密码: admin123")
            else:
                admin_user_id = admin_user.id
                print(f"   [OK] admin用户已存在，ID: {admin_user_id}")

            # 3. 检查subscriptions表结构
            print("\n3. 检查subscriptions表结构...")
            result = conn.execute(text("PRAGMA table_info(subscriptions)"))
            columns = result.fetchall()
            has_user_id = any(col.name == 'user_id' for col in columns)
            has_tenant_id = any(col.name == 'tenant_id' for col in columns)

            print(f"   - user_id字段: {'存在' if has_user_id else '不存在'}")
            print(f"   - tenant_id字段: {'存在' if has_tenant_id else '不存在'}")

            if not has_user_id:
                print("   添加user_id字段...")
                conn.execute(text("ALTER TABLE subscriptions ADD COLUMN user_id INTEGER"))
                conn.commit()
                print("   [OK] user_id字段已添加")
                has_user_id = True

            # 4. 确保user_id字段存在
            print("\n4. 确保user_id字段存在...")
            if not has_user_id:
                print("   添加user_id字段...")
                conn.execute(text("ALTER TABLE subscriptions ADD COLUMN user_id INTEGER"))
                conn.commit()
                print("   [OK] user_id字段已添加")
                has_user_id = True
            else:
                print("   [OK] user_id字段已存在")

            # 5. 检查并迁移数据
            print("\n5. 迁移订阅数据...")

            # 获取所有订阅
            result = conn.execute(text("SELECT id, name, user_id FROM subscriptions"))
            subscriptions = result.fetchall()

            if not subscriptions:
                print("   没有需要迁移的订阅")
                return

            migrated_count = 0
            already_migrated_count = 0

            for sub in subscriptions:
                sub_id = sub.id
                sub_name = sub.name
                sub_user_id = getattr(sub, 'user_id', None)

                # 如果已经有user_id且不为None，跳过
                if sub_user_id is not None:
                    print(f"   跳过订阅 '{sub_name}' (ID: {sub_id}) - 已有user_id: {sub_user_id}")
                    already_migrated_count += 1
                    continue

                # 迁移到admin用户
                print(f"   迁移订阅 '{sub_name}' (ID: {sub_id}) -> user_id: {admin_user_id}")

                # 更新user_id
                conn.execute(text("UPDATE subscriptions SET user_id = :user_id WHERE id = :sub_id"), {
                    "user_id": admin_user_id,
                    "sub_id": sub_id
                })
                migrated_count += 1

            conn.commit()
            print(f"   [OK] 成功迁移 {migrated_count} 个订阅到admin用户")
            print(f"   [INFO]  {already_migrated_count} 个订阅已迁移，无需处理")

            # 6. 验证迁移结果
            print("\n6. 验证迁移结果...")
            result = conn.execute(text("SELECT COUNT(*) FROM subscriptions WHERE user_id = :user_id"), {
                "user_id": admin_user_id
            })
            admin_subs = result.scalar()
            print(f"   admin用户的订阅数量: {admin_subs}")

            # 7. 统计总数据
            result = conn.execute(text("SELECT COUNT(*) FROM subscriptions"))
            total_subs = result.scalar()
            print(f"   订阅总数: {total_subs}")

            # 8. 清理旧数据（可选）
            print("\n7. 数据清理建议:")
            print("   - 如果不再需要租户表，可以手动删除: DROP TABLE tenants")
            print("   - 如果不再需要tenant_id字段，可以手动删除: ALTER TABLE subscriptions DROP COLUMN tenant_id")
            print("   - 建议备份数据库后再清理")

            print("\n" + "=" * 60)
            print("迁移完成！")
            print("=" * 60)
            print(f"总结:")
            print(f"  - admin用户ID: {admin_user_id}")
            print(f"  - admin用户名: admin")
            print(f"  - admin密码: admin123")
            print(f"  - 新迁移订阅数: {migrated_count}")
            print(f"  - 已迁移订阅数: {already_migrated_count}")
            print(f"  - admin总订阅数: {admin_subs}")
            print(f"  - 系统总订阅数: {total_subs}")
            print("\n[WARNING]  请立即修改admin用户的默认密码！")

    except Exception as e:
        print(f"[ERROR] 迁移失败: {e}")
        import traceback
        traceback.print_exc()

def main():
    """主函数"""
    print("Sub Manager One - 数据迁移工具")
    print("此工具将帮助您将现有数据迁移到用户系统")

    # 直接执行迁移
    print("\n" + "=" * 60)
    response = input("是否执行数据迁移？(yes/no): ").strip().lower()

    if response in ['yes', 'y']:
        perform_migration()
    else:
        print("已取消迁移")

if __name__ == "__main__":
    main()