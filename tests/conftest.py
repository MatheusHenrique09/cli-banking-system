"""Fixtures compartilhadas."""

from datetime import datetime

import pytest

from cli_banking.banco import Banco
from cli_banking.bank import ContaBancaria
from tests.dados import SENHA

AGORA = datetime(2026, 12, 15, 10, 30)


@pytest.fixture
def senha() -> str:
    return SENHA


@pytest.fixture
def conta() -> ContaBancaria:
    """Conta vazia, com relógio fixo."""
    return ContaBancaria("Matheus Henrique", "matheus@email.com", SENHA, relogio=lambda: AGORA)


@pytest.fixture
def conta_rica(conta: ContaBancaria) -> ContaBancaria:
    """Conta com R$ 5.000,00 (limite de empréstimo alto)."""
    conta.depositar(5000)
    return conta


@pytest.fixture
def banco() -> Banco:
    return Banco()


# --------------------------------------------------------------------------- #
# Hypothesis: scrypt é lento de propósito, então não há prazo por exemplo.
# --------------------------------------------------------------------------- #
from hypothesis import HealthCheck, settings  # noqa: E402

settings.register_profile(
    "padrao", deadline=None, max_examples=100, suppress_health_check=[HealthCheck.too_slow]
)
settings.register_profile(
    "ci", deadline=None, max_examples=300, suppress_health_check=[HealthCheck.too_slow]
)
settings.load_profile("padrao")


# --------------------------------------------------------------------------- #
# Web
# --------------------------------------------------------------------------- #
@pytest.fixture
def app():
    from cli_banking.web import create_app

    return create_app({"SECRET_KEY": "teste", "SESSION_COOKIE_SECURE": False, "TESTING": True})


@pytest.fixture
def cliente(app):
    return app.test_client()
