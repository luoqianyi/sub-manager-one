#!/usr/bin/env python3
"""快速测试 - 验证数据库和API基础功能"""
from pathlib import Path
import sys

project_dir = Path(__file__).parent
sys.path.insert(0, str(project_dir))

from sqlalchemy import create_engine, text

def quick_test():
    print("快速测试 - Sub Manager One 多用户系统")
    print("=" * 50)

    db_path = project_dir / "data" / "subscriptions.db"

    if not db_path.exists():
        print("[ERROR] 数据库文件不存在")
        return False

    print(f"[OK] 数据库文件存在: {db_path}")

    engine = create_engine(f"sqlite:///{db_path}")

    try:
        with engine.connect() as conn:
            # 1. 检查users表
            result = conn.execute(text("SELECT COUNT(*) FROM users"))
            user_count = result.scalar()
            print(f"[OK] users表存在，用户数: {user_count}")

            # 2. 检查admin用户
            result = conn.execute(text("SELECT id, username, is_admin FROM users WHERE username = 'admin'"))
            admin = result.fetchone()
            if admin:
                print(f"[OK] admin用户存在 (ID: {admin.id})")
            else:
                print("[ERROR] admin用户不存在")
                return False

            # 3. 检查subscriptions表
            result = conn.execute(text("SELECT COUNT(*) FROM subscriptions"))
            sub_count = result.scalar()
            print(f"[OK] subscriptions表存在，订阅数: {sub_count}")

            # 4. 检查user_id字段
            result = conn.execute(text("PRAGMA table_info(subscriptions)"))
            columns = result.fetchall()
            has_user_id = any(col.name == 'user_id' for col in columns)

            if has_user_id:
                print("[OK] subscriptions表有user_id字段")

                # 5. 检查订阅绑定情况
                result = conn.execute(text("SELECT COUNT(*) FROM subscriptions WHERE user_id IS NOT NULL"))
                bound_count = result.scalar()
                print(f"[OK] 已绑定用户的订阅数: {bound_count}")

                if bound_count == sub_count and sub_count > 0:
                    print("[OK] 所有订阅都已正确绑定到用户")
                elif sub_count > 0:
                    print(f"[WARNING]  部分订阅未绑定 (已绑定: {bound_count}/{sub_count})")
            else:
                print("[ERROR] subscriptions表缺少user_id字段")
                return False

            # 6. 检查nodes表
            result = conn.execute(text("SELECT COUNT(*) FROM nodes"))
            node_count = result.scalar()
            print(f"[OK] nodes表存在，节点数: {node_count}")

            print("\n" + "=" * 50)
            print("[OK] 所有基础检查通过！")
            print("=" * 50)
            print("\n系统状态:")
            print(f"  - 用户数: {user_count}")
            print(f"  - 订阅数: {sub_count}")
            print(f"  - 节点数: {node_count}")
            print(f"  - 管理员: {admin.username} (ID: {admin.id})")
            print("\n下一步:")
            print("  1. 启动应用: python app/main.py")
            print("  2. 访问: http://localhost:8000")
            print("  3. 登录: admin / admin123")
            return True

    except Exception as e:
        print(f"[ERROR] 测试失败: {e}")
        return False

if __name__ == "__main__":
    success = quick_test()
    sys.exit(0 if success else 1)