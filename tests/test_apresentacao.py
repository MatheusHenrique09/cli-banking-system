"""Testes da camada de apresentação (mensagens e linhas de extrato)."""

from datetime import datetime
from decimal import Decimal

import pytest

from cli_banking.apresentacao import linha_extrato, mensagem_sucesso, valor_com_sinal
from cli_banking.bank import TipoTransacao, Transacao

DATA = datetime(2026, 12, 15, 9, 5)


def transacao(tipo: TipoTransacao, valor: str = "1500.50", saldo: str = "2000") -> Transacao:
    return Transacao(DATA, tipo, Decimal(valor), Decimal(saldo))


@pytest.mark.parametrize(
    ("tipo", "texto"),
    [
        (TipoTransacao.DEPOSITO, "Depósito de R$ 1.500,50 realizado com sucesso!"),
        (TipoTransacao.SAQUE, "Saque de R$ 1.500,50 realizado com sucesso!"),
        (TipoTransacao.EMPRESTIMO, "Empréstimo de R$ 1.500,50 aprovado e creditado na conta!"),
        (TipoTransacao.PAGAMENTO_EMPRESTIMO, "Pagamento de R$ 1.500,50 realizado com sucesso!"),
    ],
)
def test_mensagens_de_sucesso(tipo, texto):
    assert mensagem_sucesso(transacao(tipo)) == texto


@pytest.mark.parametrize("tipo", list(TipoTransacao))
def test_todo_tipo_tem_mensagem_e_linha(tipo):
    assert mensagem_sucesso(transacao(tipo))
    assert linha_extrato(transacao(tipo))


@pytest.mark.parametrize(
    ("tipo", "esperado"),
    [
        (TipoTransacao.DEPOSITO, "+R$ 1.500,50"),
        (TipoTransacao.EMPRESTIMO, "+R$ 1.500,50"),
        (TipoTransacao.SAQUE, "-R$ 1.500,50"),
        (TipoTransacao.PAGAMENTO_EMPRESTIMO, "-R$ 1.500,50"),
    ],
)
def test_sinais(tipo, esperado):
    assert valor_com_sinal(transacao(tipo)) == esperado


def test_linha_de_extrato():
    deposito = transacao(TipoTransacao.DEPOSITO, "100", "100")
    saque = transacao(TipoTransacao.SAQUE, "30", "70")
    assert linha_extrato(deposito) == "15/12/2026 09:05 - 📥 Depósito: +R$ 100,00 (saldo R$ 100,00)"
    assert linha_extrato(saque) == "15/12/2026 09:05 - 💸 Saque: -R$ 30,00 (saldo R$ 70,00)"
