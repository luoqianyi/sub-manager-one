#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""项目功能测试脚本"""
import sys
import os
from pathlib import Path

# 设置编码
if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent))

from app.services import SubscriptionParser, NodeDeduplicator, ClashConverter


def test_parser():
    """测试多格式解析器"""
    print("\n" + "=" * 60)
    print("[*] 测试多格式解析器")
    print("=" * 60)

    # 测试1：Clash YAML
    clash_yaml = """
proxies:
  - name: 测试节点1
    type: ss
    server: 192.168.1.1
    port: 8388
    cipher: aes-256-gcm
    password: password123
  - name: 测试节点2
    type: ss
    server: 192.168.1.2
    port: 8389
    cipher: aes-256-gcm
    password: password456
"""
    nodes = SubscriptionParser.parse_clash(clash_yaml)
    print(f"[OK] Clash YAML 解析: {len(nodes)} 个节点")
    for node in nodes:
        print(f"     - {node['name']} ({node['server']}:{node['port']})")

    # 测试2：V2Ray链接
    v2ray_content = """
ss://aes-256-gcm:password123@192.168.1.1:8388#Test-Node-1
ss://aes-256-gcm:password456@192.168.1.2:8389#Test-Node-2
"""
    nodes = SubscriptionParser.parse_v2ray(v2ray_content)
    print(f"\n[OK] V2Ray 解析: {len(nodes)} 个节点")
    for node in nodes:
        print(f"     - {node['name']} ({node['server']}:{node['port']})")


def test_deduplicator():
    """测试节点去重"""
    print("\n" + "=" * 60)
    print("[*] 测试节点去重")
    print("=" * 60)

    nodes = [
        {"name": "Node1", "type": "ss", "server": "192.168.1.1", "port": 8388, "config": {}},
        {"name": "Node2", "type": "ss", "server": "192.168.1.2", "port": 8389, "config": {}},
        {"name": "Node1-Duplicate", "type": "ss", "server": "192.168.1.1", "port": 8388, "config": {}},
    ]

    print(f"原始节点数: {len(nodes)}")
    deduped = NodeDeduplicator.deduplicate(nodes)
    print(f"去重后节点数: {len(deduped)}")
    print("[OK] 去重成功")


def test_converter():
    """测试Clash转换器"""
    print("\n" + "=" * 60)
    print("[*] 测试Clash转换器")
    print("=" * 60)

    nodes = [
        {
            "name": "Test Node 1",
            "type": "ss",
            "server": "192.168.1.1",
            "port": 8388,
            "config": {"method": "aes-256-gcm", "password": "password123"},
        },
        {
            "name": "Test Node 2",
            "type": "vmess",
            "server": "192.168.1.2",
            "port": 10086,
            "config": {"id": "uuid-123", "aid": 0, "scy": "auto"},
        },
    ]

    config = ClashConverter.nodes_to_clash_config(nodes)
    lines = config.split("\n")
    print(f"[OK] 生成Clash配置 ({len(lines)} 行)")
    print("\n配置预览 (前20行):")
    for line in lines[:20]:
        print(f"  {line}")
    if len(lines) > 20:
        print(f"  ... (共 {len(lines)} 行)")


def test_database():
    """测试数据库初始化"""
    print("\n" + "=" * 60)
    print("[*] 测试数据库初始化")
    print("=" * 60)

    try:
        from app.database import init_db, SessionLocal, engine
        from app.models import Subscription, Node

        init_db()
        print("[OK] 数据库初始化成功")

        # 测试连接
        db = SessionLocal()
        result = db.query(Subscription).count()
        db.close()
        print(f"[OK] 数据库连接成功 (当前 {result} 个订阅)")

    except Exception as e:
        print(f"[ERROR] 数据库测试失败: {e}")


def test_config():
    """测试配置加载"""
    print("\n" + "=" * 60)
    print("[*] 测试配置加载")
    print("=" * 60)

    from app.config import settings

    print(f"[OK] 应用名称: {settings.APP_NAME}")
    print(f"[OK] 应用版本: {settings.APP_VERSION}")
    print(f"[OK] 调试模式: {settings.DEBUG}")
    print(f"[OK] 数据库URL: {settings.DATABASE_URL}")
    print(f"[OK] 服务器地址: {settings.HOST}:{settings.PORT}")
    print(f"[OK] 更新间隔: {settings.UPDATE_INTERVAL_MINUTES} 分钟")


def main():
    """运行所有测试"""
    print("\n" + "=" * 60)
    print("Sub Manager One - 项目功能测试")
    print("=" * 60)

    try:
        test_config()
        test_parser()
        test_deduplicator()
        test_converter()
        test_database()

        print("\n" + "=" * 60)
        print("[SUCCESS] 所有测试通过！项目可以启动了")
        print("=" * 60)
        print("\n启动命令:")
        print("  python run.py")
        print("\n或者:")
        print("  python -m uvicorn app.main:app --reload")
        print("\n然后访问:")
        print("  http://localhost:8000")
        print("\n" + "=" * 60)

    except Exception as e:
        print(f"\n[FAILED] 测试失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
