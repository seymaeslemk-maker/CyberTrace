"""Single-process Docker startup before the web workers."""
from . import create_app
from .services.runtime import prepare

if __name__ == "__main__":
    app = create_app(config_overrides={"BOOTSTRAP": True})
    with app.app_context():
        prepare()
