"""多格式订阅解析器 - 支持Clash、V2Ray、SingBox等格式"""
import json
import base64
import logging
import re
from typing import List, Dict, Optional, Any
from urllib.parse import urlparse, parse_qs, unquote

try:
    import yaml
except ImportError:
    yaml = None

logger = logging.getLogger(__name__)


class SubscriptionParser:
    """订阅解析器 - 支持多种格式"""

    @staticmethod
    def _clean_yaml_content(content: str) -> str:
        """
        清理YAML内容中的非标准标签

        处理常见的非标准YAML标签：
        - !<str> 转换为标准字符串值
        - !<int> 转换为标准整数值
        - 其他 !<type> 标签转换为标准值
        """
        # 处理 !<type> 格式的非标准标签（如 !<str>、!<int> 等）
        # 将 !<str> value 替换为 "value" 字符串格式
        def replace_custom_tag(match):
            tag_type = match.group(1)  # 提取类型，如 'str', 'int'
            value = match.group(2).strip()  # 提取值

            if tag_type.lower() == 'str':
                # 对字符串进行引号处理
                if not (value.startswith('"') and value.endswith('"')) and \
                   not (value.startswith("'") and value.endswith("'")):
                    value = f'"{value}"'
            elif tag_type.lower() in ['int', 'integer']:
                # 整数保持原样
                pass
            elif tag_type.lower() in ['bool', 'boolean']:
                # 布尔值保持原样
                pass
            else:
                # 其他类型的值按字符串处理
                if not (value.startswith('"') and value.endswith('"')) and \
                   not (value.startswith("'") and value.endswith("'")):
                    value = f'"{value}"'

            return value

        # 匹配 !<type> value 模式（包括花括号内的内容）
        # 例如：!<str> 123 或 cipher: aes-256-gcm, password: !<str> 123}
        content = re.sub(r'!<(\w+)>\s+([^,}\n]+)', replace_custom_tag, content)

        # 处理其他常见的非标准YAML标签（不带尖括号的自定义标签）
        # 移除诸如 !custom, !type 等标签（保留标准的 !!tag 格式）
        content = re.sub(r'!(?!!)(?!\<)\w+\s+', '', content)

        return content

    @staticmethod
    def detect_format(content: str) -> str:
        """
        自动检测订阅格式

        Args:
            content: 订阅内容

        Returns:
            格式类型: clash, v2ray, singbox, shadowsocks等
        """
        content = content.strip()
        
        # 移除BOM标记
        if content.startswith('﻿'):
            content = content[1:].strip()

        # 检查YAML格式（Clash/Mihomo）
        if any(x in content for x in ["proxies:", "proxy-providers:", "groups:", "rules:"]):
            return "clash"

        # 检查JSON格式（SingBox）
        try:
            data = json.loads(content)
            if isinstance(data, dict) and ("outbounds" in data or "inbounds" in data):
                return "singbox"
        except json.JSONDecodeError:
            pass

        # 检查Base64编码的内容（V2Ray订阅）
        if all(c in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/=\n" for c in content[:200]):
            try:
                decoded = base64.b64decode(content).decode("utf-8")
                if any(x in decoded for x in ["vmess://", "vless://", "ss://", "trojan://"]):
                    return "v2ray"
            except Exception:
                pass

        # 检查原始链接格式（V2Ray/SS/Trojan）
        if any(x in content for x in ["vmess://", "vless://", "ss://", "trojan://"]):
            return "v2ray"

        return "unknown"

    @staticmethod
    def parse_clash(content: str) -> List[Dict[str, Any]]:
        """解析Clash YAML格式"""
        try:
            if yaml is None:
                logger.warning("PyYAML未安装，跳过YAML解析")
                return []

            # 清理YAML内容中的非标准标签
            content = SubscriptionParser._clean_yaml_content(content)

            data = yaml.safe_load(content)
            if not isinstance(data, dict):
                logger.warning(f"Clash配置不是字典格式: {type(data)}")
                return []

            proxies = data.get("proxies", [])
            if not isinstance(proxies, list):
                logger.warning(f"proxies字段不是列表: {type(proxies)}")
                return []

            result = []
            for proxy in proxies:
                if isinstance(proxy, dict) and "name" in proxy:
                    # 确保必要字段存在
                    server = proxy.get("server", "")
                    port = proxy.get("port", 0)

                    # 跳过无效的节点
                    if not server or not port:
                        logger.warning(f"跳过无效节点: {proxy.get('name', 'unknown')} - 缺少server或port")
                        continue

                    # 标准化Clash配置
                    node = {
                        "name": proxy.get("name", "").strip(),
                        "type": proxy.get("type", "").lower(),
                        "server": str(server).strip(),
                        "port": int(port),
                        "config": proxy,
                    }

                    # 验证基本信息
                    if node["name"] and node["type"] and node["server"]:
                        result.append(node)
                    else:
                        logger.warning(f"跳过不完整节点: {node}")

            logger.info(f"成功解析Clash配置: {len(result)}个节点")
            return result
        except yaml.YAMLError as e:
            logger.error(f"YAML解析错误: {e}")
            return []
        except Exception as e:
            logger.error(f"解析Clash配置失败: {e}")
            return []

    @staticmethod
    def parse_v2ray_link(link: str) -> Optional[Dict[str, Any]]:
        """
        解析单个V2Ray链接（vmess://、vless://、ss://、trojan://）

        Args:
            link: V2Ray格式链接

        Returns:
            节点信息字典或None
        """
        try:
            link = link.strip()

            if link.startswith("vmess://"):
                return SubscriptionParser._parse_vmess(link)
            elif link.startswith("vless://"):
                return SubscriptionParser._parse_vless(link)
            elif link.startswith("ss://"):
                return SubscriptionParser._parse_shadowsocks(link)
            elif link.startswith("trojan://"):
                return SubscriptionParser._parse_trojan(link)

            return None
        except Exception as e:
            logger.warning(f"解析V2Ray链接失败: {link}, 错误: {e}")
            return None

    @staticmethod
    def _parse_vmess(link: str) -> Optional[Dict[str, Any]]:
        """解析vmess://链接"""
        try:
            link = link.replace("vmess://", "")
            decoded = base64.b64decode(link).decode("utf-8")
            config = json.loads(decoded)

            return {
                "name": config.get("ps", f"{config.get('add', 'unknown')}:{config.get('port', 0)}"),
                "type": "vmess",
                "server": config.get("add", ""),
                "port": config.get("port", 0),
                "config": config,
            }
        except Exception as e:
            logger.warning(f"解析vmess链接失败: {e}")
            return None

    @staticmethod
    def _parse_vless(link: str) -> Optional[Dict[str, Any]]:
        """解析vless://链接"""
        try:
            link = link.replace("vless://", "")
            # vless://uuid@server:port?params#name

            # 提取节点名称
            if "#" in link:
                link, name = link.split("#", 1)
                name = unquote(name)
            else:
                name = None

            # 提取UUID和服务器信息
            if "@" in link:
                uuid_part, server_port = link.rsplit("@", 1)
            else:
                return None

            # 分离查询参数和服务器端口
            params = {}
            if "?" in server_port:
                server_port, query_string = server_port.split("?", 1)
                # 解析查询参数
                for param in query_string.split("&"):
                    if "=" in param:
                        key, value = param.split("=", 1)
                        params[key] = unquote(value)

            # 解析服务器和端口
            if ":" in server_port:
                server, port_str = server_port.rsplit(":", 1)
                try:
                    port = int(port_str)
                except ValueError:
                    logger.warning(f"vless端口转换失败: {port_str}")
                    return None
            else:
                return None

            # 构建配置对象
            config = {
                "uuid": uuid_part,
                "server": server,
                "port": port,
            }

            # 添加查询参数到配置
            if params.get("encryption"):
                config["encryption"] = params["encryption"]
            else:
                config["encryption"] = "none"

            if params.get("flow"):
                config["flow"] = params["flow"]

            if params.get("security"):
                config["tls"] = params["security"] == "tls"

            if params.get("type"):
                config["network"] = params["type"]

            if params.get("headerType"):
                config["headerType"] = params["headerType"]

            if params.get("host"):
                config["servername"] = params["host"]

            if params.get("path"):
                config["path"] = params["path"]

            # 处理 WebSocket 配置 - 如果有 path 或 host 参数，生成 ws-opts
            if params.get("type") == "ws" and (params.get("path") or params.get("host")):
                ws_opts = {}
                if params.get("path"):
                    ws_opts["path"] = params["path"]
                if params.get("host"):
                    ws_opts["headers"] = {"Host": params["host"]}
                if ws_opts:
                    config["ws-opts"] = ws_opts

            # Xray Reality参数
            if params.get("reality"):
                config["reality"] = params["reality"] == "1" or params["reality"] == "true"

            if params.get("pbk"):
                config["public-key"] = params["pbk"]

            if params.get("sid"):
                config["short-id"] = params["sid"]

            if params.get("spx"):
                config["grpc-service-name"] = params["spx"]

            # 证书验证
            if params.get("allowInsecure"):
                config["skip-cert-verify"] = params["allowInsecure"] == "1" or params["allowInsecure"] == "true"

            return {
                "name": name or f"{server}:{port}",
                "type": "vless",
                "server": server,
                "port": port,
                "config": config,
            }
        except Exception as e:
            logger.warning(f"解析vless链接失败: {e}")
            return None

    @staticmethod
    def _parse_shadowsocks(link: str) -> Optional[Dict[str, Any]]:
        """解析ss://链接"""
        try:
            link = link.replace("ss://", "")
            if "#" in link:
                link, name = link.split("#", 1)
                name = unquote(name)
            else:
                name = None

            # ss://method:password@server:port
            if "@" in link:
                auth_part, server_port = link.rsplit("@", 1)
                method, password = auth_part.split(":", 1)
            else:
                return None

            # 分离查询参数
            if "?" in server_port:
                server_port = server_port.split("?")[0]

            if ":" in server_port:
                server, port_str = server_port.rsplit(":", 1)
                try:
                    port = int(port_str)
                except ValueError:
                    logger.warning(f"trojan端口转换失败: {port_str}")
                    return None
            else:
                return None

            return {
                "name": name or f"{server}:{port}",
                "type": "ss",
                "server": server,
                "port": port,
                "config": {"method": method, "password": password, "server": server, "port": port},
            }
        except Exception as e:
            logger.warning(f"解析ss链接失败: {e}")
            return None

    @staticmethod
    def _parse_trojan(link: str) -> Optional[Dict[str, Any]]:
        """解析trojan://链接"""
        try:
            link = link.replace("trojan://", "")
            if "#" in link:
                link, name = link.split("#", 1)
                name = unquote(name)
            else:
                name = None

            # trojan://password@server:port
            if "@" in link:
                password, server_port = link.rsplit("@", 1)
            else:
                return None

            # 分离查询参数
            if "?" in server_port:
                server_port = server_port.split("?")[0]

            if ":" in server_port:
                server, port_str = server_port.rsplit(":", 1)
                try:
                    port = int(port_str)
                except ValueError:
                    logger.warning(f"trojan端口转换失败: {port_str}")
                    return None
            else:
                return None

            return {
                "name": name or f"{server}:{port}",
                "type": "trojan",
                "server": server,
                "port": port,
                "config": {"password": password, "server": server, "port": port},
            }
        except Exception as e:
            logger.warning(f"解析trojan链接失败: {e}")
            return None

    @staticmethod
    def parse_v2ray(content: str) -> List[Dict[str, Any]]:
        """
        解析V2Ray格式订阅（包括Base64编码和原始链接）

        Args:
            content: 订阅内容

        Returns:
            节点列表
        """
        result = []

        # 尝试解码Base64
        try:
            decoded = base64.b64decode(content).decode("utf-8")
            lines = decoded.strip().split("\n")
        except Exception:
            # 不是Base64，直接按行处理
            lines = content.strip().split("\n")

        for line in lines:
            line = line.strip()
            if not line:
                continue

            node = SubscriptionParser.parse_v2ray_link(line)
            if node:
                result.append(node)

        return result

    @staticmethod
    def parse_singbox(content: str) -> List[Dict[str, Any]]:
        """解析SingBox JSON格式"""
        try:
            data = json.loads(content)
            if not isinstance(data, dict):
                return []

            outbounds = data.get("outbounds", [])
            result = []

            for outbound in outbounds:
                if isinstance(outbound, dict) and outbound.get("type") not in ["direct", "block"]:
                    server = outbound.get("server", "")
                    port = outbound.get("server_port", 0)

                    node = {
                        "name": outbound.get("tag", f"{server}:{port}"),
                        "type": outbound.get("type", ""),
                        "server": server,
                        "port": port,
                        "config": outbound,
                    }
                    result.append(node)

            return result
        except Exception as e:
            logger.error(f"解析SingBox配置失败: {e}")
            return []

    @staticmethod
    def parse_nodes(content: str, format_type: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        统一解析接口

        Args:
            content: 订阅内容
            format_type: 格式类型（可选，会自动检测）

        Returns:
            标准化的节点列表
        """
        if not format_type:
            format_type = SubscriptionParser.detect_format(content)

        if format_type == "clash":
            return SubscriptionParser.parse_clash(content)
        elif format_type == "v2ray":
            return SubscriptionParser.parse_v2ray(content)
        elif format_type == "singbox":
            return SubscriptionParser.parse_singbox(content)
        else:
            logger.warning(f"未知的订阅格式: {format_type}")
            return []
