"""Testes unitários de ContaBancaria (regras de negócio)."""

import contextlib
import sys
import threading
import time
from datetime import datetime
from decimal import Decimal

import pytest

from cli_banking.bank import (
    ContaBancaria,
    EmprestimoNegado,
    PagamentoInvalido,
    SaldoInsuficiente,
    SenhaIncorreta,
    TipoTransacao,
    Transacao,
    ValorInvalido,
)
from cli_banking.erros import ErroBancario
from tests.conftest import AGORA
from tests.dados import INVALIDOS, SENHA


# --------------------------------------------------------------------------- #
# Depósito e saque
# --------------------------------------------------------------------------- #
class TestDeposito:
    def test_valido_devolve_transacao(self, conta):
        t = conta.depositar(100.0)
        assert isinstance(t, Transacao)
        assert (t.tipo, t.valor, t.saldo_apos, t.data) == (
            TipoTransacao.DEPOSITO, Decimal("100.00"), Decimal("100.00"), AGORA,
        )  # fmt: skip
        assert conta.saldo == Decimal("100.00")
        assert conta.extrato == (t,)

    @pytest.mark.parametrize("valor", [0, -50.0, "-0.01"])
    def test_zero_e_negativo(self, conta, valor):
        with pytest.raises(ValorInvalido, match="maior que zero"):
            conta.depositar(valor)
        assert conta.saldo == 0
        assert conta.extrato == ()

    @pytest.mark.parametrize("valor", INVALIDOS, ids=repr)
    def test_rejeita_nan_inf_e_invalidos(self, conta, valor):
        with pytest.raises(ValorInvalido):
            conta.depositar(valor)
        assert conta.saldo == Decimal("0.00")
        assert conta.extrato == ()

    def test_soma_decimal_exata(self, conta):
        for _ in range(10):
            conta.depositar("0.10")
        assert conta.saldo == Decimal("1.00")


class TestSaque:
    def test_com_sucesso(self, conta):
        conta.depositar(200.0)
        t = conta.sacar(50.0, SENHA)
        assert (t.tipo, t.valor, t.saldo_apos) == (
            TipoTransacao.SAQUE, Decimal("50.00"), Decimal("150.00"),
        )  # fmt: skip
        assert conta.saldo == Decimal("150.00")

    def test_do_saldo_inteiro(self, conta):
        conta.depositar("10.01")
        conta.sacar("10.01", SENHA)
        assert conta.saldo == Decimal("0.00")

    @pytest.mark.parametrize("valor", INVALIDOS, ids=repr)
    def test_rejeita_nan_inf_e_invalidos(self, conta, valor):
        conta.depositar(100)
        with pytest.raises(ValorInvalido):
            conta.sacar(valor, SENHA)
        assert conta.saldo == Decimal("100.00")

    def test_senha_incorreta(self, conta):
        conta.depositar(200.0)
        with pytest.raises(SenhaIncorreta, match=r"Senha incorreta\."):
            conta.sacar(50.0, "senhaErrada")
        assert conta.saldo == Decimal("200.00")

    def test_senha_e_verificada_antes_do_valor(self, conta):
        with pytest.raises(SenhaIncorreta):
            conta.sacar("nan", "errada")

    def test_saldo_insuficiente(self, conta):
        conta.depositar(100.0)
        with pytest.raises(SaldoInsuficiente):
            conta.sacar(150.0, SENHA)
        assert conta.saldo == Decimal("100.00")

    @pytest.mark.parametrize("valor", [0, -10])
    def test_zero_e_negativo(self, conta, valor):
        conta.depositar(100)
        with pytest.raises(ValorInvalido):
            conta.sacar(valor, SENHA)
        assert conta.saldo == Decimal("100.00")


@pytest.mark.parametrize(
    "excecao",
    [ValorInvalido, SaldoInsuficiente, SenhaIncorreta, EmprestimoNegado, PagamentoInvalido],
)
def test_excecoes_de_dominio_herdam_de_erro_bancario(excecao):
    assert issubclass(excecao, ErroBancario)


# --------------------------------------------------------------------------- #
# Encapsulamento e extrato
# --------------------------------------------------------------------------- #
class TestEncapsulamento:
    @pytest.fixture
    def conta_endividada(self, conta_rica):
        conta_rica.solicitar_emprestimo(500)
        return conta_rica

    def test_saldo_e_somente_leitura(self, conta):
        with pytest.raises(AttributeError):
            conta.saldo = Decimal("999999")

    def test_extrato_e_tupla_imutavel(self, conta_endividada):
        assert isinstance(conta_endividada.extrato, tuple)
        with pytest.raises(AttributeError):
            conta_endividada.extrato.append("x")

    def test_transacao_e_imutavel(self, conta_endividada):
        with pytest.raises(AttributeError):
            conta_endividada.extrato[0].valor = Decimal("1")

    def test_alterar_copia_do_emprestimo_nao_altera_a_conta(self, conta_endividada):
        conta_endividada.emprestimos[0].saldo_devedor = Decimal("0.00")
        assert conta_endividada.saldo_emprestimo == Decimal("500.00")
        assert conta_endividada.qtd_emprestimos == 1

    def test_repr_nao_vaza_senha_nem_hash(self, conta_endividada):
        texto = repr(conta_endividada)
        assert "Matheus Henrique" in texto
        assert SENHA not in texto
        assert "scrypt" not in texto


class TestExtrato:
    def test_cronologico_com_saldo_apos_cada_operacao(self, conta):
        conta.depositar(2000)
        conta.solicitar_emprestimo(500)
        conta.sacar(300, SENHA)
        conta.pagar_emprestimo(200)
        assert [(t.tipo, t.valor, t.saldo_apos) for t in conta.extrato] == [
            (TipoTransacao.DEPOSITO, Decimal("2000.00"), Decimal("2000.00")),
            (TipoTransacao.EMPRESTIMO, Decimal("500.00"), Decimal("2500.00")),
            (TipoTransacao.SAQUE, Decimal("300.00"), Decimal("2200.00")),
            (TipoTransacao.PAGAMENTO_EMPRESTIMO, Decimal("200.00"), Decimal("2000.00")),
        ]

    def test_valor_com_sinal(self, conta):
        conta.depositar(1000)
        conta.sacar(100, SENHA)
        assert [t.valor_com_sinal for t in conta.extrato] == [
            Decimal("1000.00"),
            Decimal("-100.00"),
        ]

    @pytest.mark.parametrize(
        "operacao",
        [
            lambda c: c.sacar(10, SENHA),
            lambda c: c.depositar(0),
            lambda c: c.solicitar_emprestimo(10),
            lambda c: c.pagar_emprestimo(10),
        ],
        ids=["saque", "deposito", "emprestimo", "pagamento"],
    )
    def test_operacao_recusada_nao_entra_no_extrato(self, conta, operacao):
        with pytest.raises(ErroBancario):
            operacao(conta)
        assert conta.extrato == ()

    def test_relogio_injetavel(self):
        tempos = iter([datetime(2026, 1, 1), datetime(2026, 1, 2)])
        conta = ContaBancaria("A", "a@a.com", SENHA, relogio=lambda: next(tempos))
        conta.depositar(1)
        conta.depositar(1)
        assert [t.data.day for t in conta.extrato] == [1, 2]


# --------------------------------------------------------------------------- #
# Empréstimos
# --------------------------------------------------------------------------- #
class TestLimiteEmprestimo:
    @pytest.mark.parametrize(
        ("saldo", "limite"),
        [
            ("1", "0.00"), ("500", "0.00"), ("799.99", "0.00"),
            ("800", "80.00"),          # 10%
            ("900", "90.00"),
            ("1000", "100.00"),        # teto inclusivo da faixa de 10%
            ("1000.01", "300.00"),     # 30% (truncado)
            ("2000", "600.00"),
            ("2000.01", "1000.00"),    # 50% (truncado)
            ("4000", "2000.00"),
            ("4000.01", "4000.01"),    # 100%
            ("10000", "10000.00"),
        ],
    )  # fmt: skip
    def test_faixas_e_bordas(self, conta, saldo, limite):
        conta.depositar(saldo)
        assert conta.calcular_limite_emprestimo() == Decimal(limite)

    def test_conta_vazia_tem_limite_zero(self, conta):
        assert conta.calcular_limite_emprestimo() == Decimal("0.00")

    def test_limite_ignora_dinheiro_emprestado(self, conta):
        conta.depositar(1000)
        assert conta.calcular_limite_emprestimo() == Decimal("100.00")
        conta.solicitar_emprestimo(100)
        assert conta.saldo == Decimal("1100.00")
        assert conta.calcular_limite_emprestimo() == Decimal("100.00")

    def test_saque_nao_derruba_limite_abaixo_de_zero(self, conta):
        conta.depositar(1000)
        conta.solicitar_emprestimo(100)
        conta.sacar(1100, SENHA)  # saldo 0, dívida 100 -> base negativa
        assert conta.calcular_limite_emprestimo() == Decimal("0.00")


class TestEmprestimos:
    def test_solicitar_credita_e_registra(self, conta):
        conta.depositar(2000)
        t = conta.solicitar_emprestimo(500)
        assert (t.tipo, t.valor) == (TipoTransacao.EMPRESTIMO, Decimal("500.00"))
        assert conta.saldo == Decimal("2500.00")
        assert conta.saldo_emprestimo == Decimal("500.00")
        assert conta.qtd_emprestimos == 1
        assert conta.emprestimos[0].data == AGORA

    def test_sem_saldo_minimo(self, conta):
        conta.depositar(799.99)
        with pytest.raises(EmprestimoNegado, match="800,00"):
            conta.solicitar_emprestimo(10)

    @pytest.mark.parametrize("valor", [*INVALIDOS, 0, -1], ids=repr)
    def test_valores_invalidos(self, conta_rica, valor):
        with pytest.raises(ValorInvalido):
            conta_rica.solicitar_emprestimo(valor)
        assert conta_rica.qtd_emprestimos == 0
        assert conta_rica.saldo == Decimal("5000.00")

    def test_acima_do_limite(self, conta):
        conta.depositar(1000)  # limite 100
        with pytest.raises(EmprestimoNegado, match=r"R\$ 100,00"):
            conta.solicitar_emprestimo("100.01")
        conta.solicitar_emprestimo("100.00")

    def test_limite_maximo_de_dois_emprestimos(self, conta_rica):
        conta_rica.solicitar_emprestimo(500)
        conta_rica.solicitar_emprestimo(500)
        with pytest.raises(EmprestimoNegado, match="2 empréstimos"):
            conta_rica.solicitar_emprestimo(500)
        assert conta_rica.qtd_emprestimos == 2

    def test_quitar_um_emprestimo_libera_vaga(self, conta_rica):
        conta_rica.solicitar_emprestimo(300)
        conta_rica.solicitar_emprestimo(200)
        conta_rica.pagar_emprestimo(300)  # quita o 1º (FIFO)
        assert conta_rica.qtd_emprestimos == 1
        conta_rica.solicitar_emprestimo(100)
        assert conta_rica.qtd_emprestimos == 2

    def test_pagamento_total(self, conta):
        conta.depositar(2000)
        conta.solicitar_emprestimo(500)
        t = conta.pagar_emprestimo(500)
        assert t.tipo == TipoTransacao.PAGAMENTO_EMPRESTIMO
        assert conta.saldo_emprestimo == Decimal("0.00")
        assert conta.qtd_emprestimos == 0

    def test_pagamento_parcial_sem_erro_de_float(self, conta_rica):
        """Regressão: 0.30 - 0.10 - 0.20 deixava 0.19999... e recusava o 2º pagamento."""
        conta_rica.solicitar_emprestimo("0.30")
        conta_rica.pagar_emprestimo("0.10")
        assert conta_rica.saldo_emprestimo == Decimal("0.20")
        conta_rica.pagar_emprestimo("0.20")
        assert conta_rica.saldo_emprestimo == Decimal("0.00")
        assert conta_rica.qtd_emprestimos == 0

    def test_pagamento_abate_o_mais_antigo_primeiro(self, conta_rica):
        conta_rica.solicitar_emprestimo(300)
        conta_rica.solicitar_emprestimo(200)
        conta_rica.pagar_emprestimo(350)
        assert conta_rica.qtd_emprestimos == 1
        assert conta_rica.emprestimos[0].saldo_devedor == Decimal("150.00")

    @pytest.mark.parametrize("valor", [*INVALIDOS, 0, -5], ids=repr)
    def test_pagamento_invalido(self, conta, valor):
        conta.depositar(2000)
        conta.solicitar_emprestimo(500)
        with pytest.raises(ValorInvalido):
            conta.pagar_emprestimo(valor)
        assert conta.saldo_emprestimo == Decimal("500.00")

    def test_pagamento_maior_que_divida(self, conta):
        conta.depositar(2000)
        conta.solicitar_emprestimo(500)
        with pytest.raises(PagamentoInvalido, match=r"R\$ 500,00"):
            conta.pagar_emprestimo("500.01")

    def test_pagamento_sem_saldo(self, conta):
        conta.depositar(2000)
        conta.solicitar_emprestimo(500)
        conta.sacar(2500, SENHA)  # saldo 0
        with pytest.raises(SaldoInsuficiente, match="Saldo insuficiente"):
            conta.pagar_emprestimo(100)

    def test_pagar_sem_emprestimo(self, conta):
        conta.depositar(100)
        with pytest.raises(PagamentoInvalido):
            conta.pagar_emprestimo(10)

    def test_saque_pode_usar_dinheiro_emprestado(self, conta):
        """Decisão documentada: o dinheiro do empréstimo é sacável."""
        conta.depositar(1000)
        conta.solicitar_emprestimo(100)
        conta.sacar(1100, SENHA)
        assert conta.saldo == Decimal("0.00")
        assert conta.saldo_emprestimo == Decimal("100.00")


# --------------------------------------------------------------------------- #
# Concorrência
# --------------------------------------------------------------------------- #
class SaldoLento(Decimal):
    """Decimal cuja comparação demora: alarga a janela entre "checar o saldo" e
    "debitar", tornando a condição de corrida determinística nos testes."""

    def __lt__(self, outro):  # chamado primeiro em ``valor > saldo`` (subclasse tem prioridade)
        time.sleep(0.002)
        return Decimal.__lt__(self, outro)

    def __sub__(self, outro):
        return SaldoLento(Decimal.__sub__(self, outro))


def disparar(alvo, quantidade: int) -> None:
    """Roda ``alvo`` em ``quantidade`` threads largando todas ao mesmo tempo."""
    barreira = threading.Barrier(quantidade)

    def rodar() -> None:
        barreira.wait()
        with contextlib.suppress(ErroBancario):
            alvo()

    threads = [threading.Thread(target=rodar) for _ in range(quantidade)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()


class TestConcorrencia:
    @pytest.fixture(autouse=True)
    def trocas_frequentes_de_thread(self):
        intervalo = sys.getswitchinterval()
        sys.setswitchinterval(1e-6)  # força trocas de thread para expor corridas
        yield
        sys.setswitchinterval(intervalo)

    def test_saques_simultaneos_nao_gastam_o_mesmo_saldo_duas_vezes(self, conta):
        conta.depositar(100)
        disparar(lambda: conta.sacar(10, SENHA), 40)
        assert conta.saldo == Decimal("0.00")
        assert sum(t.tipo is TipoTransacao.SAQUE for t in conta.extrato) == 10

    def test_saque_com_janela_de_corrida_alargada(self, conta):
        conta._saldo = SaldoLento("100.00")
        disparar(lambda: conta.sacar(10, SENHA), 40)
        assert conta.saldo == Decimal("0.00")
        assert sum(t.tipo is TipoTransacao.SAQUE for t in conta.extrato) == 10

    def test_depositos_simultaneos_somam_tudo(self, conta):
        disparar(lambda: conta.depositar(1), 200)
        assert conta.saldo == Decimal("200.00")
        assert len(conta.extrato) == 200

    def test_emprestimos_simultaneos_respeitam_o_maximo(self, conta_rica):
        disparar(lambda: conta_rica.solicitar_emprestimo(100), 30)
        assert conta_rica.qtd_emprestimos == 2
