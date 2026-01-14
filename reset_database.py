#!/usr/bin/env python3
"""
数据库重置脚本
用于清除旧的、不兼容的数据库文件，并重新初始化应用
"""

import os
import shutil
from pathlib import Path

# 获取项目根目录
PROJECT_ROOT = Path(__file__).parent
DATA_DIR = PROJECT_ROOT / "data"
DB_FILE = DATA_DIR / "subscriptions.db"
BACKUP_FILE = DATA_DIR / "subscriptions.db.backup"

def reset_database():
    """重置数据库"""
    print("=" * 60)
    print("🔄 Sub Manager One - 数据库重置工具")
    print("=" * 60)

    # 检查数据库文件是否存在
    if not DB_FILE.exists():
        print("\n✅ 数据库文件不存在，无需重置")
        return

    print(f"\n📁 发现数据库文件: {DB_FILE}")
    print(f"📊 文件大小: {DB_FILE.stat().st_size / 1024:.2f} KB")

    # 确认操作
    response = input("\n⚠️  此操作将删除旧数据库并创建新数据库。确认继续? (y/n): ").strip().lower()

    if response != 'y':
        print("\n❌ 操作已取消")
        return

    try:
        # 备份旧数据库
        if BACKUP_FILE.exists():
            print(f"\n⚠️  备份文件已存在，将覆盖: {BACKUP_FILE}")
            BACKUP_FILE.unlink()

        shutil.copy(DB_FILE, BACKUP_FILE)
        print(f"✅ 已备份旧数据库: {BACKUP_FILE}")

        # 删除旧数据库
        DB_FILE.unlink()
        print(f"✅ 已删除旧数据库: {DB_FILE}")

        print("\n" + "=" * 60)
        print("✨ 数据库重置完成！")
        print("=" * 60)
        print("\n📌 后续操作步骤:")
        print("  1. 重新启动应用")
        print("  2. 应用将自动创建新数据库")
        print("  3. 自动初始化默认管理员账户")
        print("\n🔐 默认管理员账户:")
        print("  用户名: admin")
        print("  密码: admin123")
        print("\n⚠️  首次登录后，请立即修改密码！")
        print("\n💾 旧数据库备份已保存为: subscriptions.db.backup")
        print("   （如需恢复，可删除新数据库并重命名备份文件）\n")

    except Exception as e:
        print(f"\n❌ 重置失败: {str(e)}")
        return False

    return True

if __name__ == "__main__":
    success = reset_database()
    exit(0 if success else 1)
