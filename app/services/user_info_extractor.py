"""订阅用户信息提取工具"""
import re
import base64
from datetime import datetime
from typing import Dict, Optional, Tuple
import logging

logger = logging.getLogger(__name__)


class UserInfoExtractor:
    """从订阅响应中提取用户信息（流量、到期时间等）"""

    @staticmethod
    def extract_from_headers(headers: Dict[str, str]) -> Dict[str, Optional[float | datetime]]:
        """
        从HTTP响应头提取用户信息

        Args:
            headers: HTTP响应头

        Returns:
            {
                'total_traffic': float (GB),
                'used_traffic': float (GB),
                'expire_time': datetime,
                'remaining_traffic': float (GB)
            }
        """
        result = {
            'total_traffic': None,
            'used_traffic': None,
            'expire_time': None,
            'remaining_traffic': None,
        }

        # 查找subscription-userinfo或相似的响应头
        userinfo = None
        for key, value in headers.items():
            if 'userinfo' in key.lower() or 'subscription' in key.lower():
                userinfo = value
                break

        if not userinfo:
            return result

        logger.info(f"Found userinfo header: {userinfo}")

        # 解析userinfo格式
        # 格式通常为: upload=1234567; download=7654321; total=10737418240; expire=1704067200
        try:
            # 分割键值对
            parts = userinfo.split(';')
            info_dict = {}

            for part in parts:
                part = part.strip()
                if '=' in part:
                    key, value = part.split('=', 1)
                    info_dict[key.strip()] = value.strip()

            # 提取流量信息（字节转GB）
            if 'upload' in info_dict:
                upload_bytes = int(info_dict['upload'])
                result['used_traffic'] = upload_bytes / (1024 ** 3)  # 字节转GB

            if 'download' in info_dict:
                download_bytes = int(info_dict['download'])
                # 如果没有upload，download就是已用流量
                if 'upload' not in info_dict:
                    result['used_traffic'] = download_bytes / (1024 ** 3)
                else:
                    # 如果有upload，则总的使用流量是upload+download
                    upload_bytes = int(info_dict['upload'])
                    result['used_traffic'] = (upload_bytes + download_bytes) / (1024 ** 3)

            if 'total' in info_dict:
                total_bytes = int(info_dict['total'])
                result['total_traffic'] = total_bytes / (1024 ** 3)  # 字节转GB

                # 计算剩余流量
                if result['used_traffic'] is not None:
                    result['remaining_traffic'] = result['total_traffic'] - result['used_traffic']

            # 提取到期时间
            if 'expire' in info_dict:
                try:
                    expire_timestamp = int(info_dict['expire'])
                    result['expire_time'] = datetime.fromtimestamp(expire_timestamp)
                except (ValueError, OSError) as e:
                    logger.warning(f"Failed to parse expire time: {e}")

            logger.info(f"Extracted user info: {result}")

        except Exception as e:
            logger.error(f"Failed to parse userinfo: {e}")

        return result

    @staticmethod
    def extract_from_v2ray_content(content: str) -> Dict[str, Optional[float | datetime]]:
        """
        从V2Ray订阅内容中提取用户信息

        Args:
            content: 订阅内容

        Returns:
            同extract_from_headers
        """
        result = {
            'total_traffic': None,
            'used_traffic': None,
            'expire_time': None,
            'remaining_traffic': None,
        }

        # V2Ray订阅可能在最后一行包含用户信息注释
        lines = content.strip().split('\n')

        for line in reversed(lines):
            line = line.strip()

            # 跳过链接行
            if line.startswith(('ss://', 'vmess://', 'vless://', 'trojan://')):
                continue

            # 可能是注释或编码的用户信息
            if '#' in line:
                # 尝试解码
                try:
                    parts = line.split('#', 1)
                    if len(parts) > 1:
                        encoded = parts[1].strip()
                        # 尝试Base64解码
                        try:
                            decoded = base64.b64decode(encoded).decode('utf-8')
                            logger.info(f"Decoded V2Ray info: {decoded}")

                            # 尝试解析用户信息
                            if 'expire' in decoded or 'traffic' in decoded:
                                # 使用与headers相同的解析方法
                                fake_headers = {'subscription-userinfo': decoded}
                                return UserInfoExtractor.extract_from_headers(fake_headers)
                        except Exception:
                            pass
                except Exception as e:
                    logger.debug(f"Failed to extract info from line: {e}")

        return result

    @staticmethod
    def extract_user_info(
        content: str,
        headers: Optional[Dict[str, str]] = None,
        format_type: str = 'unknown'
    ) -> Dict[str, Optional[float | datetime]]:
        """
        统一的用户信息提取接口

        Args:
            content: 订阅内容
            headers: HTTP响应头
            format_type: 订阅格式类型

        Returns:
            用户信息字典
        """
        # 首先尝试从响应头提取
        if headers:
            result = UserInfoExtractor.extract_from_headers(headers)
            if result['total_traffic'] is not None:
                return result

        # 对于V2Ray格式，尝试从内容提取
        if format_type == 'v2ray':
            result = UserInfoExtractor.extract_from_v2ray_content(content)
            if result['total_traffic'] is not None:
                return result

        # 如果没有提取到信息，返回空结果
        return {
            'total_traffic': None,
            'used_traffic': None,
            'expire_time': None,
            'remaining_traffic': None,
        }

    @staticmethod
    def format_traffic(gb: Optional[float]) -> str:
        """
        格式化流量显示

        Args:
            gb: 流量（GB）

        Returns:
            格式化后的字符串
        """
        if gb is None:
            return '未知'

        if gb < 1:
            return f"{gb * 1024:.2f} MB"
        elif gb < 1024:
            return f"{gb:.2f} GB"
        else:
            return f"{gb / 1024:.2f} TB"

    @staticmethod
    def format_expire_time(expire_time: Optional[datetime]) -> str:
        """
        格式化到期时间显示

        Args:
            expire_time: 到期时间

        Returns:
            格式化后的字符串
        """
        if expire_time is None:
            return '未知'

        now = datetime.now()
        delta = expire_time - now

        if delta.days < 0:
            return f"已过期 ({expire_time.strftime('%Y-%m-%d')})"
        elif delta.days == 0:
            return f"今天到期"
        elif delta.days == 1:
            return f"明天到期"
        elif delta.days <= 7:
            return f"{delta.days}天后到期"
        else:
            return f"{expire_time.strftime('%Y-%m-%d')}到期"
