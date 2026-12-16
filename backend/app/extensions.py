from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()
migrate = Migrate()

# NOTE: Default storage is in-memory ("memory://"). In a multi-worker Gunicorn setup,
# each worker process keeps its own independent counter (not a global shared limit).
limiter = Limiter(key_func=get_remote_address)
