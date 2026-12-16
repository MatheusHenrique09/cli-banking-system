"""Dados compartilhados pelos testes."""

SENHA = "senhaSegura123"

# Entradas que NUNCA podem virar dinheiro válido.
INVALIDOS = [
    float("nan"), float("inf"), float("-inf"),
    "nan", "NaN", "inf", "Infinity", "-Infinity",
    "abc", "", "   ", None, True, False,
    "1.005", 10.123, "1e-5",
    "1000000000.01", 10**12,
]  # fmt: skip
