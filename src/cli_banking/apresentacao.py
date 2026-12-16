"""Camada de apresentação: transforma ``Transacao`` em texto para o usuário.

É aqui (e não nas regras de negócio) que ficam emojis, datas e mensagens.
"""

from cli_banking.bank import TipoTransacao, Transacao
from cli_banking.moeda import formatar_brl

ICONES = {
    TipoTransacao.DEPOSITO: "📥",
    TipoTransacao.SAQUE: "💸",
    TipoTransacao.EMPRESTIMO: "💳",
    TipoTransacao.PAGAMENTO_EMPRESTIMO: "💳",
}

_SUCESSO = {
    TipoTransacao.DEPOSITO: "Depósito de {v} realizado com sucesso!",
    TipoTransacao.SAQUE: "Saque de {v} realizado com sucesso!",
    TipoTransacao.EMPRESTIMO: "Empréstimo de {v} aprovado e creditado na conta!",
    TipoTransacao.PAGAMENTO_EMPRESTIMO: "Pagamento de {v} realizado com sucesso!",
}


def mensagem_sucesso(transacao: Transacao) -> str:
    return _SUCESSO[transacao.tipo].format(v=formatar_brl(transacao.valor))


def valor_com_sinal(transacao: Transacao) -> str:
    return ("+" if transacao.tipo.entrada else "-") + formatar_brl(transacao.valor)


def linha_extrato(transacao: Transacao) -> str:
    """Ex.: ``14/12/2026 10:30 - 📥 Depósito: +R$ 100,00 (saldo R$ 100,00)``"""
    return (
        f"{transacao.data:%d/%m/%Y %H:%M} - {ICONES[transacao.tipo]} {transacao.tipo.value}: "
        f"{valor_com_sinal(transacao)} (saldo {formatar_brl(transacao.saldo_apos)})"
    )
