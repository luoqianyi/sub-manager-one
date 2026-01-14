"""数据库基础配置"""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from app.config import settings

# 创建数据库引擎
engine = create_engine(
    settings.DATABASE_URL,
    connect_args={"check_same_thread": False} if "sqlite" in settings.DATABASE_URL else {},
)

# 创建会话工厂
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# 创建基类
Base = declarative_base()


def get_db():
    """获取数据库会话"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """初始化数据库"""
    from app.models import User, Subscription, Node, Tenant

    # 创建所有表
    Base.metadata.create_all(bind=engine)

    # 初始化默认管理员用户
    db = SessionLocal()
    try:
        # 检查是否已存在管理员用户
        existing_admin = db.query(User).filter(
            User.username == "admin"
        ).first()

        # 修复密码格式无效的用户 - 直接重置为新密码
        try:
            from passlib.handlers.pbkdf2 import pbkdf2_sha256

            all_users = db.query(User).all()
            password_reset_count = 0

            for user in all_users:
                if user.password_hash:
                    # 检查是否是有效的 bcrypt/pbkdf2 格式
                    if not (user.password_hash.startswith('$2') or user.password_hash.startswith('$pbkdf2')):
                        # 不是有效的格式，直接重置密码
                        print(f"[WARN] 用户 '{user.username}' 的密码格式无效，重置为默认密码")
                        try:
                            # 使用 pbkdf2_sha256 直接生成哈希（避免 bcrypt 兼容性问题）
                            user.password_hash = pbkdf2_sha256.hash("123456")
                            password_reset_count += 1
                        except Exception as e:
                            print(f"[WARN] 密码重置失败: {str(e)}")

            if password_reset_count > 0:
                db.commit()
                print(f"[OK] 已修复 {password_reset_count} 个用户的密码")
        except Exception as e:
            print(f"[WARN] 密码修复过程出错: {str(e)}")

        if not existing_admin:
            # 创建管理员用户
            from passlib.handlers.pbkdf2 import pbkdf2_sha256
            from app.utils.auth import generate_subscription_token

            admin_user = User(
                username="admin",
                email="admin@example.com",
                is_active=True,
                is_admin=True,
                subscription_token=generate_subscription_token()
            )
            # 使用 pbkdf2_sha256 直接生成密码哈希（避免 bcrypt 兼容性问题）
            admin_user.password_hash = pbkdf2_sha256.hash("admin123")
            db.add(admin_user)
            db.commit()
            print("[OK] 已创建管理员用户 (用户名: admin, 密码: admin123)")
            print("[WARN] 请首次登录后立即修改密码！")
        else:
            print("[OK] 管理员用户已存在")
            # 确保现有的 admin 用户有 subscription_token
            if not existing_admin.subscription_token:
                from app.utils.auth import generate_subscription_token
                existing_admin.subscription_token = generate_subscription_token()
                db.commit()
                print("[OK] 已为 admin 用户生成订阅令牌")

        # ===== 数据迁移：将旧租户数据转换为用户数据 =====
        print("[INFO] 开始检查是否需要数据迁移...")

        # 检查是否有旧的租户数据
        tenants = db.query(Tenant).all()
        old_tenant_count = len(tenants)

        # 检查数据库结构中是否存在 tenant_id 列（旧结构的指示符）
        has_tenant_id_column = False
        try:
            from sqlalchemy import inspect
            inspector = inspect(db.bind)
            sub_columns = [c['name'] for c in inspector.get_columns('subscriptions')]
            has_tenant_id_column = 'tenant_id' in sub_columns
        except Exception as e:
            print(f"[WARN] 检查数据库结构失败: {str(e)}")

        if old_tenant_count > 0 or has_tenant_id_column:
            print(f"[INFO] 检测到需要数据迁移，开始自动迁移...")
            print(f"  - 旧租户数量: {old_tenant_count}")
            print(f"  - 数据库存在租户ID列: {has_tenant_id_column}")

            # 自动执行迁移
            import hashlib
            migrated_count = 0
            migrated_subscriptions = 0

            for tenant in tenants:
                print(f"\n  处理租户: {tenant.name} (ID: {tenant.id}, 标识符: {tenant.identifier})")

                # 检查是否已存在同名用户
                existing_user = db.query(User).filter(User.username == tenant.identifier).first()
                if existing_user:
                    # 用户已存在
                    user = existing_user
                    print(f"    - 用户 '{tenant.identifier}' 已存在 (ID: {user.id})")
                else:
                    # 创建新用户
                    from passlib.handlers.pbkdf2 import pbkdf2_sha256
                    from app.utils.auth import generate_subscription_token

                    user = User(
                        username=tenant.identifier,
                        email=f"{tenant.identifier}@migrated.local",
                        is_active=tenant.is_active,
                        is_admin=tenant.is_admin,
                        subscription_token=generate_subscription_token()
                    )
                    # 生成临时密码
                    temp_password = hashlib.md5(f"temp_{tenant.id}_{tenant.identifier}".encode()).hexdigest()[:10]
                    # 使用 pbkdf2_sha256 直接生成哈希
                    user.password_hash = pbkdf2_sha256.hash(temp_password)
                    db.add(user)
                    db.flush()  # 获取生成的 ID
                    print(f"    - 创建新用户 '{user.username}' (密码: {temp_password})")

                # 迁移该租户的所有订阅
                if has_tenant_id_column:
                    # 旧结构：使用 tenant_id 进行过滤
                    try:
                        subscriptions = db.query(Subscription).filter(
                            Subscription.tenant_id == tenant.id
                        ).all()
                    except Exception:
                        # 如果查询失败，尝试找未关联的订阅
                        subscriptions = db.query(Subscription).filter(
                            Subscription.user_id == None
                        ).all()
                else:
                    # 新结构：找未关联用户的订阅
                    subscriptions = db.query(Subscription).filter(
                        Subscription.user_id == None
                    ).all()

                # 关联订阅到用户
                for sub in subscriptions:
                    if sub.user_id != user.id:  # 避免重复关联
                        sub.user_id = user.id
                        migrated_subscriptions += 1

                if subscriptions:
                    print(f"    - 迁移了 {len(subscriptions)} 个订阅到用户")
                    migrated_count += 1

            db.commit()
            print(f"\n[OK] 数据迁移完成！")
            print(f"    - 处理租户数: {migrated_count}")
            print(f"    - 迁移订阅数: {migrated_subscriptions}")
        else:
            print("[OK] 未发现需要迁移的旧数据")

        # ===== 为所有没有 subscription_token 的用户生成 token =====
        print("[INFO] 检查是否有用户缺少订阅令牌...")
        from app.utils.auth import generate_subscription_token

        users_without_token = db.query(User).filter(User.subscription_token == None).all()
        if users_without_token:
            print(f"[INFO] 发现 {len(users_without_token)} 个用户缺少订阅令牌，正在生成...")
            for user in users_without_token:
                user.subscription_token = generate_subscription_token()
                print(f"  - 为用户 '{user.username}' 生成了订阅令牌")
            db.commit()
            print(f"[OK] 已为所有用户生成订阅令牌")

    finally:
        db.close()
