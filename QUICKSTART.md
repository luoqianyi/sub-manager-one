# 快速开始指南

## 安装与运行

### 1️⃣ 安装依赖

```bash
pip install -r requirements.txt
```

### 2️⃣ 启动应用

**方式1：使用run.py脚本**
```bash
python run.py
```

**方式2：使用uvicorn命令**
```bash
python -m uvicorn app.main:app --reload
```

### 3️⃣ 访问Web界面

打开浏览器访问：http://localhost:8000

## 使用步骤

### 步骤1：添加订阅源

1. 进入Web管理界面
2. 点击"+ 添加订阅"按钮
3. 输入订阅名称（例如：美国节点）
4. 输入订阅URL
5. 勾选"启用此订阅"
6. 点击"保存"

### 步骤2：更新订阅

在订阅列表中点击"更新"按钮，系统会立即获取并解析订阅内容。

### 步骤3：生成Clash配置

在右侧统计面板中：
1. 点击"生成配置"按钮
2. 等待配置生成完成
3. 点击"复制配置"复制到剪贴板
4. 粘贴到Clash客户端中使用

## 支持的订阅格式

✅ **Clash YAML** - 标准Clash配置格式
✅ **V2Ray** - vmess://, vless://, ss://, trojan://链接
✅ **SingBox** - JSON配置格式
✅ **Mihomo** - Mihomo YAML格式
✅ **Base64编码** - 常见的订阅编码方式

## API快速参考

### 健康检查
```bash
curl http://localhost:8000/health
```

### 获取所有订阅
```bash
curl http://localhost:8000/api/subscriptions
```

### 创建订阅
```bash
curl -X POST http://localhost:8000/api/subscriptions \
  -H "Content-Type: application/json" \
  -d '{
    "name": "我的订阅",
    "url": "https://example.com/sub",
    "enabled": true
  }'
```

### 生成Clash配置
```bash
curl http://localhost:8000/api/clash/config
```

### 获取统计信息
```bash
curl http://localhost:8000/api/nodes/stats
```

## 自动更新

系统默认每30分钟自动更新一次所有启用的订阅源。

可以在 `.env` 文件中修改：
```env
UPDATE_INTERVAL_MINUTES=30
```

## 数据存储

所有数据存储在 `data/subscriptions.db` SQLite数据库中。

## 日志查看

应用启动时会输出详细的日志信息，包括：
- 数据库初始化
- 定时任务启动
- 订阅更新状态
- 错误信息

## 常见问题排查

### Q: 提示"无法获取订阅内容"
A:
1. 检查URL是否正确
2. 检查网络连接
3. 某些订阅源可能需要科学上网

### Q: 订阅解析失败
A:
1. 确保订阅格式正确
2. 检查订阅内容是否为有效的配置文件
3. 查看应用日志获取详细错误信息

### Q: 数据库被锁定
A:
1. 关闭正在运行的应用
2. 删除 `data/subscriptions.db` 文件
3. 重新启动应用（会自动创建新的数据库）

## 高级配置

### 修改服务器地址和端口

编辑 `.env` 文件：
```env
HOST=127.0.0.1
PORT=8888
```

### 修改请求超时时间

```env
REQUEST_TIMEOUT_SECONDS=15
```

### 关闭调试模式（生产环境）

```env
DEBUG=False
```

## 性能建议

- 单个订阅解析时间 < 1秒
- 10个订阅聚合时间 < 5秒
- 1000个节点去重时间 < 500ms

## 安全建议

⚠️ **重要提示**：
- 不要在生产环境暴露此服务的API
- 建议在防火墙后使用
- 定期备份 `data/subscriptions.db` 文件
- 修改 `.env` 中的 `DEBUG=False` 后再部署

## 获取帮助

- 查看API文档：http://localhost:8000/docs
- 查看项目README：https://github.com/xxx/sub-manager-one
- 提交Issue：https://github.com/xxx/sub-manager-one/issues

祝你使用愉快！🎉
