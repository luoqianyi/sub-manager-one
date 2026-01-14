#!/usr/bin/env python3
"""初始化数据库 - 创建users表"""
import sys
from pathlib import Path

# 添加项目路径
project_dir = Path(__file__).parent
sys.path.insert(0, str(project_dir))

from sqlalchemy import create_engine, text

def init_users_table():
    """创建users表"""
    db_path = project_dir / "data" / "subscriptions.db"

    if not db_path.exists():
        print(f"数据库文件不存在: {db_path}")
        return False

    print(f"数据库文件: {db_path}")

    engine = create_engine(f"sqlite:///{db_path}")

    try:
        with engine.connect() as conn:
            # 检查users表是否已存在
            result = conn.execute(text("SELECT name FROM sqlite_master WHERE type='table' AND name='users'"))
            if result.fetchone():
                print("[OK] users表已存在")
                return True

            print("创建users表...")

            # 创建users表
            conn.execute(text("""
                CREATE TABLE users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username VARCHAR(50) UNIQUE NOT NULL,
                    password_hash VARCHAR(255) NOT NULL,
                    email VARCHAR(100),
                    is_active BOOLEAN DEFAULT 1,
                    is_admin BOOLEAN DEFAULT 0,
                    created_at VARCHAR(50),
                    updated_at VARCHAR(50)
                )
            """))

            # 创建users_sessions表
            conn.execute(text("""
                CREATE TABLE user_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    token TEXT NOT NULL,
                    refresh_token TEXT,
                    expires_at VARCHAR(50),
                    is_active BOOLEAN DEFAULT 1,
                    created_at VARCHAR(50),
                    FOREIGN KEY (user_id) REFERENCES users (id)
                )
            """))

            conn.commit()
            print("[OK] users表和user_sessions表创建成功")

            # 添加默认admin用户
            import hashlib
            from datetime import datetime

            password_hash = hashlib.sha256("admin123".encode()).hexdigest()
            now = datetime.now().isoformat()

            conn.execute(text(
                "INSERT INTO users (username, password_hash, email, is_active, is_admin, created_at, updated_at) "
                "VALUES (:username, :password_hash, :email, :is_active, :is_admin, :created_at, :updated_at)"
            ), {
                "username": "admin",
                "password_hash": password_hash,
                "email": "admin@example.com",
                "is_active": 1,
                "is_admin": 1,
                "created_at": now,
                "updated_at": now
            })
            conn.commit()

            # 获取admin用户ID
            result = conn.execute(text("SELECT id FROM users WHERE username = 'admin'"))
            admin_id = result.scalar()

            print(f"[OK] 默认admin用户创建成功")
            print(f"     用户名: admin")
            print(f"     密码: admin123")
            print(f"     用户ID: {admin_id}")

            return True

    except Exception as e:
        print(f"[ERROR] 初始化失败: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("初始化数据库 - 创建users表")
    print("=" * 50)
    success = init_users_table()
    if success:
        print("\n初始化完成！现在可以运行迁移脚本了。")
    else:
        print("\n初始化失败！")