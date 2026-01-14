"""租户工具模块"""
from typing import Optional
from fastapi import Request, HTTPException, status
from sqlalchemy.orm import Session

from app.models import Tenant


class TenantManager:
    """租户管理器"""

    # 默认租户标识符（用于兼容现有系统）
    DEFAULT_TENANT_IDENTIFIER = "admin"

    @staticmethod
    def get_tenant_from_request(request: Request, db: Session) -> Optional[Tenant]:
        """
        从请求中获取租户

        优先级：
        1. X-Tenant-ID 请求头
        2. X-Tenant-Identifier 请求头
        3. URL参数 ?tenant=xxx
        4. 默认租户 (admin)
        """
        tenant_identifier = None

        # 1. 检查 X-Tenant-ID 请求头 (租户ID)
        tenant_id = request.headers.get("X-Tenant-ID")
        if tenant_id:
            try:
                tenant_id_int = int(tenant_id)
                return db.query(Tenant).filter(Tenant.id == tenant_id_int, Tenant.is_active).first()
            except ValueError:
                pass

        # 2. 检查 X-Tenant-Identifier 请求头 (租户标识符)
        tenant_identifier = request.headers.get("X-Tenant-Identifier")

        # 3. 检查 URL查询参数
        if not tenant_identifier:
            tenant_identifier = request.query_params.get("tenant")

        # 4. 使用默认租户
        if not tenant_identifier:
            tenant_identifier = TenantManager.DEFAULT_TENANT_IDENTIFIER

        # 查询租户
        tenant = db.query(Tenant).filter(
            Tenant.identifier == tenant_identifier,
            Tenant.is_active
        ).first()

        return tenant

    @staticmethod
    def get_tenant_by_identifier(identifier: str, db: Session) -> Optional[Tenant]:
        """根据标识符获取租户"""
        return db.query(Tenant).filter(
            Tenant.identifier == identifier,
            Tenant.is_active
        ).first()

    @staticmethod
    def get_or_create_default_tenant(db: Session) -> Tenant:
        """获取或创建默认租户"""
        tenant = db.query(Tenant).filter(
            Tenant.identifier == TenantManager.DEFAULT_TENANT_IDENTIFIER
        ).first()

        if not tenant:
            tenant = Tenant(
                name="默认租户",
                identifier=TenantManager.DEFAULT_TENANT_IDENTIFIER,
                description="系统默认租户，用于兼容现有数据",
                is_active=True,
                is_admin=True
            )
            db.add(tenant)
            db.commit()
            db.refresh(tenant)

        return tenant


def get_current_tenant(request: Request, db: Session = None):
    """
    FastAPI依赖注入函数

    使用方法:
    @router.get("/some-endpoint")
    async def some_endpoint(tenant: Tenant = Depends(get_current_tenant)):
        # tenant 已经是当前租户对象
        pass
    """
    if db is None:
        # 如果db未注入，尝试从request获取
        # 这种情况不应该发生，但为了安全起见
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="数据库会话未正确注入"
        )

    tenant = TenantManager.get_tenant_from_request(request, db)

    if not tenant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="租户不存在或已被禁用"
        )

    return tenant