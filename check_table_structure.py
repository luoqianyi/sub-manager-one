#!/usr/bin/env python3
"""检查数据库表结构"""
from pathlib import Path
from sqlalchemy import create_engine, text

project_dir = Path(__file__).parent
db_path = project_dir / "data" / "subscriptions.db"

if db_path.exists():
    engine = create_engine(f"sqlite:///{db_path}")
    with engine.connect() as conn:
        print("subscriptions表结构:")
        result = conn.execute(text("PRAGMA table_info(subscriptions)"))
        columns = result.fetchall()
        for col in columns:
            print(f"  {col.name} ({col.type})")

        print("\n当前数据:")
        result = conn.execute(text("SELECT id, name, user_id FROM subscriptions"))
        rows = result.fetchall()
        for row in rows:
            print(f"  ID: {row.id}, 名称: {row.name}, user_id: {row.user_id}")
else:
    print("数据库文件不存在")