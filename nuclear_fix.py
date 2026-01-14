#!/usr/bin/env python3
"""
数据库核武修复 - 删除数据库文件并重新初始化
用于旧数据导致的严重问题
"""

import sys
import os
from pathlib import Path

# 设置项目路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))


def print_header(title):
    """打印标题"""
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}\n")


def backup_database():
    """备份旧数据库"""
    print_header("1. 备份旧数据库")

    db_file = project_root / "data" / "subscriptions.db"

    if not db_file.exists():
        print("[INFO] 数据库文件不存在，无需备份")
        return True

    try:
        # 创建备份文件
        backup_file = db_file.with_suffix(".db.backup")
        if backup_file.exists():
            backup_file.unlink()

        # 复制文件
        import shutil
        shutil.copy2(db_file, backup_file)

        print(f"[OK] 已备份数据库到: {backup_file}")
        return True

    except Exception as e:
        print(f"[ERROR] 备份失败: {str(e)}")
        return False


def delete_database():
    """删除旧数据库"""
    print_header("2. 删除旧数据库文件")

    db_file = project_root / "data" / "subscriptions.db"

    if not db_file.exists():
        print("[INFO] 数据库文件不存在")
        return True

    try:
        db_file.unlink()
        print(f"[OK] 已删除: {db_file}")
        return True

    except Exception as e:
        print(f"[ERROR] 删除失败: {str(e)}")
        return False


def reinit_database():
    """重新初始化数据库"""
    print_header("3. 重新初始化数据库")

    try:
        from app.database import init_db

        init_db()
        print("[OK] 数据库初始化完成")
        return True

    except Exception as e:
        print(f"[ERROR] 初始化失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


def verify_admin():
    """验证 admin 用户"""
    print_header("4. 验证管理员用户")

    try:
        from app.database import SessionLocal
        from app.models import User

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
            print(f"    - 密码哈希: {admin.password_hash[:30]}...")

            # 测试密码
            try:
                if admin.verify_password("admin123"):
                    print(f"    - 密码: admin123 ✅")
                    return True
                else:
                    print(f"    - 密码验证失败 ❌")
                    return False
            except Exception as e:
                print(f"    - 密码验证异常: {str(e)}")
                return False

        finally:
            db.close()

    except Exception as e:
        print(f"[ERROR] 验证失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """主函数"""
    print("\n" + "="*60)
    print("  数据库核武修复工具")
    print("="*60)
    print("\n此工具将删除旧数据库并重新初始化")
    print("⚠️  警告：所有数据将被删除！\n")

    response = input("确认继续吗? (yes/no): ").strip().lower()
    if response != "yes":
        print("已取消操作")
        return 1

    # 执行步骤
    steps = [
        ("备份数据库", backup_database),
        ("删除旧数据库", delete_database),
        ("重新初始化", reinit_database),
        ("验证管理员", verify_admin),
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
    print_header("修复完成")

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
        print("3. 测试注册和登录功能")
        return 0


if __name__ == "__main__":
    sys.exit(main())
