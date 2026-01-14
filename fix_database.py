#!/usr/bin/env python3
"""
修复脚本 - 重置数据库并修复 admin 用户密码问题
"""

import os
import sys
from pathlib import Path

# 设置项目路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from app.database import SessionLocal, engine, Base, init_db
from app.models import User, Subscription, UserSession, Tenant, Node


def print_section(title):
    """打印分隔符"""
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}\n")


def drop_all_tables():
    """删除所有表"""
    print_section("1. 删除旧数据库表")
    try:
        Base.metadata.drop_all(bind=engine)
        print("[OK] 已删除所有表")
        return True
    except Exception as e:
        print(f"[ERROR] 删除表失败: {str(e)}")
        return False


def init_fresh_database():
    """初始化新数据库"""
    print_section("2. 初始化新数据库")
    try:
        init_db()
        print("[OK] 数据库初始化完成")
        return True
    except Exception as e:
        print(f"[ERROR] 初始化失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


def verify_admin_user():
    """验证 admin 用户"""
    print_section("3. 验证管理员用户")

    db = SessionLocal()
    try:
        admin = db.query(User).filter(User.username == "admin").first()

        if not admin:
            print("[ERROR] admin 用户不存在")
            return False

        print(f"[OK] admin 用户存在")
        print(f"    - ID: {admin.id}")
        print(f"    - 邮箱: {admin.email}")
        print(f"    - 激活: {admin.is_active}")
        print(f"    - 管理员: {admin.is_admin}")
        print(f"    - 密码哈希前缀: {admin.password_hash[:30]}...")

        # 测试密码验证
        try:
            result = admin.verify_password("admin123")
            print(f"    - 密码验证: ✅ 通过 (admin123)")
            return True
        except Exception as e:
            print(f"    - 密码验证: ❌ 失败 ({str(e)})")
            print(f"\n[WARN] admin 用户的密码哈希无效，需要重置")

            # 重置密码
            print("\n[INFO] 重置 admin 用户的密码...")
            admin.set_password("admin123")
            db.commit()
            print(f"[OK] 密码已重置为: admin123")

            # 再次验证
            if admin.verify_password("admin123"):
                print(f"[OK] 新密码验证成功")
                return True
            else:
                print(f"[ERROR] 新密码验证失败")
                return False

    except Exception as e:
        print(f"[ERROR] 验证过程出错: {str(e)}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        db.close()


def verify_database_integrity():
    """验证数据库完整性"""
    print_section("4. 验证数据库完整性")

    db = SessionLocal()
    try:
        # 统计表
        user_count = db.query(User).count()
        session_count = db.query(UserSession).count()
        sub_count = db.query(Subscription).count()
        tenant_count = db.query(Tenant).count()
        node_count = db.query(Node).count()

        print(f"表数据统计:")
        print(f"  - users: {user_count}")
        print(f"  - user_sessions: {session_count}")
        print(f"  - subscriptions: {sub_count}")
        print(f"  - tenants: {tenant_count}")
        print(f"  - nodes: {node_count}")

        # 检查外键关系
        print(f"\n外键关系检查:")

        # 检查孤立会话
        orphaned_sessions = 0
        for session in db.query(UserSession).all():
            user = db.query(User).filter(User.id == session.user_id).first()
            if not user:
                orphaned_sessions += 1

        if orphaned_sessions == 0:
            print(f"  ✅ user_sessions -> users: 无孤立记录")
        else:
            print(f"  ❌ user_sessions -> users: {orphaned_sessions} 个孤立记录")

        # 检查孤立订阅
        orphaned_subs = 0
        for sub in db.query(Subscription).all():
            user = db.query(User).filter(User.id == sub.user_id).first()
            if not user:
                orphaned_subs += 1

        if orphaned_subs == 0:
            print(f"  ✅ subscriptions -> users: 无孤立记录")
        else:
            print(f"  ❌ subscriptions -> users: {orphaned_subs} 个孤立记录")

        return True

    except Exception as e:
        print(f"[ERROR] 完整性检查失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        db.close()


def main():
    """主函数"""
    print("\n" + "="*60)
    print("  数据库修复工具")
    print("="*60)
    print("\n此工具将重新初始化数据库并修复 admin 用户密码问题\n")

    # 备份数据库提示
    db_file = project_root / "data" / "subscriptions.db"
    if db_file.exists():
        print(f"⚠️  警告: 检测到现有数据库文件: {db_file}")
        print(f"    此操作会清空所有数据！\n")

        response = input("确认继续吗? (yes/no): ").strip().lower()
        if response != "yes":
            print("已取消操作")
            return 1

    # 执行步骤
    steps = [
        ("删除旧表", drop_all_tables),
        ("初始化数据库", init_fresh_database),
        ("验证管理员用户", verify_admin_user),
        ("验证数据库完整性", verify_database_integrity),
    ]

    failed_steps = []

    for step_name, step_func in steps:
        try:
            if not step_func():
                failed_steps.append(step_name)
        except Exception as e:
            print(f"[ERROR] {step_name} 失败: {str(e)}")
            import traceback
            traceback.print_exc()
            failed_steps.append(step_name)

    # 汇总结果
    print_section("修复完成")

    if failed_steps:
        print(f"❌ 有 {len(failed_steps)} 个步骤失败:")
        for step in failed_steps:
            print(f"   - {step}")
        return 1
    else:
        print("✅ 所有步骤都成功完成！")
        print("\n后续步骤:")
        print("1. 启动应用: python -m uvicorn app.main:app --reload")
        print("2. 使用以下凭证登录:")
        print("   - 用户名: admin")
        print("   - 密码: admin123")
        print("3. 首次登录后立即修改密码")
        return 0


if __name__ == "__main__":
    sys.exit(main())
