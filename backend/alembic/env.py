import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# 导入所有模块模型，确保 Alembic 能发现所有表
from app.config import settings
from app.core.ai_data.models import *  # noqa
from app.core.approval.models import *  # noqa
from app.core.backup.models import *  # noqa
from app.core.inventory.models import *  # noqa
from app.core.kanban.models import *  # noqa
from app.core.procurement.models import *  # noqa
from app.core.settlement.models import *  # noqa
from app.core.supplier.models import *  # noqa
from app.core.warehouse.models import *  # noqa
from app.database import Base
from app.modules.auth.models import *  # noqa
from app.modules.contract.models import *  # noqa
from app.modules.member.models import *  # noqa
from app.modules.quote.models import *  # noqa

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(url=settings.DATABASE_URL, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    from sqlalchemy import create_engine
    connectable = create_engine(settings.DATABASE_URL)
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
