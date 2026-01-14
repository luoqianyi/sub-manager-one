"""FastAPI主应用"""
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pathlib import Path

from app.config import settings
from app.database import init_db
from app.services.scheduler import start_scheduler, stop_scheduler
from app.api import subscriptions, nodes, clash, auth, subscribe

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时
    logger.info("应用启动中...")
    init_db()
    logger.info("数据库已初始化")

    start_scheduler()
    logger.info("定时任务已启动")

    yield

    # 关闭时
    logger.info("应用关闭中...")
    stop_scheduler()
    logger.info("应用已关闭")


# 创建FastAPI应用
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

# 挂载静态文件
static_dir = settings.BASE_DIR / "static"
templates_dir = settings.BASE_DIR / "templates"

if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")


# 注册API路由
app.include_router(auth.router)
app.include_router(subscriptions.router)
app.include_router(nodes.router)
app.include_router(clash.router)
app.include_router(subscribe.router)  # 基于令牌的订阅分享

# 尝试注册admin路由（如果存在）
try:
    from app.api.admin import router as admin_router
    app.include_router(admin_router)
    logger.info("Admin API路由已注册")
except ImportError:
    logger.warning("Admin API路由未找到，跳过注册")


def serve_template(template_name: str, default_msg: str):
    """通用模板服务函数"""
    template_path = templates_dir / template_name
    if template_path.exists():
        return FileResponse(template_path)
    return {"message": default_msg}


@app.get("/login")
async def login_page():
    """返回登录页面"""
    return serve_template("login.html", "登录页面未部署")


@app.get("/app")
async def app_page():
    """返回应用主页"""
    return serve_template("index.html", "应用主页未部署")


@app.get("/")
async def root():
    """根路由 - 重定向到应用主页"""
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url="/app")


@app.get("/admin")
async def admin_panel():
    """返回管理后台界面"""
    return serve_template("admin.html", "管理后台未部署")


@app.get("/health")
async def health():
    """健康检查"""
    return {"status": "healthy", "version": settings.APP_VERSION}


@app.get("/api/health")
async def api_health():
    """API健康检查"""
    return {"status": "healthy", "version": settings.APP_VERSION}


@app.get("/api/info")
async def info():
    """获取应用信息"""
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "debug": settings.DEBUG,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
    )
