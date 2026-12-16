import os
from logging.config import fileConfig

from alembic import context
from dotenv import load_dotenv
from sqlalchemy import engine_from_config, pool

config = context.config
load_dotenv()
url = config.get_main_option("sqlalchemy.url") or os.getenv("DATABASE_URL")
if url:
    os.environ.setdefault("DATABASE_URL", url)
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))

def model_metadata():
    from backend.models import Base

    return Base.metadata


target_metadata = model_metadata()
if config.config_file_name:
    fileConfig(config.config_file_name, disable_existing_loggers=False)


def run_migrations(**options):
    context.configure(target_metadata=target_metadata, compare_type=True, **options)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    run_migrations(url=url, literal_binds=True)
else:
    engine = engine_from_config(
        config.get_section(config.config_ini_section), prefix="sqlalchemy.", poolclass=pool.NullPool
    )
    with engine.connect() as connection:
        run_migrations(connection=connection)
