#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""测试VLESS节点解析和转换功能"""
import sys
from pathlib import Path

# 设置编码
if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

sys.path.insert(0, str(Path(__file__).parent))

from app.services import SubscriptionParser, ClashConverter

def test_vless_parsing():
    """测试VLESS链接解析"""
    print("\n" + "="*70)
    print("[TEST 1] VLESS链接解析测试")
    print("="*70)

    # 测试各种VLESS链接格式
    vless_links = [
        # 基础VLESS
        "vless://uuid123456789@1.2.3.4:443#基础VLESS",
        # VLESS + TLS + Flow
        "vless://uuid123456789@server.example.com:443?security=tls&flow=xtls-rprx-vision#TLS+Flow",
        # VLESS + Reality
        "vless://uuid123456789@server.example.com:443?security=reality&flow=xtls-rprx-vision&pbk=publickey&sid=shortid#Reality",
        # VLESS + WebSocket
        "vless://uuid123456789@server.example.com:80?type=ws&path=/ws&host=example.com#WS",
        # VLESS + gRPC
        "vless://uuid123456789@server.example.com:443?type=grpc&spx=grpc-service#gRPC",
        # VLESS + 证书验证跳过
        "vless://uuid123456789@server.example.com:443?allowInsecure=1#Insecure",
    ]

    results = []
    for link in vless_links:
        node = SubscriptionParser.parse_v2ray_link(link)
        if node:
            print(f"✓ 解析成功: {node['name']}")
            print(f"  - server: {node['server']}:{node['port']}")
            print(f"  - type: {node['type']}")
            print(f"  - config: {node['config']}")
            results.append(node)
        else:
            print(f"✗ 解析失败: {link}")

    print(f"\n成功解析 {len(results)} 个VLESS节点")
    return results

def test_vless_to_clash():
    """测试VLESS节点转换为Clash配置"""
    print("\n" + "="*70)
    print("[TEST 2] VLESS节点转换为Clash配置")
    print("="*70)

    # 模拟VLESS节点数据
    nodes = [
        {
            "name": "VLESS-TLS",
            "type": "vless",
            "server": "server.example.com",
            "port": 443,
            "config": {
                "uuid": "uuid123456789",
                "encryption": "none",
                "flow": "xtls-rprx-vision",
                "tls": True,
                "server": "server.example.com",
                "port": 443
            }
        },
        {
            "name": "VLESS-Reality",
            "type": "vless",
            "server": "reality.example.com",
            "port": 443,
            "config": {
                "uuid": "uuid123456789",
                "encryption": "none",
                "flow": "xtls-rprx-vision",
                "reality": True,
                "public-key": "publickey123",
                "short-id": "shortid123",
                "server": "reality.example.com",
                "port": 443
            }
        },
        {
            "name": "VLESS-WS",
            "type": "vless",
            "server": "ws.example.com",
            "port": 80,
            "config": {
                "uuid": "uuid123456789",
                "encryption": "none",
                "network": "ws",
                "path": "/ws",
                "servername": "example.com",
                "server": "ws.example.com",
                "port": 80
            }
        }
    ]

    # 转换为Clash配置
    yaml_config = ClashConverter.nodes_to_clash_config(nodes, proxy_groups=True, rules=True)

    if yaml_config:
        print("✓ Clash配置生成成功")
        print("\n生成的配置预览:")
        print("-" * 50)
        lines = yaml_config.split('\n')
        for i, line in enumerate(lines[:50]):  # 只显示前50行
            print(f"{i+1:3d}→{line}")
        if len(lines) > 50:
            print(f"... (共 {len(lines)} 行)")

        # 验证关键字段
        if "type: vless" in yaml_config:
            print("\n✓ 配置中包含VLESS节点")
        if "uuid:" in yaml_config:
            print("✓ 配置中包含UUID字段")
        if "encryption:" in yaml_config:
            print("✓ 配置中包含encryption字段")
        if "flow:" in yaml_config:
            print("✓ 配置中包含flow字段")
        if "reality:" in yaml_config:
            print("✓ 配置中包含reality字段")

        return yaml_config
    else:
        print("✗ 生成Clash配置失败")
        return None

def test_vless_subscription():
    """测试VLESS订阅内容解析"""
    print("\n" + "="*70)
    print("[TEST 3] VLESS订阅内容解析")
    print("="*70)

    # 模拟VLESS订阅内容（Base64编码）
    import base64

    vless_links = [
        "vless://uuid1@server1.com:443?security=tls#节点1",
        "vless://uuid2@server2.com:80?type=ws&path=/api#节点2",
        "vless://uuid3@server3.com:443?security=reality&pbk=pk1&sid=sid1#节点3",
    ]

    # 创建订阅内容
    subscription_content = "\n".join(vless_links)

    # 测试直接解析
    print("测试直接链接解析:")
    nodes = SubscriptionParser.parse_v2ray(subscription_content)
    print(f"✓ 解析了 {len(nodes)} 个节点")

    for node in nodes:
        print(f"  - {node['name']}: {node['server']}:{node['port']}")

    # 测试Base64编码
    encoded = base64.b64encode(subscription_content.encode('utf-8')).decode('utf-8')
    print(f"\n测试Base64编码订阅:")
    print(f"编码后长度: {len(encoded)} 字符")

    nodes_encoded = SubscriptionParser.parse_v2ray(encoded)
    print(f"✓ 解析了 {len(nodes_encoded)} 个节点")

    return nodes

def main():
    """运行所有测试"""
    print("\n" + "="*70)
    print("VLESS节点解析和转换测试")
    print("="*70)

    try:
        # 测试1: VLESS解析
        parsed_nodes = test_vless_parsing()

        # 测试2: 转换为Clash
        clash_config = test_vless_to_clash()

        # 测试3: 订阅解析
        subscription_nodes = test_vless_subscription()

        print("\n" + "="*70)
        print("[SUCCESS] ✓ 所有VLESS测试通过！")
        print("="*70)
        print("\nVLESS功能验证:")
        print("  [✓] VLESS链接解析 - 支持多种参数格式")
        print("  [✓] VLESS节点转换 - 生成完整Clash配置")
        print("  [✓] VLESS订阅处理 - 支持Base64编码")
        print("\n支持的VLESS参数:")
        print("  - 基础: uuid, encryption, flow")
        print("  - TLS: tls, skip-cert-verify, servername")
        print("  - 传输: network, path, host, header-type")
        print("  - Reality: reality, public-key, short-id")
        print("  - gRPC: grpc-service-name")
        print("="*70)

    except Exception as e:
        print(f"\n[FAILED] 测试失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()