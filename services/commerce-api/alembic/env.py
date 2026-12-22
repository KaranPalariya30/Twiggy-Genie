from logging.config import fileConfig

from alembic import context

from commerce_api import models  # noqa: F401  (registers the tables)
from commerce_api.db.base import Base
from commerce_api.db.session import get_engine

if context.config.config_file_name:
    fileConfig(context.config.config_file_name)

with get_engine().connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()
