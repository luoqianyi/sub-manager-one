"""订阅获取器 - 异步获取订阅内容"""
import httpx
import logging
from typing import Optional, Tuple, Dict
from app.config import settings

logger = logging.getLogger(__name__)


class SubscriptionFetcher:
    """订阅获取器"""

    def __init__(self, timeout: int = settings.REQUEST_TIMEOUT_SECONDS):
        self.timeout = timeout

    async def fetch(self, url: str) -> Tuple[Optional[str], Optional[Dict]]:
        """
        异步获取单个订阅内容及响应头

        Args:
            url: 订阅URL

        Returns:
            (订阅内容, 响应头) 或 (None, None)
        """
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(
                    url,
                    headers={
                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
                    },
                )
                response.raise_for_status()
                # 返回内容和响应头
                headers = dict(response.headers)
                logger.info(f"成功获取订阅: {url}, 响应头: {list(headers.keys())}")
                return response.text, headers
        except httpx.TimeoutException:
            logger.error(f"获取订阅超时: {url}")
            return None, None
        except httpx.HTTPError as e:
            logger.error(f"获取订阅失败 {url}: {e}")
            return None, None
        except Exception as e:
            logger.error(f"获取订阅发生异常 {url}: {e}")
            return None, None

    async def fetch_all(self, urls: dict) -> dict:
        """
        批量异步获取订阅内容

        Args:
            urls: {subscription_id: url} 字典

        Returns:
            {subscription_id: content} 字典
        """
        results = {}
        for sub_id, url in urls.items():
            content, headers = await self.fetch(url)
            if content:
                results[sub_id] = content
        return results
