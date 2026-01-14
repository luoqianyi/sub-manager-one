"""定时任务调度器"""
import asyncio
import logging
from datetime import datetime
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from app.config import settings
from app.database import SessionLocal
from app.models import Subscription, Node
from app.services import SubscriptionFetcher, SubscriptionParser

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()


async def update_all_subscriptions():
    """更新所有启用的订阅源"""
    logger.info("开始更新所有订阅...")

    db = SessionLocal()
    try:
        # 获取所有启用的订阅
        subscriptions = db.query(Subscription).filter(Subscription.enabled).all()

        if not subscriptions:
            logger.info("没有启用的订阅源")
            return

        # 并发获取所有订阅
        fetcher = SubscriptionFetcher()
        urls = {sub.id: sub.url for sub in subscriptions}
        contents = await fetcher.fetch_all(urls)

        # 处理每个订阅
        for subscription in subscriptions:
            if subscription.id not in contents:
                logger.warning(f"无法获取订阅: {subscription.name}")
                continue

            content = contents[subscription.id]

            try:
                # 解析节点
                nodes = SubscriptionParser.parse_nodes(content)
                if not nodes:
                    logger.warning(f"无法解析订阅: {subscription.name}")
                    continue


                # 清除旧节点
                db.query(Node).filter(Node.subscription_id == subscription.id).delete()

                # 保存新节点
                for node in nodes:
                    db_node = Node(
                        subscription_id=subscription.id,
                        name=node.get("name", "Unknown"),
                        type=node.get("type", "unknown"),
                        server=node.get("server", ""),
                        port=node.get("port", 0),
                        config=node.get("config"),
                    )
                    db.add(db_node)

                # 更新订阅信息
                subscription.node_count = len(nodes)
                subscription.last_updated = datetime.utcnow()

                logger.info(f"更新订阅成功: {subscription.name} ({len(nodes)} 个节点)")

            except Exception as e:
                logger.error(f"更新订阅失败: {subscription.name}, 错误: {e}")
                continue

        db.commit()
        logger.info("订阅更新完成")

    except Exception as e:
        logger.error(f"更新订阅发生错误: {e}")
        db.rollback()
    finally:
        db.close()


def start_scheduler():
    """启动定时任务调度器"""
    if scheduler.running:
        logger.warning("调度器已在运行")
        return

    # 添加定时任务
    interval = settings.UPDATE_INTERVAL_MINUTES
    scheduler.add_job(
        update_all_subscriptions,
        "interval",
        minutes=interval,
        id="update_subscriptions",
        name="定时更新订阅",
    )

    # 立即执行一次（可选）
    # asyncio.create_task(update_all_subscriptions())

    scheduler.start()
    logger.info(f"定时任务已启动，更新间隔: {interval} 分钟")


def stop_scheduler():
    """停止定时任务调度器"""
    if scheduler.running:
        scheduler.shutdown()
        logger.info("定时任务已停止")
