"""Testes de moeda.py: normalização, leitura de texto e formatação em R$."""

from decimal import Decimal

import pytest

from cli_banking.erros import ValorInvalido
from cli_banking.moeda import formatar_brl, normalizar_valor, parse_valor
from tests.dados import INVALIDOS


@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [
        (100, "100.00"), ("100", "100.00"), (100.5, "100.50"), ("0.10", "0.10"),
        (Decimal("7.5"), "7.50"), ("1E+2", "100.00"), ("1000000000.00", "1000000000.00"),
        (0.1, "0.10"), (19.99, "19.99"),  # float literal não gera artefato binário
    ],
)  # fmt: skip
def test_normalizar_aceita_formatos_validos(entrada, esperado):
    assert normalizar_valor(entrada) == Decimal(esperado)


@pytest.mark.parametrize("entrada", [*INVALIDOS, 0.1 + 0.2], ids=repr)
def test_normalizar_rejeita_invalidos(entrada):
    # 0.1 + 0.2 == 0.30000000000000004: o erro de float não entra na conta.
    with pytest.raises(ValorInvalido):
        normalizar_valor(entrada)


def test_valor_invalido_tambem_e_value_error():
    with pytest.raises(ValueError, match="número válido"):
        normalizar_valor("abc")


@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [
        ("1500", "1500.00"), ("1500.50", "1500.50"), ("1.500,50", "1500.50"),
        ("R$ 10", "10.00"), (" R$ 1.234.567,89 ", "1234567.89"), ("0,1", "0.10"),
    ],
)  # fmt: skip
def test_parse_valor_formatos_aceitos(entrada, esperado):
    assert parse_valor(entrada) == Decimal(esperado)


@pytest.mark.parametrize(
    "entrada",
    ["nan", "inf", "-Infinity", "abc", "", "1,005", "1.500", "1e999", None],
    ids=repr,
)
def test_parse_valor_formatos_rejeitados(entrada):
    with pytest.raises(ValorInvalido):
        parse_valor(entrada)


@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [
        ("0", "R$ 0,00"), ("5", "R$ 5,00"), ("999.9", "R$ 999,90"),
        ("1000", "R$ 1.000,00"), ("1234567.5", "R$ 1.234.567,50"),
        ("1000000000", "R$ 1.000.000.000,00"), ("-10", "-R$ 10,00"),
    ],
)  # fmt: skip
def test_formatar_brl(entrada, esperado):
    assert formatar_brl(Decimal(entrada)) == esperado
