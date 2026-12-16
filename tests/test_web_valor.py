"""Testes do parse_valor da interface web (ignorados se Flask não estiver instalado)."""

import unittest
from decimal import Decimal

import pytest

try:
    import flask
except ImportError:  # pragma: no cover
    flask = None


@unittest.skipIf(flask is None, "Flask não instalado")
class TestParseValor(unittest.TestCase):
    def setUp(self) -> None:
        from cli_banking.bank import ValorInvalido
        from cli_banking.web import parse_valor

        self.parse_valor = parse_valor
        self.ValorInvalido = ValorInvalido

    def test_formatos_aceitos(self) -> None:
        casos = {
            "1500": "1500.00",
            "1500.50": "1500.50",
            "1.500,50": "1500.50",
            "R$ 10": "10.00",
            " R$ 1.234.567,89 ": "1234567.89",
            "0,1": "0.10",
        }
        for entrada, esperado in casos.items():
            with self.subTest(entrada=entrada):
                assert self.parse_valor(entrada) == Decimal(esperado)

    def test_formatos_rejeitados(self) -> None:
        for entrada in ("nan", "inf", "-Infinity", "abc", "", "1,005", "1.500", "1e999"):
            with self.subTest(entrada=entrada), pytest.raises(self.ValorInvalido):
                self.parse_valor(entrada)


if __name__ == "__main__":
    unittest.main()
