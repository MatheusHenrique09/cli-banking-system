"""Regras de negócio de uma conta bancária.

Decisões de projeto:

* Dinheiro é ``Decimal`` com 2 casas (ver ``moeda.py``).
* Regras violadas levantam exceções de ``erros.py``; operações bem-sucedidas
  devolvem a ``Transacao`` criada. Nada aqui formata texto para o usuário:
  mensagens de sucesso e linhas de extrato ficam em ``apresentacao.py``.
* O saldo e as listas internas são somente leitura para quem está de fora.
* Cada empréstimo é um objeto (``Emprestimo``); o limite vale sobre o saldo
  próprio (saldo - dívida), e o saque pode usar dinheiro emprestado.
* Operações são atômicas (trava por conta): saques simultâneos não "gastam" o
  mesmo saldo duas vezes.
* A senha é guardada só como hash scrypt (ver ``seguranca.py``).
* O relógio é injetável (``relogio``), o que torna datas testáveis.
"""

import threading
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime
from decimal import ROUND_DOWN, Decimal
from enum import Enum

# Reexportados: outros módulos/testes importam estes nomes daqui.
from cli_banking.erros import (  # noqa: F401
    EmprestimoNegado,
    ErroBancario,
    PagamentoInvalido,
    SaldoInsuficiente,
    SenhaIncorreta,
    ValorInvalido,
)
from cli_banking.moeda import CENTAVO, VALOR_MAXIMO, Valor, formatar_brl, normalizar_valor  # noqa: F401
from cli_banking.seguranca import hash_senha, verificar_hash

MAX_EMPRESTIMOS = 2
SALDO_MINIMO_EMPRESTIMO = Decimal("800")

# (teto do saldo próprio, inclusive, percentual). Acima da última faixa: 100%.
FAIXAS_LIMITE = (
    (Decimal("1000"), Decimal("0.10")),
    (Decimal("2000"), Decimal("0.30")),
    (Decimal("4000"), Decimal("0.50")),
)
PERCENTUAL_MAXIMO = Decimal("1.00")


class TipoTransacao(Enum):
    DEPOSITO = "Depósito"
    SAQUE = "Saque"
    EMPRESTIMO = "Empréstimo"
    PAGAMENTO_EMPRESTIMO = "Pagamento de Empréstimo"

    @property
    def entrada(self) -> bool:
        """True se aumenta o saldo (depósito e empréstimo)."""
        return self in (TipoTransacao.DEPOSITO, TipoTransacao.EMPRESTIMO)


@dataclass(frozen=True)
class Transacao:
    """Registro imutável de uma movimentação (valor sempre positivo)."""

    data: datetime
    tipo: TipoTransacao
    valor: Decimal
    saldo_apos: Decimal

    @property
    def valor_com_sinal(self) -> Decimal:
        return self.valor if self.tipo.entrada else -self.valor


@dataclass
class Emprestimo:
    """Um empréstimo individual e quanto ainda falta pagar dele."""

    valor_original: Decimal
    saldo_devedor: Decimal
    data: datetime


class ContaBancaria:
    """Uma conta bancária e suas operações financeiras."""

    def __init__(
        self,
        titular: str,
        email: str,
        senha: str,
        relogio: Callable[[], datetime] = datetime.now,
    ) -> None:
        """
        Args:
            titular: Nome do titular da conta.
            email: E-mail do titular (identificador de login).
            senha: Senha de acesso (guardada apenas como hash).
            relogio: Função que devolve "agora"; injete uma fixa nos testes.
        """
        self.titular: str = titular
        self.email: str = email
        self.__senha_hash: str = hash_senha(senha)
        self._saldo: Decimal = Decimal("0.00")
        self._emprestimos: list[Emprestimo] = []
        self._transacoes: list[Transacao] = []
        self._relogio = relogio
        self._lock = threading.RLock()

    def __repr__(self) -> str:
        # Nunca inclui a senha nem o hash.
        return f"ContaBancaria(titular={self.titular!r}, email={self.email!r}, saldo={self._saldo})"

    # ------------------------------------------------------------------ #
    # Leitura (somente leitura para quem está de fora)
    # ------------------------------------------------------------------ #
    @property
    def saldo(self) -> Decimal:
        return self._saldo

    @property
    def extrato(self) -> tuple[Transacao, ...]:
        """Histórico em ordem cronológica (da mais antiga para a mais nova)."""
        with self._lock:
            return tuple(self._transacoes)

    @property
    def emprestimos(self) -> tuple[Emprestimo, ...]:
        """Cópias dos empréstimos em aberto (alterar a cópia não afeta a conta)."""
        with self._lock:
            return tuple(replace(e) for e in self._emprestimos)

    @property
    def saldo_emprestimo(self) -> Decimal:
        """Dívida total somando todos os empréstimos em aberto."""
        with self._lock:
            return sum((e.saldo_devedor for e in self._emprestimos), Decimal("0.00"))

    @property
    def qtd_emprestimos(self) -> int:
        """Quantidade de empréstimos em aberto."""
        return len(self._emprestimos)

    def verificar_senha(self, senha: str) -> bool:
        """True se ``senha`` confere com a cadastrada (tempo constante)."""
        return verificar_hash(senha, self.__senha_hash)

    # ------------------------------------------------------------------ #
    # Utilitários internos
    # ------------------------------------------------------------------ #
    @staticmethod
    def _valor_positivo(valor: Valor, rotulo: str) -> Decimal:
        valor = normalizar_valor(valor)
        if valor <= 0:
            raise ValorInvalido(f"O valor do {rotulo} deve ser maior que zero.")
        return valor

    def _registrar(self, tipo: TipoTransacao, valor: Decimal) -> Transacao:
        transacao = Transacao(self._relogio(), tipo, valor, self._saldo)
        self._transacoes.append(transacao)
        return transacao

    # ------------------------------------------------------------------ #
    # Depósito e saque
    # ------------------------------------------------------------------ #
    def depositar(self, valor: Valor) -> Transacao:
        """Deposita ``valor`` na conta.

        Raises:
            ValorInvalido: valor não numérico, não finito, <= 0 ou com mais
                de 2 casas decimais.
        """
        valor = self._valor_positivo(valor, "depósito")
        with self._lock:
            self._saldo += valor
            return self._registrar(TipoTransacao.DEPOSITO, valor)

    def sacar(self, valor: Valor, senha: str) -> Transacao:
        """Saca ``valor`` após confirmar a senha.

        Raises:
            SenhaIncorreta: senha não confere (verificada antes de tudo).
            ValorInvalido: valor inválido.
            SaldoInsuficiente: valor maior que o saldo.
        """
        if not self.verificar_senha(senha):
            raise SenhaIncorreta("Senha incorreta.")
        valor = self._valor_positivo(valor, "saque")
        with self._lock:
            if valor > self._saldo:
                raise SaldoInsuficiente("Saldo insuficiente para realizar o saque.")
            self._saldo -= valor
            return self._registrar(TipoTransacao.SAQUE, valor)

    # ------------------------------------------------------------------ #
    # Empréstimos
    # ------------------------------------------------------------------ #
    def calcular_limite_emprestimo(self) -> Decimal:
        """Limite máximo por empréstimo, sobre o saldo próprio.

        Saldo próprio = saldo - dívida em aberto (dinheiro emprestado não
        aumenta o limite). Faixas (teto inclusivo):
            < 800 -> sem empréstimo | até 1000 -> 10% | até 2000 -> 30%
            | até 4000 -> 50% | acima -> 100%
        """
        with self._lock:
            base = max(self._saldo - self.saldo_emprestimo, Decimal("0.00"))
        if base < SALDO_MINIMO_EMPRESTIMO:
            return Decimal("0.00")

        percentual = PERCENTUAL_MAXIMO
        for teto, pct in FAIXAS_LIMITE:
            if base <= teto:
                percentual = pct
                break
        return (base * percentual).quantize(CENTAVO, rounding=ROUND_DOWN)

    def solicitar_emprestimo(self, valor: Valor) -> Transacao:
        """Concede um empréstimo e credita o valor na conta.

        Raises:
            EmprestimoNegado: já há 2 em aberto, saldo próprio abaixo do
                mínimo ou valor acima do limite.
            ValorInvalido: valor inválido.
        """
        with self._lock:
            if len(self._emprestimos) >= MAX_EMPRESTIMOS:
                raise EmprestimoNegado(
                    f"Você já atingiu o limite máximo de {MAX_EMPRESTIMOS} empréstimos simultâneos."
                )
            limite = self.calcular_limite_emprestimo()
            if limite == 0:
                raise EmprestimoNegado(
                    "Saldo insuficiente para solicitar empréstimo "
                    f"(mínimo {formatar_brl(SALDO_MINIMO_EMPRESTIMO)} de saldo próprio)."
                )
            valor = self._valor_positivo(valor, "empréstimo")
            if valor > limite:
                raise EmprestimoNegado(
                    f"Valor excede o limite permitido (Máximo disponível: {formatar_brl(limite)})."
                )
            self._saldo += valor
            self._emprestimos.append(Emprestimo(valor, valor, self._relogio()))
            return self._registrar(TipoTransacao.EMPRESTIMO, valor)

    def pagar_emprestimo(self, valor: Valor) -> Transacao:
        """Paga (parcial ou totalmente) a dívida, do empréstimo mais antigo
        para o mais novo. Empréstimos quitados liberam vaga.

        Raises:
            PagamentoInvalido: não há dívida ou o valor excede o devido.
            SaldoInsuficiente: saldo da conta menor que o pagamento.
            ValorInvalido: valor inválido.
        """
        with self._lock:
            if not self._emprestimos:
                raise PagamentoInvalido("Você não possui empréstimos pendentes.")
            valor = self._valor_positivo(valor, "pagamento")
            if valor > self._saldo:
                raise SaldoInsuficiente("Saldo insuficiente na conta para realizar este pagamento.")
            divida = self.saldo_emprestimo
            if valor > divida:
                raise PagamentoInvalido(
                    f"Valor maior que a dívida atual (Dívida total: {formatar_brl(divida)})."
                )

            self._saldo -= valor
            restante = valor
            for emprestimo in self._emprestimos:
                abatido = min(emprestimo.saldo_devedor, restante)
                emprestimo.saldo_devedor -= abatido
                restante -= abatido
                if restante == 0:
                    break
            self._emprestimos = [e for e in self._emprestimos if e.saldo_devedor > 0]
            return self._registrar(TipoTransacao.PAGAMENTO_EMPRESTIMO, valor)
