# Sub Manager One - 订阅聚合管理系统

一个功能强大的订阅聚合管理系统，支持将多种格式的订阅（Clash、V2Ray、SingBox等）聚合转换为统一的Clash配置。

## ✨ 主要功能

- 📦 **多订阅源管理**: 支持添加、编辑、删除多个订阅源
- 🔄 **多格式支持**:
  - Clash YAML
  - V2Ray (vmess, vless, ss, trojan)
  - SingBox JSON
  - Mihomo YAML
- 🔀 **智能聚合**: 将多个订阅源的节点合并为一个
- 🧹 **自动去重**: 基于服务器地址+端口自动去重
- ⚡ **Clash配置生成**: 生成标准的Clash YAML配置
- 🤖 **定时更新**: 自动定时更新所有订阅源
- 🌐 **Web管理界面**: 友好的Web管理界面
- 🚀 **高性能**: 采用异步架构，处理速度快

## 🛠️ 技术栈

- **后端框架**: FastAPI
- **数据库**: SQLite
- **异步任务**: APScheduler
- **HTTP客户端**: httpx
- **前端**: 原生 HTML + JavaScript + TailwindCSS

## 📋 项目结构

```
sub-manager-one/
├── app/                          # 应用核心
│   ├── models/                   # 数据模型
│   ├── schemas/                  # Pydantic验证模型
│   ├── api/                      # API路由
│   ├── services/                 # 业务逻辑
│   ├── database/                 # 数据库配置
│   └── main.py                   # FastAPI入口
├── templates/                    # HTML模板
├── static/                       # 静态资源
├── requirements.txt              # 依赖列表
├── .env                          # 环境变量
└── README.md                     # 项目文档
```

## 🚀 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 运行应用

```bash
python -m uvicorn app.main:app --reload
```

或者：

```bash
python app/main.py
```

### 3. 访问Web界面

打开浏览器访问: http://localhost:8000

## 📚 API文档

自动生成的API文档: http://localhost:8000/docs

### 核心接口

#### 订阅管理

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/subscriptions` | 获取所有订阅源 |
| POST | `/api/subscriptions` | 创建新订阅源 |
| GET | `/api/subscriptions/{id}` | 获取单个订阅源 |
| PUT | `/api/subscriptions/{id}` | 更新订阅源 |
| DELETE | `/api/subscriptions/{id}` | 删除订阅源 |
| POST | `/api/subscriptions/{id}/update` | 手动更新订阅源 |

#### 节点查询

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/nodes` | 获取所有节点 |
| GET | `/api/nodes/stats` | 获取节点统计信息 |

#### Clash生成

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/clash/config` | 生成Clash配置（YAML） |
| GET | `/api/clash/subscribe` | 获取订阅信息 |

## 🔧 配置

编辑 `.env` 文件来修改配置：

```env
# 应用设置
APP_NAME=Sub Manager One
DEBUG=True

# 数据库
DATABASE_URL=sqlite:///./data/subscriptions.db

# 服务器
HOST=0.0.0.0
PORT=8000

# 定时任务
UPDATE_INTERVAL_MINUTES=30          # 更新间隔（分钟）
REQUEST_TIMEOUT_SECONDS=10          # 请求超时（秒）
```

## 📖 使用示例

### 1. 通过Web界面添加订阅

1. 访问 http://localhost:8000
2. 点击"添加订阅"按钮
3. 填入订阅名称和URL
4. 保存

### 2. 手动更新订阅

在订阅列表中点击"更新"按钮，系统会立即获取并解析订阅内容。

### 3. 生成Clash配置

点击"生成配置"按钮，系统会生成包含所有启用订阅中节点的Clash配置。

### 4. 使用Clash订阅

复制生成的Clash配置，粘贴到Clash客户端中使用。

## 🔐 安全建议

- 部署到生产环境前，修改 `.env` 中的 `DEBUG=False`
- 建议在防火墙后使用，或配置认证
- 定期备份数据库文件 `data/subscriptions.db`

## 🐛 常见问题

### Q: 无法连接到某些订阅源？
A: 检查URL是否正确，网络连接是否正常。可在日志中查看详细错误信息。

### Q: 解析失败？
A: 系统会自动检测订阅格式，但对于不支持的格式会返回错误。确保订阅格式正确。

### Q: 如何自定义Clash配置？
A: 当前版本生成基础配置，可下载后手动编辑，后续版本会添加自定义选项。

## 📈 扩展计划

- [ ] 用户认证和多用户支持
- [ ] 订阅分组管理
- [ ] 节点测速和可用性检查
- [ ] 自定义Clash规则
- [ ] Docker支持
- [ ] 数据导入导出

## 📝 License

MIT License

## 🤝 贡献

欢迎提交 Issue 和 Pull Request！

## 📧 联系方式

如有问题或建议，请提交 Issue。

---

**祝你使用愉快！** 🎉
