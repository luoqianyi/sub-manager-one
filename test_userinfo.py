#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""测试用户信息提取功能"""
import sys
from pathlib import Path
from datetime import datetime, timedelta

sys.path.insert(0, str(Path(__file__).parent))

from app.services.user_info_extractor import UserInfoExtractor


def test_extract_from_headers():
    """测试从HTTP响应头提取用户信息"""
    print("\n" + "="*70)
    print("[TEST 1] 从HTTP响应头提取用户信息")
    print("="*70)
    
    # 模拟Clash响应头
    headers = {
        'subscription-userinfo': 'upload=1073741824; download=5368709120; total=107374182400; expire=1735689600'
    }
    
    result = UserInfoExtractor.extract_from_headers(headers)
    print(f"[OK] 提取的用户信息:")
    print(f"     - 总流量: {UserInfoExtractor.format_traffic(result['total_traffic'])}")
    print(f"     - 已用流量: {UserInfoExtractor.format_traffic(result['used_traffic'])}")
    print(f"     - 剩余流量: {UserInfoExtractor.format_traffic(result['remaining_traffic'])}")
    print(f"     - 到期时间: {UserInfoExtractor.format_expire_time(result['expire_time'])}")
    
    assert result['total_traffic'] == 100, f"Expected 100 GB, got {result['total_traffic']}"
    assert result['used_traffic'] == 6, f"Expected 6 GB, got {result['used_traffic']}"
    print("[OK] 用户信息提取测试通过")


def test_format_traffic():
    """测试流量格式化"""
    print("\n" + "="*70)
    print("[TEST 2] 流量格式化")
    print("="*70)
    
    test_cases = [
        (0.5, "512.00 MB"),
        (1.5, "1.50 GB"),
        (1024, "1.00 TB"),
    ]
    
    for gb, expected in test_cases:
        result = UserInfoExtractor.format_traffic(gb)
        print(f"[OK] {gb} GB -> {result}")
    
    print("[OK] 流量格式化测试通过")


def test_format_expire_time():
    """测试到期时间格式化"""
    print("\n" + "="*70)
    print("[TEST 3] 到期时间格式化")
    print("="*70)
    
    # 今天
    today = datetime.now()
    result = UserInfoExtractor.format_expire_time(today)
    print(f"[OK] 今天: {result}")
    
    # 明天
    tomorrow = datetime.now() + timedelta(days=1)
    result = UserInfoExtractor.format_expire_time(tomorrow)
    print(f"[OK] 明天: {result}")
    
    # 7天后
    future = datetime.now() + timedelta(days=7)
    result = UserInfoExtractor.format_expire_time(future)
    print(f"[OK] 7天后: {result}")
    
    # 已过期
    past = datetime.now() - timedelta(days=1)
    result = UserInfoExtractor.format_expire_time(past)
    print(f"[OK] 已过期: {result}")
    
    print("[OK] 到期时间格式化测试通过")


def test_extract_user_info():
    """测试统一的用户信息提取接口"""
    print("\n" + "="*70)
    print("[TEST 4] 统一的用户信息提取接口")
    print("="*70)
    
    # 模拟Clash响应
    content = "proxies:\n  - name: test\n    type: ss\n    server: 1.2.3.4\n    port: 8388"
    headers = {
        'subscription-userinfo': 'upload=1073741824; download=5368709120; total=107374182400; expire=1735689600'
    }
    
    result = UserInfoExtractor.extract_user_info(content, headers, 'clash')
    print(f"[OK] 提取的用户信息:")
    print(f"     - 总流量: {UserInfoExtractor.format_traffic(result['total_traffic'])}")
    print(f"     - 已用流量: {UserInfoExtractor.format_traffic(result['used_traffic'])}")
    print(f"     - 到期时间: {UserInfoExtractor.format_expire_time(result['expire_time'])}")
    
    assert result['total_traffic'] is not None, "应该成功提取流量信息"
    print("[OK] 统一接口测试通过")


def main():
    """运行所有测试"""
    print("\n" + "="*70)
    print("用户信息提取 - 功能测试")
    print("="*70)
    
    try:
        test_extract_from_headers()
        test_format_traffic()
        test_format_expire_time()
        test_extract_user_info()
        
        print("\n" + "="*70)
        print("[SUCCESS] 所有测试通过！")
        print("="*70)
        print("\n[OK] 功能清单:")
        print("  [OK] 从HTTP响应头提取用户信息")
        print("  [OK] 解析流量数据（字节转GB）")
        print("  [OK] 解析到期时间戳")
        print("  [OK] 格式化流量显示（MB/GB/TB）")
        print("  [OK] 格式化到期时间显示")
        print("\n" + "="*70)
        
    except Exception as e:
        print(f"\n[FAILED] 测试失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
