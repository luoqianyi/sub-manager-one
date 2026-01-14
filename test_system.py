#!/usr/bin/env python3
"""测试多用户系统功能"""
import requests
import json
import time

BASE_URL = "http://localhost:8000"

def test_system():
    print("=" * 60)
    print("Sub Manager One - 多用户系统测试")
    print("=" * 60)

    # 1. 测试登录
    print("\n1. 测试admin用户登录...")
    login_data = {"username": "admin", "password": "admin123"}
    try:
        response = requests.post(f"{BASE_URL}/api/auth/login", json=login_data)
        if response.status_code == 200:
            token_data = response.json()
            access_token = token_data["access_token"]
            print(f"[OK] 登录成功")
            print(f"    Token: {access_token[:20]}...")
        else:
            print(f"[ERROR] 登录失败: {response.status_code} - {response.text}")
            return
    except Exception as e:
        print(f"[ERROR] 无法连接到服务器: {e}")
        print("请确保应用正在运行: python app/main.py")
        return

    headers = {"Authorization": f"Bearer {access_token}"}

    # 2. 获取当前用户信息
    print("\n2. 获取当前用户信息...")
    response = requests.get(f"{BASE_URL}/api/auth/me", headers=headers)
    if response.status_code == 200:
        user_info = response.json()
        print(f"[OK] 用户信息: {user_info}")
    else:
        print(f"[ERROR] 获取用户信息失败: {response.text}")

    # 3. 获取订阅列表
    print("\n3. 获取订阅列表...")
    response = requests.get(f"{BASE_URL}/api/subscriptions", headers=headers)
    if response.status_code == 200:
        subscriptions = response.json()
        print(f"[OK] 找到 {len(subscriptions)} 个订阅")
        for sub in subscriptions:
            print(f"    - {sub['name']}: {sub['node_count']} 节点, user_id={sub.get('user_id', 'N/A')}")
    else:
        print(f"[ERROR] 获取订阅失败: {response.text}")

    # 4. 获取节点列表
    print("\n4. 获取节点列表...")
    response = requests.get(f"{BASE_URL}/api/nodes", headers=headers)
    if response.status_code == 200:
        nodes = response.json()
        print(f"[OK] 找到 {len(nodes)} 个节点")
        if len(nodes) > 0:
            print(f"    示例节点: {nodes[0]['name']} ({nodes[0]['type']}) - {nodes[0]['server']}:{nodes[0]['port']}")
    else:
        print(f"[ERROR] 获取节点失败: {response.text}")

    # 5. 获取统计信息
    print("\n5. 获取统计信息...")
    response = requests.get(f"{BASE_URL}/api/nodes/stats", headers=headers)
    if response.status_code == 200:
        stats = response.json()
        print(f"[OK] 统计信息:")
        print(f"    - 总订阅: {stats['total_subscriptions']}")
        print(f"    - 总节点: {stats['total_nodes']}")
        print(f"    - 启用订阅: {stats['enabled_subscriptions']}")
        print(f"    - 节点类型统计: {stats['nodes_by_type']}")
    else:
        print(f"[ERROR] 获取统计失败: {response.text}")

    # 6. 测试Clash配置生成
    print("\n6. 测试Clash配置生成...")
    response = requests.get(f"{BASE_URL}/api/clash/config", headers=headers)
    if response.status_code == 200:
        config = response.text
        print(f"[OK] Clash配置生成成功")
        print(f"    配置长度: {len(config)} 字符")
        # 显示前几行
        lines = config.split('\n')[:5]
        for line in lines:
            print(f"    {line}")
    else:
        print(f"[ERROR] 生成Clash配置失败: {response.text}")

    # 7. 测试创建新用户
    print("\n7. 测试注册新用户...")
    new_user = {
        "username": f"testuser_{int(time.time())}",
        "password": "testpass123",
        "email": "test@example.com"
    }
    response = requests.post(f"{BASE_URL}/api/auth/register", json=new_user)
    if response.status_code == 201:
        print(f"[OK] 新用户注册成功: {new_user['username']}")
    else:
        print(f"[ERROR] 用户注册失败: {response.text}")

    # 8. 测试创建订阅（验证用户隔离）
    print("\n8. 测试创建订阅...")
    new_sub = {
        "name": f"测试订阅_{int(time.time())}",
        "url": "https://example.com/sub",
        "enabled": True
    }
    response = requests.post(f"{BASE_URL}/api/subscriptions", json=new_sub, headers=headers)
    if response.status_code == 201:
        sub = response.json()
        print(f"[OK] 订阅创建成功: {sub['name']}, user_id={sub['user_id']}")
    else:
        print(f"[ERROR] 订阅创建失败: {response.text}")

    # 9. 再次获取订阅列表验证
    print("\n9. 验证用户隔离...")
    response = requests.get(f"{BASE_URL}/api/subscriptions", headers=headers)
    if response.status_code == 200:
        subscriptions = response.json()
        print(f"[OK] 当前用户有 {len(subscriptions)} 个订阅")
        # 验证所有订阅都属于当前用户
        all_match = all(sub.get('user_id') == user_info['id'] for sub in subscriptions)
        if all_match:
            print("    ✅ 所有订阅都正确绑定到当前用户")
        else:
            print("    ❌ 部分订阅未正确绑定")
    else:
        print(f"[ERROR] 获取订阅失败: {response.text}")

    print("\n" + "=" * 60)
    print("测试完成！")
    print("=" * 60)

if __name__ == "__main__":
    test_system()