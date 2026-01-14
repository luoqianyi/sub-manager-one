"""数据迁移工具 - 迁移到多租户架构"""
from sqlalchemy.orm import Session
from app.models import Tenant, Subscription, Node
from app.utils.tenant import TenantManager


def migrate_to_multitenancy(db: Session):
    """
    迁移现有数据到多租户架构

    将所有现有的订阅和节点数据绑定到管理员租户
    """
    print("开始数据迁移到多租户架构...")

    # 获取或创建管理员租户
    admin_tenant = TenantManager.get_or_create_default_tenant(db)
    print(f"✓ 使用租户: {admin_tenant.name} (ID: {admin_tenant.id})")

    # 统计需要迁移的数据
    subscriptions_without_tenant = db.query(Subscription).filter(
        Subscription.tenant_id == None
    ).all()

    nodes_without_subscription = db.query(Node).filter(
        ~Node.subscription_id.in_(
            db.query(Subscription.id).filter(Subscription.tenant_id != None)
        )
    ).all()

    print(f"发现 {len(subscriptions_without_tenant)} 个订阅需要迁移")
    print(f"发现 {len(nodes_without_subscription)} 个节点需要迁移")

    # 迁移订阅
    migrated_subscriptions = 0
    for subscription in subscriptions_without_tenant:
        subscription.tenant_id = admin_tenant.id
        migrated_subscriptions += 1

    # 确保所有节点都有关联的订阅
    # 节点会自动通过订阅关联到租户，不需要直接设置tenant_id

    db.commit()

    print(f"✓ 成功迁移 {migrated_subscriptions} 个订阅到管理员租户")
    print("✓ 数据迁移完成！")

    return {
        "migrated_subscriptions": migrated_subscriptions,
        "migrated_nodes": len(nodes_without_subscription),
        "tenant_id": admin_tenant.id
    }


def check_migration_status(db: Session):
    """检查迁移状态"""
    # 统计总数
    total_subscriptions = db.query(Subscription).count()
    total_nodes = db.query(Node).count()

    # 统计未迁移的
    subscriptions_without_tenant = db.query(Subscription).filter(
        Subscription.tenant_id == None
    ).count()

    nodes_without_subscription = db.query(Node).filter(
        ~Node.subscription_id.in_(
            db.query(Subscription.id).filter(Subscription.tenant_id != None)
        )
    ).count()

    # 统计租户
    tenants = db.query(Tenant).count()

    return {
        "total_subscriptions": total_subscriptions,
        "total_nodes": total_nodes,
        "subscriptions_without_tenant": subscriptions_without_tenant,
        "nodes_without_subscription": nodes_without_subscription,
        "tenants": tenants,
        "migration_needed": subscriptions_without_tenant > 0
    }


def create_additional_tenant(db: Session, name: str, identifier: str, description: str = ""):
    """创建新的租户"""
    # 检查是否已存在
    existing = db.query(Tenant).filter(
        Tenant.identifier == identifier
    ).first()

    if existing:
        print(f"租户 {identifier} 已存在")
        return existing

    tenant = Tenant(
        name=name,
        identifier=identifier,
        description=description or f"租户 {name}",
        is_active=True,
        is_admin=False
    )

    db.add(tenant)
    db.commit()
    db.refresh(tenant)

    print(f"✓ 已创建租户: {name} ({identifier})")
    return tenant