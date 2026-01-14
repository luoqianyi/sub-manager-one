#!/usr/bin/env python3
"""
快速修复脚本 - 仅修复 admin 用户密码，不删除数据
"""

import sys
from pathlib import Path

# 设置项目路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from app.database import SessionLocal
from app.models import User


def fix_admin_password():
    """修复 admin 用户密码"""
    print("\n" + "="*60)
    print("  快速修复 - Admin 用户密码重置")
    print("="*60 + "\n")

    db = SessionLocal()
    try:
        # 查找 admin 用户
        admin = db.query(User).filter(User.username == "admin").first()

        if not admin:
            print("[ERROR] admin 用户不存在，需要运行完整修复: python fix_database.py")
            return False

        print(f"[OK] 找到 admin 用户 (ID: {admin.id})")

        # 检查当前密码哈希格式
        print(f"[INFO] 当前密码哈希: {admin.password_hash[:40]}...")

        # 检查是否是有效的 bcrypt 格式
        if admin.password_hash.startswith('$2'):
            print(f"[OK] 密码已是 bcrypt 格式，无需修复")
            return True
        else:
            print(f"[WARN] 密码不是 bcrypt 格式（旧系统数据），需要重置")

        # 直接重置密码，不尝试验证旧密码
        print(f"[INFO] 准备重置密码...")

        try:
            admin.set_password("admin123")
        except Exception as e:
            # 如果 set_password 失败，使用直接赋值
            from app.utils.auth import get_password_hash
            print(f"[WARN] set_password 失败，使用直接赋值: {str(e)}")
            admin.password_hash = get_password_hash("admin123")

        db.commit()
        db.refresh(admin)

        print(f"[OK] 密码已重置")
        print(f"[INFO] 新密码哈希: {admin.password_hash[:40]}...")

        # 验证新密码
        if admin.verify_password("admin123"):
            print(f"[OK] 新密码验证成功 ✅")
            return True
        else:
            print(f"[ERROR] 新密码验证失败 ❌")
            return False

    except Exception as e:
        print(f"[ERROR] 修复过程出错: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

    finally:
        db.close()


def create_or_verify_admin():
    """创建或验证 admin 用户"""
    db = SessionLocal()
    try:
        admin = db.query(User).filter(User.username == "admin").first()

        if admin:
            print(f"[OK] admin 用户已存在")
            return admin

        print(f"[INFO] 创建 admin 用户...")

        admin = User(
            username="admin",
            email="admin@example.com",
            is_active=True,
            is_admin=True
        )
        admin.set_password("admin123")
        db.add(admin)
        db.commit()
        db.refresh(admin)

        print(f"[OK] admin 用户已创建 (ID: {admin.id})")
        return admin

    except Exception as e:
        print(f"[ERROR] 创建/验证 admin 用户失败: {str(e)}")
        return None

    finally:
        db.close()


def main():
    """主函数"""
    print("\n" + "="*60)
    print("  数据库快速修复")
    print("="*60 + "\n")

    print("此工具将修复 admin 用户的密码哈希问题")
    print("所有其他数据将保留\n")

    # 创建或验证 admin 用户
    admin = create_or_verify_admin()
    if not admin:
        return 1

    print()

    # 修复密码
    if fix_admin_password():
        print("\n" + "="*60)
        print("  修复完成 ✅")
        print("="*60)
        print("\n现在可以使用以下凭证登录:")
        print("  - 用户名: admin")
        print("  - 密码: admin123")
        print("\n启动应用:")
        print("  python -m uvicorn app.main:app --reload\n")
        return 0
    else:
        print("\n" + "="*60)
        print("  修复失败 ❌")
        print("="*60)
        print("\n请尝试运行完整修复脚本:")
        print("  python fix_database.py\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
