# 多租户系统登录注册问题修复指南

## 问题总结

多租户系统中存在以下关键问题，导致登录、注册和老数据重新关联失败：

### 1. **依赖项导入问题** ❌ 已修复 ✅
- **文件**: `app/api/dependencies.py`
- **问题**: 使用 `datetime.utcnow()` 但未导入 `datetime` 模块
- **影响**: API 请求会在会话有效期检查时崩溃
- **修复**: 在文件头添加 `from datetime import datetime`

### 2. **用户和会话关系缺失** ❌ 已修复 ✅
- **文件**: `app/models/user.py`
- **问题**:
  - `UserSession` 没有外键约束
  - `User` 模型缺少反向关系
- **影响**:
  - 删除用户时会话无法级联删除
  - 数据库一致性问题
- **修复**:
  - 添加 `ForeignKey("users.id")` 约束到 `UserSession.user_id`
  - 在 `User` 中添加 `sessions = relationship("UserSession", back_populates="user", cascade="all, delete-orphan")`

### 3. **邮箱唯一性约束问题** ❌ 已修复 ✅
- **文件**: `app/models/user.py`
- **问题**: 邮箱列设置为 `unique=True, nullable=True` 导致多个 null 值冲突
- **影响**: 无邮箱的注册会失败
- **修复**: 将邮箱改为 `nullable=True`（不设置 unique），在应用层检查非空邮箱的唯一性

### 4. **数据迁移逻辑错误** ❌ 已修复 ✅
- **文件**: `app/database/base.py` 的 `init_db()` 函数
- **问题**:
  - 订阅过滤条件 `Subscription.user_id == None` 与租户迁移无关
  - 没有正确检查 `tenant_id` 列的存在
  - 订阅关联逻辑混乱
- **影响**: 旧租户数据无法正确迁移到用户
- **修复**:
  - 先检查是否存在 `tenant_id` 列
  - 按租户 ID 过滤旧订阅
  - 正确关联每个订阅到对应的用户
  - 处理未关联订阅的特殊情况

## 修复内容详解

### 修复后的数据迁移流程

```
启动应用
  ↓
init_db() 执行
  ├─ 创建所有表
  ├─ 创建/修复默认管理员
  ├─ 修复密码哈希格式
  └─ 执行数据迁移
      ├─ 检查是否有旧租户数据
      ├─ 检查数据库结构（tenant_id 列）
      └─ 为每个租户创建用户并迁移订阅
          ├─ 用户存在：复用已有用户
          └─ 用户不存在：创建新用户（临时密码）

          然后关联该租户的所有订阅：
          ├─ 如果有 tenant_id 列：按 tenant_id 过滤
          └─ 否则：找未关联的订阅
```

### 关键改进

1. **正确的外键关系**
   ```python
   # User 模型
   sessions = relationship("UserSession", back_populates="user", cascade="all, delete-orphan")

   # UserSession 模型
   user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
   user = relationship("User", back_populates="sessions")
   ```

2. **改进的迁移逻辑**
   - 检查 `tenant_id` 列是否存在
   - 为每个租户创建对应用户
   - 使用正确的过滤条件关联订阅
   - 处理重复关联的情况

3. **邮箱约束修复**
   - 邮箱字段改为 `nullable=True`（不强制 unique）
   - 应用层继续检查非空邮箱的唯一性
   - 允许多个用户没有邮箱

## 使用新增的工具脚本

### 1. 验证迁移结果

```bash
python verify_migration.py
```

这个脚本会检查：
- ✅ 数据库结构完整性
- ✅ 用户和会话数据
- ✅ 订阅与用户的关联
- ✅ 租户与用户的对应关系
- ✅ 密码哈希格式
- ✅ 外键完整性

**输出示例**：
```
====================================================
  多租户系统数据库验证报告
====================================================

============================================================
  1. 检查数据库结构
============================================================

数据库表列表: ['users', 'user_sessions', 'subscriptions', 'nodes', 'tenants']

表: users
  列: ['id', 'username', 'password_hash', 'email', 'is_active', 'is_admin', 'created_at', 'updated_at']

...

✅ 所有订阅都已关联到用户

按用户统计订阅:
  admin: 3 个订阅
    - Netflix (clash)
    - Disney+ (v2ray)
    - Spotify (singbox)
```

### 2. 重新迁移数据（如果有未完全迁移的情况）

```bash
python re_migrate_data.py
```

这个脚本会：
- 检查是否有旧的 `tenant_id` 列
- 为每个租户创建对应的用户
- 将该租户的所有订阅关联到用户
- 清理孤立的会话记录
- 验证迁移结果

**使用场景**：
- 数据库存在旧的 `tenant_id` 列
- 初始迁移不完全
- 需要重新同步租户和用户的对应关系

## 测试登录和注册流程

### 测试 1: 注册新用户

```bash
curl -X POST "http://localhost:8000/api/auth/register" \
  -H "Content-Type: application/json" \
  -d '{
    "username": "testuser",
    "email": "test@example.com",
    "password": "password123"
  }'
```

**预期结果**：
```json
{
  "id": 2,
  "username": "testuser",
  "email": "test@example.com",
  "is_active": true,
  "is_admin": false,
  "created_at": "2024-01-10T12:00:00"
}
```

### 测试 2: 用户登录

```bash
curl -X POST "http://localhost:8000/api/auth/login" \
  -H "Content-Type: application/json" \
  -d '{
    "username": "testuser",
    "password": "password123"
  }'
```

**预期结果**：
```json
{
  "access_token": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...",
  "refresh_token": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...",
  "token_type": "bearer",
  "expires_in": 86400
}
```

### 测试 3: 验证会话正确保存

```bash
# 登录后检查数据库中的会话记录
python -c "
from app.database import SessionLocal
from app.models import UserSession, User

db = SessionLocal()
user = db.query(User).filter(User.username == 'testuser').first()
sessions = db.query(UserSession).filter(UserSession.user_id == user.id).all()
print(f'用户 {user.username} 有 {len(sessions)} 个会话')
for s in sessions:
    print(f'  - Token有效: {s.is_active}, 过期: {s.expires_at}')
db.close()
"
```

### 测试 4: 检查订阅关联

```bash
python -c "
from app.database import SessionLocal
from app.models import User, Subscription

db = SessionLocal()
user = db.query(User).filter(User.username == 'admin').first()
subs = db.query(Subscription).filter(Subscription.user_id == user.id).all()
print(f'用户 {user.username} 关联了 {len(subs)} 个订阅:')
for sub in subs:
    print(f'  - {sub.name} ({sub.format_type})')
db.close()
"
```

## 数据迁移后的用户密码说明

### 从租户迁移的用户

- **默认密码格式**: `MD5(temp_{tenant_id}_{identifier})`的前10个字符
- **例**: 如果租户 ID=1, identifier='admin'，生成的密码可能是 'a1f2c3d4e5'

### 新用户

- **使用**: `bcrypt` 哈希存储

### 重置用户密码

如果忘记了临时密码：

```bash
python -c "
from app.database import SessionLocal
from app.models import User
import getpass

db = SessionLocal()
username = input('输入用户名: ')
user = db.query(User).filter(User.username == username).first()

if user:
    new_password = getpass.getpass('输入新密码: ')
    user.set_password(new_password)
    db.commit()
    print(f'✓ 用户 {username} 的密码已更新')
else:
    print(f'✗ 用户 {username} 不存在')

db.close()
"
```

## 故障排查

### 问题: 登录时 "用户名或密码错误"

**原因**:
1. 密码哈希格式无效（旧数据）
2. 用户 `is_active` 为 false
3. 密码确实错误

**解决**:
```bash
# 检查用户状态
python -c "
from app.database import SessionLocal
from app.models import User

db = SessionLocal()
user = db.query(User).filter(User.username == 'username').first()
if user:
    print(f'用户: {user.username}')
    print(f'活跃: {user.is_active}')
    print(f'密码哈希: {user.password_hash[:20]}...')
else:
    print('用户不存在')
db.close()
"

# 重置密码
python -c "
from app.database import SessionLocal
from app.models import User

db = SessionLocal()
user = db.query(User).filter(User.username == 'username').first()
if user:
    user.set_password('newpassword123')
    db.commit()
    print('密码已重置')
db.close()
"
```

### 问题: 注册时 "邮箱已被注册"

**原因**: 邮箱已被其他用户使用

**解决**: 使用不同的邮箱或留空邮箱字段

### 问题: 订阅显示不了

**原因**: 订阅未关联到用户（user_id 为 null）

**解决**:
```bash
# 运行重新迁移脚本
python re_migrate_data.py

# 或检查订阅状态
python verify_migration.py
```

## 总结

这次修复解决了多租户系统中的关键问题：

| 问题 | 影响 | 修复方式 | 状态 |
|------|------|---------|------|
| datetime 导入缺失 | API 崩溃 | 添加导入 | ✅ |
| 会话外键关系缺失 | 数据不一致 | 添加 ForeignKey 和 relationship | ✅ |
| 邮箱唯一性约束 | 注册失败 | 改为 nullable，应用层检查 | ✅ |
| 数据迁移逻辑错误 | 老数据丢失 | 重写迁移逻辑 | ✅ |

修复后，系统应该能正常处理：
- ✅ 新用户注册和登录
- ✅ 旧租户数据迁移到用户
- ✅ 订阅正确关联到用户
- ✅ 会话正确管理
- ✅ 数据一致性

如有问题，请使用提供的检查脚本诊断！
