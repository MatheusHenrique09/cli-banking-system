"""Valores monetários: normalização, leitura de texto e formatação em R$.

Todo dinheiro é ``Decimal`` com 2 casas. Este módulo não depende de nenhum
outro do projeto, então pode ser usado por qualquer camada.
"""

import re
from decimal import Decimal, InvalidOperation

from cli_banking.erros import ValorInvalido

Valor = Decimal | int | float | str

CENTAVO = Decimal("0.01")
VALOR_MAXIMO = Decimal("1000000000.00")


def normalizar_valor(valor: Valor) -> Decimal:
    """Converte uma entrada em ``Decimal`` com exatamente 2 casas.

    Aceita ``Decimal``, ``int``, ``float`` e ``str`` (com ponto decimal).
    Floats passam por ``str`` para evitar artefatos binários (0.1 -> 0.1).

    Raises:
        ValorInvalido: se o valor não for um número finito, tiver mais de
            2 casas decimais ou estiver fora do intervalo permitido.
    """
    if isinstance(valor, bool):
        raise ValorInvalido("Valor inválido.")

    try:
        numero = valor if isinstance(valor, Decimal) else Decimal(str(valor).strip())
    except (InvalidOperation, ValueError):
        raise ValorInvalido("Digite um número válido.") from None

    if not numero.is_finite():
        raise ValorInvalido("Digite um número válido.")

    if abs(numero) > VALOR_MAXIMO:
        raise ValorInvalido(f"Valor acima do máximo permitido ({formatar_brl(VALOR_MAXIMO)}).")

    arredondado = numero.quantize(CENTAVO)
    if arredondado != numero:
        raise ValorInvalido("Use no máximo 2 casas decimais.")

    return arredondado


def parse_valor(texto: str) -> Decimal:
    """Lê o que a pessoa digitou: '1500', '1500.50', '1.500,50' ou 'R$ 10'.

    Raises:
        ValorInvalido: para NaN, infinito, texto, excesso de casas decimais
            ou formato ambíguo como '1.500' (1,50 ou 1500?).
    """
    texto = (texto or "").strip().replace("R$", "").strip()
    if "," in texto:
        texto = texto.replace(".", "").replace(",", ".")
    elif re.search(r"\.\d{3}$", texto):
        raise ValorInvalido("Valor ambíguo: use vírgula nos centavos (ex.: 1.500,00).")
    return normalizar_valor(texto)


def formatar_brl(valor: Decimal) -> str:
    """Formata no padrão brasileiro: ``R$ 1.500,50`` (negativo: ``-R$ 10,00``)."""
    arredondado = Decimal(valor).quantize(CENTAVO)
    inteiro, centavos = f"{abs(arredondado):.2f}".split(".")
    inteiro = f"{int(inteiro):,}".replace(",", ".")
    sinal = "-" if arredondado < 0 else ""
    return f"{sinal}R$ {inteiro},{centavos}"
