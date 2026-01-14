#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""YAML 格式验证测试 - 确保生成的 YAML 可以被 Clash 正确解析"""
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
    print("错误：PyYAML 未安装，无法进行 YAML 验证")
    sys.exit(1)


def validate_yaml_types(config_str: str) -> bool:
    """
    验证生成的 YAML 配置中所有字段类型是否正确

    Args:
        config_str: YAML 配置字符串

    Returns:
        是否通过验证
    """
    print("\n=== 验证 YAML 类型 ===")

    try:
        # 解析 YAML
        config = yaml.safe_load(config_str)

        if not isinstance(config, dict):
            print(f"✗ 配置不是字典类型: {type(config)}")
            return False

        # 检查 proxies
        proxies = config.get("proxies", [])
        if not isinstance(proxies, list):
            print(f"✗ proxies 不是列表类型: {type(proxies)}")
            return False

        print(f"✓ 配置包含 {len(proxies)} 个节点")

        # 验证每个节点
        for i, proxy in enumerate(proxies):
            if not isinstance(proxy, dict):
                print(f"✗ 节点 {i} 不是字典类型")
                return False

            name = proxy.get("name", f"节点{i}")
            node_type = proxy.get("type")

            # 检查布尔字段
            bool_fields = ["tls", "udp", "skip-cert-verify"]
            for field in bool_fields:
                if field in proxy:
                    value = proxy[field]
                    if not isinstance(value, bool):
                        print(f"✗ 节点 '{name}' 的 {field} 字段类型错误: "
                              f"期望 bool，实际 {type(value).__name__} = {value}")
                        return False

            # 检查整数字段
            int_fields = ["port", "alterId"]
            for field in int_fields:
                if field in proxy:
                    value = proxy[field]
                    if not isinstance(value, int):
                        print(f"✗ 节点 '{name}' 的 {field} 字段类型错误: "
                              f"期望 int，实际 {type(value).__name__} = {value}")
                        return False

            print(f"  ✓ 节点 {i+1}/{len(proxies)}: {name} ({node_type}) - 类型检查通过")

        print("\n✓ 所有节点的类型验证通过")
        return True

    except yaml.YAMLError as e:
        print(f"✗ YAML 解析失败: {e}")
        return False
    except Exception as e:
        print(f"✗ 验证过程出错: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_mixed_nodes_yaml():
    """测试混合节点类型的 YAML 生成"""
    print("\n=== 测试混合节点 YAML 生成 ===")

    nodes = [
        # SS 节点
        {
            "name": "🇭🇰 HK-SS",
            "type": "ss",
            "server": "hk.example.com",
            "port": 8388,
            "config": {
                "method": "aes-256-gcm",
                "password": "password123",
            }
        },
        # VMess 节点（字符串布尔值）
        {
            "name": "🇯🇵 JP-VMess",
            "type": "vmess",
            "server": "jp.example.com",
            "port": 443,
            "config": {
                "id": "uuid-1234",
                "aid": 0,
                "tls": "true",  # 字符串布尔值
                "net": "ws",
                "path": "/vmess",
            }
        },
        # VLESS 节点
        {
            "name": "🇺🇸 US-VLESS",
            "type": "vless",
            "server": "us.example.com",
            "port": 443,
            "config": {
                "uuid": "uuid-5678",
                "encryption": "none",
                "tls": "1",  # 数字字符串布尔值
                "network": "tcp",
            }
        },
        # Trojan 节点
        {
            "name": "🇸🇬 SG-Trojan",
            "type": "trojan",
            "server": "sg.example.com",
            "port": 443,
            "config": {
                "password": "trojan-pass",
                "skip-cert-verify": "false",  # 字符串布尔值
            }
        },
    ]

    # 生成 Clash 配置
    yaml_str = ClashConverter.nodes_to_clash_config(
        nodes,
        proxy_groups=True,
        rules=True
    )

    if not yaml_str:
        print("✗ 生成 YAML 配置失败")
        return False

    print(f"✓ 成功生成 YAML 配置 ({len(yaml_str)} 字符)")

    # 保存到文件以便查看
    test_file = Path(__file__).parent / "test_output.yaml"
    with open(test_file, "w", encoding="utf-8") as f:
        f.write(yaml_str)
    print(f"✓ 配置已保存到: {test_file}")

    # 验证 YAML 格式
    return validate_yaml_types(yaml_str)


def main():
    """运行验证测试"""
    print("=" * 60)
    print("开始 YAML 格式验证测试")
    print("=" * 60)

    try:
        if test_mixed_nodes_yaml():
            print("\n" + "=" * 60)
            print("✓ YAML 格式验证全部通过")
            print("生成的配置可以安全地用于 Clash")
            print("=" * 60)
            return 0
        else:
            print("\n" + "=" * 60)
            print("✗ YAML 格式验证失败")
            print("=" * 60)
            return 1

    except Exception as e:
        print(f"\n✗ 测试过程发生错误: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
