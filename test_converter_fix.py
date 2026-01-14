#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""测试转换器修复 - 验证节点配置是否符合 example.yaml 格式"""
import sys
import json
from pathlib import Path

# 设置控制台编码
if sys.platform == "win32":
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent))

from app.services.converter import ClashConverter
from app.services.parser import SubscriptionParser


def test_ss_node():
    """测试 SS 节点配置"""
    print("\n=== 测试 SS 节点 ===")
    nodes = [
        {
            "name": "🇭🇰 香港测试",
            "type": "ss",
            "server": "test.example.com",
            "port": 12345,
            "config": {
                "method": "aes-256-gcm",
                "password": "test-password",
            }
        }
    ]

    proxies = ClashConverter._normalize_proxies(nodes)
    print(f"生成的配置: {json.dumps(proxies[0], indent=2, ensure_ascii=False)}")

    # 验证必要字段
    assert proxies[0]["udp"] == True, "SS 节点缺少 udp 字段"
    assert proxies[0]["type"] == "ss"
    assert proxies[0]["cipher"] == "aes-256-gcm"
    print("✓ SS 节点配置正确")


def test_vmess_node():
    """测试 VMess 节点配置"""
    print("\n=== 测试 VMess 节点 ===")
    nodes = [
        {
            "name": "🇯🇵 日本测试",
            "type": "vmess",
            "server": "test.example.com",
            "port": 64656,
            "config": {
                "id": "test-uuid-1234",
                "aid": 1,
                "scy": "auto",
            }
        }
    ]

    proxies = ClashConverter._normalize_proxies(nodes)
    print(f"生成的配置: {json.dumps(proxies[0], indent=2, ensure_ascii=False)}")

    # 验证必要字段
    assert proxies[0]["uuid"] == "test-uuid-1234", "VMess uuid 不正确"
    assert proxies[0]["alterId"] == 1, "VMess alterId 不正确"
    assert proxies[0]["cipher"] == "auto", "VMess cipher 不正确"
    assert proxies[0]["udp"] == True, "VMess 节点缺少 udp 字段"
    assert proxies[0]["tls"] == False, "VMess 节点缺少 tls 字段"
    assert proxies[0]["skip-cert-verify"] == False, "VMess 节点缺少 skip-cert-verify 字段"
    print("✓ VMess 节点配置正确")


def test_vmess_with_string_bool():
    """测试字符串布尔值的 VMess 节点（模拟从某些订阅源解析的情况）"""
    print("\n=== 测试字符串布尔值的 VMess 节点 ===")
    nodes = [
        {
            "name": "🇯🇵 日本测试 String Bool",
            "type": "vmess",
            "server": "test.example.com",
            "port": 64656,
            "config": {
                "id": "test-uuid-1234",
                "aid": 1,
                "scy": "auto",
                "tls": "true",  # 字符串类型的布尔值
                "skip-cert-verify": "false",  # 字符串类型的布尔值
                "udp": "1",  # 数字字符串类型的布尔值
            }
        }
    ]

    proxies = ClashConverter._normalize_proxies(nodes)
    print(f"生成的配置: {json.dumps(proxies[0], indent=2, ensure_ascii=False)}")

    # 验证类型转换
    assert isinstance(proxies[0]["tls"], bool), f"tls 应该是 bool 类型，实际是 {type(proxies[0]['tls'])}"
    assert isinstance(proxies[0]["udp"], bool), f"udp 应该是 bool 类型，实际是 {type(proxies[0]['udp'])}"
    assert isinstance(proxies[0]["skip-cert-verify"], bool), f"skip-cert-verify 应该是 bool 类型，实际是 {type(proxies[0]['skip-cert-verify'])}"

    # 验证转换结果
    assert proxies[0]["tls"] == True, "字符串 'true' 应该转换为 True"
    assert proxies[0]["udp"] == True, "字符串 '1' 应该转换为 True"
    assert proxies[0]["skip-cert-verify"] == False, "字符串 'false' 应该转换为 False"
    print("✓ 字符串布尔值正确转换为 bool 类型")


def test_vless_node():
    """测试 VLESS 节点配置"""
    print("\n=== 测试 VLESS 节点 ===")
    nodes = [
        {
            "name": "🇺🇸 美国测试",
            "type": "vless",
            "server": "test.example.com",
            "port": 443,
            "config": {
                "uuid": "test-uuid-5678",
                "encryption": "none",
            }
        }
    ]

    proxies = ClashConverter._normalize_proxies(nodes)
    print(f"生成的配置: {json.dumps(proxies[0], indent=2, ensure_ascii=False)}")

    # 验证必要字段
    assert proxies[0]["uuid"] == "test-uuid-5678", "VLESS uuid 不正确"
    assert proxies[0]["encryption"] == "none", "VLESS encryption 不正确"
    assert proxies[0]["udp"] == True, "VLESS 节点缺少 udp 字段"
    assert proxies[0]["tls"] == False, "VLESS 节点缺少 tls 字段"
    assert proxies[0]["skip-cert-verify"] == False, "VLESS 节点缺少 skip-cert-verify 字段"
    print("✓ VLESS 节点配置正确")


def test_trojan_node():
    """测试 Trojan 节点配置"""
    print("\n=== 测试 Trojan 节点 ===")
    nodes = [
        {
            "name": "🇸🇬 新加坡测试",
            "type": "trojan",
            "server": "test.example.com",
            "port": 443,
            "config": {
                "password": "test-trojan-password",
            }
        }
    ]

    proxies = ClashConverter._normalize_proxies(nodes)
    print(f"生成的配置: {json.dumps(proxies[0], indent=2, ensure_ascii=False)}")

    # 验证必要字段
    assert proxies[0]["password"] == "test-trojan-password", "Trojan password 不正确"
    assert proxies[0]["udp"] == True, "Trojan 节点缺少 udp 字段"
    assert proxies[0]["tls"] == True, "Trojan 节点 tls 应该默认为 True"
    assert proxies[0]["skip-cert-verify"] == False, "Trojan 节点缺少 skip-cert-verify 字段"
    print("✓ Trojan 节点配置正确")


def test_vmess_with_network():
    """测试带传输层配置的 VMess 节点"""
    print("\n=== 测试带 WebSocket 的 VMess 节点 ===")
    nodes = [
        {
            "name": "🇯🇵 日本 WS",
            "type": "vmess",
            "server": "test.example.com",
            "port": 443,
            "config": {
                "id": "test-uuid-ws",
                "aid": 0,
                "net": "ws",  # 使用标准 vmess 的 net 字段
                "path": "/vmess",
                "host": "test.example.com",
                "tls": True,
            }
        }
    ]

    proxies = ClashConverter._normalize_proxies(nodes)
    print(f"生成的配置: {json.dumps(proxies[0], indent=2, ensure_ascii=False)}")

    # 验证字段
    assert proxies[0]["network"] == "ws", "未正确识别 net 字段为 network"
    assert proxies[0]["tls"] == True, "TLS 配置不正确"
    assert "ws-opts" in proxies[0], "未生成 ws-opts"
    print("✓ VMess WebSocket 节点配置正确")


def main():
    """运行所有测试"""
    print("=" * 60)
    print("开始测试转换器修复")
    print("=" * 60)

    try:
        test_ss_node()
        test_vmess_node()
        test_vmess_with_string_bool()  # 新增：测试字符串布尔值
        test_vless_node()
        test_trojan_node()
        test_vmess_with_network()

        print("\n" + "=" * 60)
        print("✓ 所有测试通过！配置生成符合 example.yaml 格式")
        print("=" * 60)

    except AssertionError as e:
        print(f"\n✗ 测试失败: {e}")
        return 1
    except Exception as e:
        print(f"\n✗ 发生错误: {e}")
        import traceback
        traceback.print_exc()
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
