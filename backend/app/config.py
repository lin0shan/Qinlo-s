"""全局配置模块

使用 pydantic-settings 管理配置，支持 .env 文件覆盖。
LOCAL_TOKEN 首次生成后持久化到文件，避免每次重启变化。
模块开关、行业字段映射、敏感字段白名单等通用框架配置项在此定义。
"""

import os
import secrets
import sys
import uuid
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR: Path = Path(__file__).resolve().parent.parent


def get_app_root() -> Path:
    """获取应用根目录，兼容 PyInstaller 打包"""
    if getattr(sys, 'frozen', False):
        # PyInstaller 打包后 exe 位于 app/ 子目录，应用根目录为其父目录
        return Path(sys.executable).parent.parent
    else:
        # 开发模式，backend/ 目录
        return BASE_DIR


APP_ROOT: Path = get_app_root()

# 行业预设模块组合（快捷配置）
INDUSTRY_PRESETS: dict[str, list[str]] = {
    "beauty": ["inventory", "kanban", "logger", "backup", "member"],
    "machining": ["inventory", "kanban", "logger", "backup", "quote", "contract"],
    "retail": ["inventory", "kanban", "logger", "backup", "member"],
}

# 物料编码大类前缀（固定枚举，不允许自由新增）
MATERIAL_CODE_PREFIXES: dict[str, str] = {
    "RM": "原材料",
    "ST": "标准件",
    "AU": "辅料",
    "SF": "半成品",
    "FG": "成品",
}

# 物料编码禁用的易混淆字符（大写字母+数字，去掉 O/0/I/1/L/S/5 中的易混项）
MATERIAL_CODE_FORBIDDEN_CHARS = set("O0IL1S5")

# 行业字段标签映射（material 表 industry_attr1/2 的显示名称）
INDUSTRY_FIELD_LABELS: dict[str, dict[str, str]] = {
    "beauty": {"attr1": "品牌", "attr2": "色号"},
    "machining": {"attr1": "材质", "attr2": "钢号"},
    "retail": {"attr1": "品牌", "attr2": "尺码"},
}


class Settings(BaseSettings):
    # 运行环境: dev | test | prod，用于隔离数据/日志/备份目录
    ENV_NAME: str = "dev"

    # 部署模式: local | cloud
    DEPLOY_MODE: str = "local"

    # 数据库路径（可通过 .env 覆盖，留空则使用默认路径）
    DB_PATH: str = ""

    # 云端认证
    ACCESS_KEY: str = ""

    # 本地令牌（空则自动生成并持久化，用于保护 LAN 内的写操作）
    LOCAL_TOKEN: str = ""

    # 图片
    IMAGE_MAX_WIDTH: int = 800
    IMAGE_QUALITY: int = 80

    # 服务
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # CORS 允许的来源（逗号分隔，开发模式用）
    CORS_ORIGINS: str = ""

    # 认证白名单路径（逗号分隔）
    AUTH_WHITELIST: str = "/api/v1/health,/api/v1/settings,/docs,/openapi.json,/uploads"

    # 启用模块（逗号分隔，核心模块必装）
    ENABLED_MODULES: str = "inventory,kanban,logger,backup"

    # 行业标识（beauty/machining/retail，影响字段标签映射）
    INDUSTRY: str = ""

    # 敏感字段白名单（逗号分隔，用于日志脱敏）
    SENSITIVE_FIELDS: str = "phone,contact,customer_phone,tax_no,invoice_tax_no,id_card,password,token,access_key,secret"

    # JWT 签名密钥：启动时由 _load_or_create_jwt_secret 从数据目录注入，不从环境变量读取
    JWT_SECRET_KEY: str = ""

    # 认证模式: optional（未登录只读）| mandatory（全部需登录）
    AUTH_MODE: str = "optional"

    # 备份保留份数
    BACKUP_RETENTION: int = 30

    # 备份加密密码（空则不加密）
    BACKUP_PASSWORD: str = ""

    # 默认工时费率（元/小时，可按工序类型差异化，Phase 3 扩展）
    HOURLY_RATE: float = 80.0

    @property
    def DATABASE_URL(self) -> str:
        if self.DB_PATH:
            db = self.DB_PATH
        else:
            db = (self.DATA_DIR / "qinlox.db").as_posix()
        return f"sqlite:///{db}"

    @property
    def DATA_DIR(self) -> Path:
        """按环境隔离的数据目录，prod 使用根目录 data/"""
        if self.ENV_NAME == "prod":
            return APP_ROOT / "data"
        return APP_ROOT / "data" / self.ENV_NAME

    @property
    def UPLOADS_DIR(self) -> Path:
        return self.DATA_DIR / "uploads"

    @property
    def LOGS_DIR(self) -> Path:
        return self.DATA_DIR / "logs"

    @property
    def BACKUP_DIR(self) -> Path:
        return self.DATA_DIR / "backups"

    @property
    def TOKEN_FILE(self) -> Path:
        """本地令牌持久化文件路径"""
        return self.DATA_DIR / ".local_token"

    @property
    def JWT_SECRET_FILE(self) -> Path:
        """JWT 签名密钥持久化文件路径（随数据目录与备份流转）"""
        return self.DATA_DIR / ".jwt_secret"

    @property
    def cors_origins_list(self) -> list[str]:
        """CORS 来源列表"""
        if self.CORS_ORIGINS:
            return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]
        return []

    @property
    def auth_whitelist_list(self) -> list[str]:
        """认证白名单路径列表"""
        return [p.strip() for p in self.AUTH_WHITELIST.split(",") if p.strip()]

    @property
    def enabled_modules_list(self) -> list[str]:
        """已启用模块列表"""
        return [m.strip() for m in self.ENABLED_MODULES.split(",") if m.strip()]

    @property
    def sensitive_fields_list(self) -> list[str]:
        """敏感字段列表（日志脱敏用）"""
        return [f.strip() for f in self.SENSITIVE_FIELDS.split(",") if f.strip()]

    @property
    def industry_field_labels(self) -> dict[str, str]:
        """当前行业的字段标签映射"""
        if self.INDUSTRY and self.INDUSTRY in INDUSTRY_FIELD_LABELS:
            return INDUSTRY_FIELD_LABELS[self.INDUSTRY]
        return {"attr1": "行业特征1", "attr2": "行业特征2"}

    model_config = SettingsConfigDict(
        env_file=f".env.{os.getenv('APP_ENV', 'dev')}" if os.getenv("APP_ENV") else ".env",
        extra="ignore",
    )


def _load_or_create_token() -> str:
    """加载或创建并持久化本地令牌

    首次启动时生成随机令牌并写入文件，
    后续启动从文件读取，保证 LAN 内令牌稳定。
    """
    token_file = Settings().TOKEN_FILE
    token_file.parent.mkdir(parents=True, exist_ok=True)

    if token_file.exists():
        token = token_file.read_text(encoding="utf-8").strip()
        if token:
            return token

    # 首次生成，持久化到文件
    token = uuid.uuid4().hex[:12]
    token_file.write_text(token, encoding="utf-8")
    return token


def _load_or_create_jwt_secret() -> str:
    """加载或生成并持久化 JWT 签名密钥

    首次启动时生成 32 字节强随机密钥（64 位十六进制）写入数据目录，
    后续启动从文件读取；备份打包该文件，恢复时同步还原，无需人工保管。
    """
    secret_file = settings.JWT_SECRET_FILE
    secret_file.parent.mkdir(parents=True, exist_ok=True)
    if not secret_file.exists():
        secret_file.write_text(secrets.token_hex(32), encoding="utf-8")
    return secret_file.read_text(encoding="utf-8").strip()


def _validate_settings(s: Settings):
    """启动时校验必填配置项

    云端模式 ACCESS_KEY 不能为空（消除 fallback 触发场景）。
    核心模块必须在 ENABLED_MODULES 中。
    """
    if s.DEPLOY_MODE == "cloud" and not s.ACCESS_KEY:
        raise ValueError("云端模式下 ACCESS_KEY 不能为空")

    core_modules = {"inventory", "kanban", "logger", "backup"}
    enabled = set(s.enabled_modules_list)
    missing_core = core_modules - enabled
    if missing_core:
        raise ValueError(f"核心模块未启用: {missing_core}")

    # 强制认证模式必须启用 auth 模块，否则中间件跳过校验导致认证形同虚设
    if s.AUTH_MODE == "mandatory" and "auth" not in enabled:
        raise ValueError("AUTH_MODE=mandatory 时必须在 ENABLED_MODULES 中启用 auth")


settings = Settings()


# 本地模式：LOCAL_TOKEN 为空时从持久化文件加载或生成
if settings.DEPLOY_MODE == "local" and not settings.LOCAL_TOKEN:
    settings.LOCAL_TOKEN = _load_or_create_token()

# JWT 密钥始终从数据目录持久化文件加载或生成，不受环境变量影响
settings.JWT_SECRET_KEY = _load_or_create_jwt_secret()

# 启动校验
_validate_settings(settings)
