"""Servidor de desenvolvimento: ``python -m cli_banking.web``."""

from cli_banking.web import _env_bool, create_app

if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000, debug=_env_bool("FLASK_DEBUG"))
