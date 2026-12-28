from alembic import command
from alembic.config import Config

from app.config import BACKEND_DIR
from app.main import migrate


def config(url: str) -> Config:
    found = Config()
    found.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    found.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    return found


def test_migrations_go_up_down_and_up_again(database_url):
    migrate(database_url)
    command.downgrade(config(database_url), "base")
    migrate(database_url)


def test_models_and_migrations_agree(database_url):
    migrate(database_url)
    command.check(config(database_url))  # raises if a model change has no migration
