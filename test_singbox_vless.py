#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""测试 sing-box 格式的 VLESS 节点转换"""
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

try:
    import yaml
except ImportError:
    print("错误：PyYAML 未安装")
    sys.exit(1)


def test_singbox_vless():
    """测试 sing-box 格式的 VLESS 节点"""
    print("\n=== 测试 sing-box 格式 VLESS 节点 ===")

    # 模拟你提供的 sing-box 格式节点
    singbox_node = {
        "groupid": "972b8e80-e0b5-423a-93c2-059ffc94bfa0",
        "attach": "",
        "latency": "409",
        "outlet_ip": "",
        "outlet_region": "",
        "server": "nautica.liumai.work",
        "server_port": 443,
        "tag": "1 🇺🇸 Alibaba Cloud - US WS TLS [nautica]",
        "type": "vless",
        "uuid": "b5c53144-6c44-4632-80d0-9be6b08bcada",
        "packet_encoding": "xudp",
        "tls": {
            "enabled": True,
            "server_name": "nautica.liumai.work",
            "utls": {
                "enabled": True
            }
        },
        "transport": {
            "type": "ws",
            "path": "/47.89.136.31-36301",
            "headers": {
                "Host": [
                    "nautica.liumai.work"
                ]
            }
        }
    }

    # 转换为内部格式
    nodes = [
        {
            "name": singbox_node.get("tag"),
            "type": singbox_node.get("type"),
            "server": singbox_node.get("server"),
            "port": singbox_node.get("server_port"),
            "config": singbox_node,
        }
    ]

    print(f"原始 sing-box 配置:")
    print(json.dumps(singbox_node, indent=2, ensure_ascii=False))

    # 转换为 Clash 格式
    proxies = ClashConverter._normalize_proxies(nodes)

    if not proxies:
        print("✗ 转换失败：没有生成代理配置")
        return False

    print(f"\n转换后的 Clash 配置:")
    print(json.dumps(proxies[0], indent=2, ensure_ascii=False))

    # 验证必要字段
    proxy = proxies[0]

    try:
        # 基础字段
        assert proxy["type"] == "vless", f"类型错误: {proxy['type']}"
        assert proxy["server"] == "nautica.liumai.work", f"服务器错误: {proxy['server']}"
        assert proxy["port"] == 443, f"端口错误: {proxy['port']}"
        assert proxy["uuid"] == "b5c53144-6c44-4632-80d0-9be6b08bcada", f"UUID 错误"

        # TLS 配置
        assert proxy["tls"] == True, f"TLS 应该是 True: {proxy['tls']}"
        assert isinstance(proxy["tls"], bool), f"TLS 应该是 bool 类型: {type(proxy['tls'])}"
        assert proxy["servername"] == "nautica.liumai.work", f"servername 错误: {proxy.get('servername')}"
        assert proxy["skip-cert-verify"] == False, f"skip-cert-verify 错误"

        # 传输层配置
        assert proxy["network"] == "ws", f"network 应该是 ws: {proxy.get('network')}"
        assert "ws-opts" in proxy, "缺少 ws-opts 配置"

        ws_opts = proxy["ws-opts"]
        assert ws_opts["path"] == "/47.89.136.31-36301", f"path 错误: {ws_opts.get('path')}"
        assert "headers" in ws_opts, "ws-opts 缺少 headers"
        assert ws_opts["headers"]["Host"] == "nautica.liumai.work", f"Host header 错误: {ws_opts['headers'].get('Host')}"

        # UDP 和加密
        assert proxy["udp"] == True, "udp 应该是 True"
        assert proxy["encryption"] == "none", f"encryption 应该是 none: {proxy.get('encryption')}"

        print("\n✓ 所有字段验证通过")

        # 生成完整的 YAML 配置测试
        print("\n=== 生成完整 YAML 配置 ===")
        yaml_config = ClashConverter.nodes_to_clash_config(nodes, proxy_groups=False, rules=False)

        if yaml_config:
            print("生成的 YAML:")
            print(yaml_config)

            # 验证 YAML 可以被解析
            parsed = yaml.safe_load(yaml_config)
            if parsed and "proxies" in parsed and parsed["proxies"]:
                proxy_yaml = parsed["proxies"][0]
                # 验证类型
                assert isinstance(proxy_yaml["tls"], bool), f"YAML 中的 tls 必须是 bool: {type(proxy_yaml['tls'])}"
                assert isinstance(proxy_yaml["udp"], bool), f"YAML 中的 udp 必须是 bool: {type(proxy_yaml['udp'])}"
                print("\n✓ YAML 格式正确，可以被 Clash 解析")
            else:
                print("\n✗ YAML 解析后没有找到 proxies")
                return False
        else:
            print("\n✗ 生成 YAML 配置失败")
            return False

        return True

    except AssertionError as e:
        print(f"\n✗ 验证失败: {e}")
        return False
    except Exception as e:
        print(f"\n✗ 发生错误: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """运行测试"""
    print("=" * 60)
    print("测试 sing-box 格式 VLESS 节点转换")
    print("=" * 60)

    try:
        if test_singbox_vless():
            print("\n" + "=" * 60)
            print("✓ sing-box 格式 VLESS 节点转换成功")
            print("=" * 60)
            return 0
        else:
            print("\n" + "=" * 60)
            print("✗ 测试失败")
            print("=" * 60)
            return 1
    except Exception as e:
        print(f"\n✗ 测试过程发生错误: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
