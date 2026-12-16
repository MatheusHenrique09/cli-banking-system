"""Testes de propriedade (hypothesis): invariantes que valem para QUALQUER entrada.

Em vez de escolher exemplos à mão, o hypothesis gera centenas de entradas e de
sequências de operações e tenta quebrar as garantias do sistema.
"""

import contextlib
import re
from decimal import Decimal
from unittest import mock

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from hypothesis.stateful import RuleBasedStateMachine, invariant, rule

from cli_banking import seguranca
from cli_banking.banco import Banco
from cli_banking.bank import MAX_EMPRESTIMOS, ContaBancaria, TipoTransacao
from cli_banking.erros import ErroBancario, ValorInvalido
from cli_banking.moeda import CENTAVO, VALOR_MAXIMO, formatar_brl, normalizar_valor, parse_valor
from cli_banking.seguranca import (
    hash_senha,
    validar_email,
    validar_nome,
    validar_senha,
    verificar_hash,
)

SENHA = "senhaSegura123"

centavos = st.integers(min_value=0, max_value=int(VALOR_MAXIMO * 100))
valores_validos = st.decimals(
    min_value=Decimal("0.01"), max_value=Decimal("6000"), places=2, allow_nan=False
)
qualquer_entrada = st.one_of(
    st.text(), st.none(), st.booleans(), st.integers(), st.floats(), st.decimals()
)


def eh_dinheiro_valido(d: Decimal) -> bool:
    return d.is_finite() and abs(d) <= VALOR_MAXIMO and d == d.quantize(CENTAVO)


# --------------------------------------------------------------------------- #
# Dinheiro
# --------------------------------------------------------------------------- #
@given(qualquer_entrada)
def test_normalizar_ou_devolve_dinheiro_valido_ou_levanta_valor_invalido(entrada):
    try:
        resultado = normalizar_valor(entrada)
    except ValorInvalido:
        return
    assert isinstance(resultado, Decimal)
    assert eh_dinheiro_valido(resultado)
    assert resultado.as_tuple().exponent == -2


@given(st.text())
def test_parse_valor_nunca_levanta_excecao_inesperada(texto):
    try:
        resultado = parse_valor(texto)
    except ValorInvalido:
        return
    assert eh_dinheiro_valido(resultado)


@given(centavos)
def test_formatar_e_ler_de_volta_devolve_o_mesmo_valor(c):
    valor = Decimal(c) / 100
    texto = formatar_brl(valor)
    assert re.fullmatch(r"R\$ \d{1,3}(\.\d{3})*,\d{2}", texto)
    assert parse_valor(texto) == valor


@given(centavos)
def test_normalizar_a_representacao_em_texto_e_estavel(c):
    valor = Decimal(c) / 100
    assert normalizar_valor(str(valor)) == valor
    assert normalizar_valor(valor) == valor


@given(st.decimals(allow_nan=False, allow_infinity=False))
def test_normalizar_nunca_altera_o_valor_em_silencio(entrada):
    """Ou rejeita, ou devolve exatamente o mesmo valor (sem arredondar escondido)."""
    try:
        resultado = normalizar_valor(entrada)
    except ValorInvalido:
        return
    assert resultado == entrada


@given(st.floats(allow_nan=True, allow_infinity=True))
def test_float_so_vira_dinheiro_se_for_finito_e_exato(x):
    try:
        resultado = normalizar_valor(x)
    except ValorInvalido:
        return
    assert resultado.is_finite()


# --------------------------------------------------------------------------- #
# Validações e hash
# --------------------------------------------------------------------------- #
@given(st.one_of(st.text(), st.none()))
def test_validadores_nunca_levantam_excecao(texto):
    for validar in (validar_nome, validar_email, validar_senha):
        resultado = validar(texto)
        assert resultado is None or isinstance(resultado, str)


@given(
    st.text(min_size=8, max_size=40).filter(
        lambda s: re.search(r"[A-Za-z]", s) and re.search(r"\d", s)
    )
)
def test_senha_com_letra_e_numero_e_aceita_ate_o_limite(senha):
    assert validar_senha(senha) is None


@settings(max_examples=15)
@given(st.text(max_size=128), st.text(max_size=128))
def test_hash_so_confere_com_a_mesma_senha(senha, outra):
    armazenado = hash_senha(senha)
    assert verificar_hash(senha, armazenado)
    assert verificar_hash(outra, armazenado) == (senha == outra)


@given(st.text(), st.text(max_size=130))
def test_verificar_hash_nunca_levanta_com_lixo(armazenado, senha):
    assert verificar_hash(senha, armazenado) is False


@settings(max_examples=25)
@given(st.text(), st.text(), st.text())
def test_cadastrar_so_levanta_erro_bancario(titular, email, senha):
    with mock.patch.object(seguranca, "SCRYPT_N", 2**4), contextlib.suppress(ErroBancario):
        Banco().cadastrar(titular, email, senha)


# --------------------------------------------------------------------------- #
# Máquina de estados: sequências aleatórias de operações numa conta
# --------------------------------------------------------------------------- #
class ContaMachine(RuleBasedStateMachine):
    """Aplica operações aleatórias (válidas e inválidas) e confere as invariantes."""

    def __init__(self):
        super().__init__()
        # Hash barato só aqui, para o teste rodar milhares de passos.
        self._patch = mock.patch.object(seguranca, "SCRYPT_N", 2**4)
        self._patch.start()
        self.conta = ContaBancaria("Ana", "ana@email.com", SENHA)

    def teardown(self):
        self._patch.stop()

    def _foto(self):
        c = self.conta
        return (c.saldo, c.saldo_emprestimo, c.qtd_emprestimos, len(c.extrato))

    def _tentar(self, operacao):
        antes = self._foto()
        try:
            operacao()
        except ErroBancario:
            assert self._foto() == antes, "uma operação recusada não pode mudar a conta"

    @rule(valor=st.one_of(valores_validos, qualquer_entrada))
    def depositar(self, valor):
        self._tentar(lambda: self.conta.depositar(valor))

    @rule(valor=st.one_of(valores_validos, qualquer_entrada))
    def sacar(self, valor):
        self._tentar(lambda: self.conta.sacar(valor, SENHA))

    @rule(valor=valores_validos)
    def sacar_com_senha_errada(self, valor):
        antes = self._foto()
        with pytest.raises(ErroBancario):
            self.conta.sacar(valor, "errada123")
        assert self._foto() == antes

    @rule(valor=st.one_of(valores_validos, qualquer_entrada))
    def emprestimo(self, valor):
        self._tentar(lambda: self.conta.solicitar_emprestimo(valor))

    @rule(valor=st.one_of(valores_validos, qualquer_entrada))
    def pagar(self, valor):
        self._tentar(lambda: self.conta.pagar_emprestimo(valor))

    @rule()
    def quitar_toda_a_divida(self):
        """Paga exatamente o devido: é o caminho que esvazia a lista de empréstimos."""
        divida = self.conta.saldo_emprestimo
        if 0 < divida <= self.conta.saldo:
            self._tentar(lambda: self.conta.pagar_emprestimo(divida))
            assert self.conta.qtd_emprestimos == 0

    @rule()
    def quitar_o_emprestimo_mais_antigo(self):
        if self.conta.emprestimos:
            primeiro = self.conta.emprestimos[0].saldo_devedor
            antes = self.conta.qtd_emprestimos
            if primeiro <= self.conta.saldo:
                self._tentar(lambda: self.conta.pagar_emprestimo(primeiro))
                assert self.conta.qtd_emprestimos == antes - 1

    @rule()
    def pedir_o_maximo_do_limite(self):
        limite = self.conta.calcular_limite_emprestimo()
        if limite > 0:
            self._tentar(lambda: self.conta.solicitar_emprestimo(limite))

    @invariant()
    def saldo_nunca_fica_negativo(self):
        assert self.conta.saldo >= 0

    @invariant()
    def no_maximo_dois_emprestimos(self):
        assert 0 <= self.conta.qtd_emprestimos <= MAX_EMPRESTIMOS

    @invariant()
    def saldo_e_a_soma_do_extrato(self):
        assert self.conta.saldo == sum((t.valor_com_sinal for t in self.conta.extrato), Decimal(0))

    @invariant()
    def saldo_apos_acompanha_o_acumulado(self):
        acumulado = Decimal(0)
        for t in self.conta.extrato:
            acumulado += t.valor_com_sinal
            assert t.saldo_apos == acumulado
            assert t.valor > 0

    @invariant()
    def divida_e_emprestado_menos_pago(self):
        extrato = self.conta.extrato
        emprestado = sum(
            (t.valor for t in extrato if t.tipo is TipoTransacao.EMPRESTIMO), Decimal(0)
        )
        pago = sum(
            (t.valor for t in extrato if t.tipo is TipoTransacao.PAGAMENTO_EMPRESTIMO), Decimal(0)
        )
        assert self.conta.saldo_emprestimo == emprestado - pago
        assert all(e.saldo_devedor > 0 for e in self.conta.emprestimos)

    @invariant()
    def limite_coerente_com_o_saldo_proprio(self):
        limite = self.conta.calcular_limite_emprestimo()
        proprio = self.conta.saldo - self.conta.saldo_emprestimo
        assert limite >= 0
        if proprio < 800:
            assert limite == 0
        else:
            assert limite <= proprio

    @invariant()
    def valores_sempre_com_duas_casas(self):
        for valor in (self.conta.saldo, self.conta.saldo_emprestimo):
            assert valor == valor.quantize(CENTAVO)


TestContaMachine = ContaMachine.TestCase
TestContaMachine.settings = settings(max_examples=60, stateful_step_count=30, deadline=None)
