"""Clash配置转换器 - 生成标准Clash YAML配置"""
import logging
from typing import List, Dict, Any

try:
    import yaml
except ImportError:
    yaml = None

logger = logging.getLogger(__name__)


class ClashConverter:
    """Clash配置转换器"""

    # 基础Clash配置模板
    BASE_CONFIG = {
        "mixed-port": 7890,
        "allow-lan": True,
        "bind-address": "*",
        "mode": "Rule",
        "log-level": "info",
        "ipv6": False,
        "external-controller": "127.0.0.1:9090",
    }

    @staticmethod
    def nodes_to_clash_config(
        nodes: List[Dict[str, Any]], proxy_groups: bool = True, rules: bool = True
    ) -> str:
        """
        将节点列表转换为Clash YAML配置

        Args:
            nodes: 节点列表
            proxy_groups: 是否生成代理组
            rules: 是否生成路由规则

        Returns:
            Clash YAML配置字符串
        """
        if yaml is None:
            logger.error("PyYAML未安装，无法生成Clash配置")
            return ""

        try:
            config = dict(ClashConverter.BASE_CONFIG)

            # 添加代理列表
            config["proxies"] = ClashConverter._normalize_proxies(nodes)

            # 生成代理组
            if proxy_groups and config["proxies"]:
                config["proxy-groups"] = ClashConverter._generate_proxy_groups(nodes)

            # 生成路由规则
            if rules:
                config["rules"] = ClashConverter._generate_rules()

            # 转换为YAML格式
            return yaml.dump(config, default_flow_style=False, allow_unicode=True, sort_keys=False)

        except Exception as e:
            logger.error(f"生成Clash配置失败: {e}")
            return ""

    @staticmethod
    def _to_bool(value: Any) -> bool:
        """
        将各种类型的值转换为布尔值

        Args:
            value: 输入值（可能是 bool, str, int 等）

        Returns:
            转换后的布尔值
        """
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.lower() in ("true", "1", "yes", "on")
        if isinstance(value, (int, float)):
            return bool(value)
        return False

    @staticmethod
    def _normalize_proxies(nodes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        标准化节点为Clash代理格式

        Args:
            nodes: 节点列表

        Returns:
            标准化的Clash代理列表
        """
        proxies = []

        for node in nodes:
            proxy = {"name": node.get("name", "Unknown")}

            node_type = node.get("type", "").lower()
            config = node.get("config", {})

            if node_type == "ss":
                # Shadowsocks
                proxy.update(
                    {
                        "type": "ss",
                        "server": node.get("server", ""),
                        "port": node.get("port", 0),
                        "cipher": config.get("method", config.get("cipher", "aes-256-gcm")),
                        "password": config.get("password", ""),
                        "udp": ClashConverter._to_bool(config.get("udp", True)),
                    }
                )

            elif node_type == "vmess":
                # VMess
                proxy.update(
                    {
                        "type": "vmess",
                        "server": node.get("server", ""),
                        "port": node.get("port", 0),
                        "uuid": config.get("id", config.get("uuid", "")),
                        "alterId": config.get("aid", config.get("alterId", config.get("alter_id", 0))),
                        "cipher": config.get("scy", config.get("cipher", config.get("security", "auto"))),
                    }
                )

                # 处理 TLS 配置（支持 sing-box 格式和标准格式）
                tls_config = config.get("tls")
                if isinstance(tls_config, dict):
                    # sing-box 格式
                    proxy["tls"] = ClashConverter._to_bool(tls_config.get("enabled", False))
                    if tls_config.get("server_name"):
                        proxy["servername"] = tls_config.get("server_name")
                    if "insecure" in tls_config:
                        proxy["skip-cert-verify"] = ClashConverter._to_bool(tls_config.get("insecure", False))
                    else:
                        proxy["skip-cert-verify"] = False
                else:
                    # 标准格式
                    proxy["tls"] = ClashConverter._to_bool(config.get("tls", False))
                    proxy["skip-cert-verify"] = ClashConverter._to_bool(config.get("skip-cert-verify", False))
                    if config.get("servername"):
                        proxy["servername"] = config.get("servername")
                    elif config.get("sni"):
                        proxy["servername"] = config.get("sni")

                proxy["udp"] = ClashConverter._to_bool(config.get("udp", True))

                # 处理 transport 配置（sing-box 格式）
                transport = config.get("transport")
                if isinstance(transport, dict):
                    transport_type = transport.get("type", "tcp")
                    proxy["network"] = transport_type

                    if transport_type == "ws":
                        ws_opts = {}
                        if transport.get("path"):
                            ws_opts["path"] = transport.get("path")
                        headers = transport.get("headers", {})
                        if headers:
                            ws_headers = {}
                            for key, value in headers.items():
                                if isinstance(value, list) and value:
                                    ws_headers[key] = value[0]
                                else:
                                    ws_headers[key] = str(value)
                            if ws_headers:
                                ws_opts["headers"] = ws_headers
                        if ws_opts:
                            proxy["ws-opts"] = ws_opts

                    elif transport_type == "grpc":
                        grpc_opts = {}
                        if transport.get("service_name"):
                            grpc_opts["grpc-service-name"] = transport.get("service_name")
                        if grpc_opts:
                            proxy["grpc-opts"] = grpc_opts

                else:
                    # 标准格式的传输层配置
                    network = config.get("network") or config.get("net")
                    if network:
                        proxy["network"] = network

                    header_type = config.get("headerType") or config.get("type")
                    if header_type and header_type != "none":
                        proxy["header-type"] = header_type

                    if config.get("path"):
                        proxy["path"] = config.get("path")
                    if config.get("host"):
                        proxy["host"] = config.get("host")

                    if config.get("ws-opts"):
                        proxy["ws-opts"] = config.get("ws-opts")
                    elif network == "ws" and (config.get("path") or config.get("host")):
                        ws_opts = {}
                        if config.get("path"):
                            ws_opts["path"] = config.get("path")
                        if config.get("host"):
                            ws_opts["headers"] = {"Host": config.get("host")}
                        proxy["ws-opts"] = ws_opts

                    if config.get("grpc-opts"):
                        proxy["grpc-opts"] = config.get("grpc-opts")
                    elif network == "grpc" and config.get("path"):
                        proxy["grpc-opts"] = {"grpc-service-name": config.get("path")}

            elif node_type == "vless":
                # VLESS
                # 基础配置
                proxy.update(
                    {
                        "type": "vless",
                        "server": node.get("server", ""),
                        "port": node.get("port", 0),
                        "uuid": config.get("uuid", config.get("id", "")),
                    }
                )

                # 处理 TLS 配置（支持 sing-box 格式和标准格式）
                tls_config = config.get("tls")
                if isinstance(tls_config, dict):
                    # sing-box 格式: tls 是对象
                    proxy["tls"] = ClashConverter._to_bool(tls_config.get("enabled", False))
                    if tls_config.get("server_name"):
                        proxy["servername"] = tls_config.get("server_name")
                    # sing-box 的 insecure 字段
                    if "insecure" in tls_config:
                        proxy["skip-cert-verify"] = ClashConverter._to_bool(tls_config.get("insecure", False))
                    else:
                        proxy["skip-cert-verify"] = False
                else:
                    # 标准格式: tls 是布尔值
                    proxy["tls"] = ClashConverter._to_bool(config.get("tls", False))
                    proxy["skip-cert-verify"] = ClashConverter._to_bool(config.get("skip-cert-verify", False))
                    if config.get("servername"):
                        proxy["servername"] = config.get("servername")
                    elif config.get("sni"):
                        proxy["servername"] = config.get("sni")

                # 加密方式
                proxy["encryption"] = config.get("encryption", "none")
                proxy["udp"] = ClashConverter._to_bool(config.get("udp", True))

                # 处理 transport 配置（sing-box 格式）
                transport = config.get("transport")
                if isinstance(transport, dict):
                    # sing-box 的 transport 对象
                    transport_type = transport.get("type", "tcp")
                    proxy["network"] = transport_type

                    if transport_type == "ws":
                        # WebSocket 配置
                        ws_opts = {}
                        if transport.get("path"):
                            ws_opts["path"] = transport.get("path")

                        # 处理 headers
                        headers = transport.get("headers", {})
                        if headers:
                            ws_headers = {}
                            for key, value in headers.items():
                                # sing-box 的 headers 值可能是数组
                                if isinstance(value, list) and value:
                                    ws_headers[key] = value[0]
                                else:
                                    ws_headers[key] = str(value)
                            if ws_headers:
                                ws_opts["headers"] = ws_headers

                        if ws_opts:
                            proxy["ws-opts"] = ws_opts

                    elif transport_type == "grpc":
                        # gRPC 配置
                        grpc_opts = {}
                        if transport.get("service_name"):
                            grpc_opts["grpc-service-name"] = transport.get("service_name")
                        if grpc_opts:
                            proxy["grpc-opts"] = grpc_opts

                    elif transport_type == "http":
                        # HTTP 配置
                        if transport.get("path"):
                            proxy["path"] = transport.get("path")
                        if transport.get("host"):
                            hosts = transport.get("host")
                            if isinstance(hosts, list) and hosts:
                                proxy["host"] = hosts[0]
                            else:
                                proxy["host"] = str(hosts)

                else:
                    # 标准格式的传输层配置
                    if config.get("flow"):
                        proxy["flow"] = config.get("flow")

                    # 获取 network 类型
                    network = config.get("network")
                    if network:
                        proxy["network"] = network

                    # 处理 WebSocket 配置 - 优先使用 ws-opts
                    if config.get("ws-opts"):
                        proxy["ws-opts"] = config.get("ws-opts")
                        if not network:
                            proxy["network"] = "ws"
                    elif network == "ws" or (not network and config.get("path")):
                        # 从 path/host 自动生成 ws-opts
                        ws_opts = {}
                        if config.get("path"):
                            ws_opts["path"] = config.get("path")

                        # 构建 headers
                        ws_headers = {}
                        if config.get("host"):
                            ws_headers["Host"] = config.get("host")
                        if config.get("servername") and not ws_headers.get("Host"):
                            ws_headers["Host"] = config.get("servername")

                        if ws_headers:
                            ws_opts["headers"] = ws_headers

                        # 只有当有 path 或 headers 时才添加 ws-opts
                        if ws_opts:
                            proxy["ws-opts"] = ws_opts
                            # 如果生成了 ws-opts，确保设置 network
                            if not network:
                                proxy["network"] = "ws"

                    # 处理 gRPC 配置
                    elif network == "grpc":
                        if config.get("grpc-opts"):
                            proxy["grpc-opts"] = config.get("grpc-opts")
                        elif config.get("grpc-service-name"):
                            proxy["grpc-opts"] = {"grpc-service-name": config.get("grpc-service-name")}
                        elif config.get("path"):
                            # path 也可能是 grpc service name
                            proxy["grpc-opts"] = {"grpc-service-name": config.get("path")}

                    # 其他传输类型
                    else:
                        if config.get("headerType"):
                            proxy["header-type"] = config.get("headerType")
                        # 对于非 ws/grpc，保留 path 和 host
                        if config.get("path") and network not in ["ws", "grpc"]:
                            proxy["path"] = config.get("path")
                        if config.get("host") and network not in ["ws", "grpc"]:
                            proxy["host"] = config.get("host")

                    # Xray/VLESS特定参数
                    if config.get("reality"):
                        proxy["reality-opts"] = {}
                        if config.get("public-key"):
                            proxy["reality-opts"]["public-key"] = config.get("public-key")
                        if config.get("short-id"):
                            proxy["reality-opts"]["short-id"] = config.get("short-id")

            elif node_type == "trojan":
                # Trojan
                proxy.update(
                    {
                        "type": "trojan",
                        "server": node.get("server", ""),
                        "port": node.get("port", 0),
                        "password": config.get("password", ""),
                    }
                )

                # 处理 TLS 配置（支持 sing-box 格式和标准格式）
                tls_config = config.get("tls")
                if isinstance(tls_config, dict):
                    # sing-box 格式
                    proxy["tls"] = ClashConverter._to_bool(tls_config.get("enabled", True))
                    if tls_config.get("server_name"):
                        proxy["servername"] = tls_config.get("server_name")
                    if "insecure" in tls_config:
                        proxy["skip-cert-verify"] = ClashConverter._to_bool(tls_config.get("insecure", False))
                    else:
                        proxy["skip-cert-verify"] = False
                else:
                    # 标准格式
                    proxy["tls"] = ClashConverter._to_bool(config.get("tls", True))
                    proxy["skip-cert-verify"] = ClashConverter._to_bool(config.get("skip-cert-verify", False))
                    if config.get("sni"):
                        proxy["sni"] = config.get("sni")
                    if config.get("servername"):
                        proxy["servername"] = config.get("servername")

                proxy["udp"] = ClashConverter._to_bool(config.get("udp", True))

                # 处理 transport 配置（sing-box 格式）
                transport = config.get("transport")
                if isinstance(transport, dict):
                    transport_type = transport.get("type", "tcp")
                    if transport_type != "tcp":
                        proxy["network"] = transport_type

                    if transport_type == "ws":
                        ws_opts = {}
                        if transport.get("path"):
                            ws_opts["path"] = transport.get("path")
                        headers = transport.get("headers", {})
                        if headers:
                            ws_headers = {}
                            for key, value in headers.items():
                                if isinstance(value, list) and value:
                                    ws_headers[key] = value[0]
                                else:
                                    ws_headers[key] = str(value)
                            if ws_headers:
                                ws_opts["headers"] = ws_headers
                        if ws_opts:
                            proxy["ws-opts"] = ws_opts

                    elif transport_type == "grpc":
                        grpc_opts = {}
                        if transport.get("service_name"):
                            grpc_opts["grpc-service-name"] = transport.get("service_name")
                        if grpc_opts:
                            proxy["grpc-opts"] = grpc_opts

                else:
                    # 标准格式的传输层配置
                    if config.get("network"):
                        proxy["network"] = config.get("network")
                    if config.get("path"):
                        proxy["path"] = config.get("path")
                    if config.get("host"):
                        proxy["host"] = config.get("host")
                    if config.get("headerType"):
                        proxy["header-type"] = config.get("headerType")
                    if config.get("ws-opts"):
                        proxy["ws-opts"] = config.get("ws-opts")
                    if config.get("grpc-opts"):
                        proxy["grpc-opts"] = config.get("grpc-opts")
                    # Trojan-Go特定参数
                    if config.get("flow"):
                        proxy["flow"] = config.get("flow")

            elif node_type == "http":
                # HTTP
                proxy.update(
                    {
                        "type": "http",
                        "server": node.get("server", ""),
                        "port": node.get("port", 0),
                        "username": config.get("username", ""),
                        "password": config.get("password", ""),
                    }
                )

            else:
                # 其他类型，直接使用配置
                proxy.update(
                    {
                        "type": node_type,
                        "server": node.get("server", ""),
                        "port": node.get("port", 0),
                    }
                )
                proxy.update({k: v for k, v in config.items() if k not in ["server", "port"]})

            if proxy.get("server"):
                proxies.append(proxy)

        return proxies

    @staticmethod
    def _generate_proxy_groups(nodes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        生成Clash代理组

        Args:
            nodes: 节点列表

        Returns:
            代理组列表
        """
        if not nodes:
            return []

        proxy_names = [node.get("name", f"Node{i}") for i, node in enumerate(nodes)]

        groups = [
            {
                "name": "🚀 自动选择",
                "type": "url-test",
                "proxies": proxy_names,
                "url": "http://www.gstatic.com/generate_204",
                "interval": 300,
            },
            {
                "name": "🔖 手动选择",
                "type": "select",
                "proxies": ["🚀 自动选择"] + proxy_names,
            },
            {
                "name": "🌍 国外流量",
                "type": "select",
                "proxies": ["🚀 自动选择", "🔖 手动选择"] + proxy_names,
            },
            {
                "name": "🎯 直连",
                "type": "select",
                "proxies": ["DIRECT"],
            },
        ]

        return groups

    @staticmethod
    def _generate_rules() -> List[str]:
        """
        生成基础路由规则

        Returns:
            规则列表
        """
        return [
            "DOMAIN-SUFFIX,localhost,🎯 直连",
            "DOMAIN-SUFFIX,local,🎯 直连",
            "IP-CIDR,192.168.0.0/16,🎯 直连",
            "IP-CIDR,10.0.0.0/8,🎯 直连",
            "IP-CIDR,172.16.0.0/12,🎯 直连",
            "DOMAIN-KEYWORD,baidu,🎯 直连",
            "DOMAIN-KEYWORD,qq,🎯 直连",
            "GEOIP,CN,🎯 直连",
            "MATCH,🌍 国外流量",
        ]

    @staticmethod
    def generate_subscribe_url(base_url: str, config_path: str = "/api/clash/config") -> str:
        """
        生成订阅URL

        Args:
            base_url: 服务器基础URL
            config_path: 配置路径

        Returns:
            完整的订阅URL
        """
        if not base_url.startswith("http"):
            base_url = f"http://{base_url}"

        return f"{base_url}{config_path}"
