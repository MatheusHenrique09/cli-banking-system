"""Testes do Banco (várias contas, e-mails únicos, autenticação)."""

import threading
from decimal import Decimal

import pytest

from cli_banking.banco import Banco
from cli_banking.erros import ContaJaExiste, CredenciaisInvalidas, DadosInvalidos, ErroBancario

SENHA = "SenhaForte123"


def test_cadastrar_e_buscar(banco):
    conta = banco.cadastrar("  Ana  ", "ana@email.com", SENHA)
    assert conta.titular == "Ana"
    assert banco.buscar("ana@email.com") is conta
    assert len(banco) == 1
    assert "ana@email.com" in banco


def test_email_e_normalizado_em_todas_as_operacoes(banco):
    conta = banco.cadastrar("Ana", "  ANA@Email.COM ", SENHA)
    assert conta.email == "ana@email.com"
    assert banco.buscar("Ana@EMAIL.com") is conta
    assert "ANA@EMAIL.COM" in banco
    assert banco.autenticar("ANA@email.com", SENHA) is conta


@pytest.mark.parametrize("email", ["ana@email.com", "ANA@EMAIL.COM", " ana@email.com "])
def test_email_duplicado_nao_sobrescreve_a_conta(banco, email):
    original = banco.cadastrar("Ana", "ana@email.com", SENHA)
    original.depositar(500)
    with pytest.raises(ContaJaExiste):
        banco.cadastrar("Intruso", email, "OutraSenha999")
    assert banco.buscar("ana@email.com") is original
    assert original.saldo == Decimal("500.00")
    assert original.verificar_senha(SENHA)
    assert len(banco) == 1


@pytest.mark.parametrize(
    ("titular", "email", "senha"),
    [
        ("", "a@a.com", SENHA), ("x" * 101, "a@a.com", SENHA),
        ("Ana", "semarroba", SENHA), ("Ana", "", SENHA),
        ("Ana", "a@a.com", "curta1"), ("Ana", "a@a.com", "somenteletras"),
        ("Ana", "a@a.com", "12345678"), ("Ana", "a@a.com", "a1" * 65),
    ],
    ids=lambda v: str(v)[:12],
)  # fmt: skip
def test_dados_invalidos(banco, titular, email, senha):
    with pytest.raises(DadosInvalidos):
        banco.cadastrar(titular, email, senha)
    assert len(banco) == 0


def test_contas_sao_independentes(banco):
    a = banco.cadastrar("Ana", "ana@email.com", SENHA)
    b = banco.cadastrar("Bia", "bia@email.com", "OutraSenha999")
    a.depositar(100)
    assert a.saldo == Decimal("100.00")
    assert b.saldo == Decimal("0.00")
    assert b.extrato == ()
    assert not b.verificar_senha(SENHA)


def test_limite_de_contas():
    banco = Banco(max_contas=2)
    banco.cadastrar("A", "a@a.com", SENHA)
    banco.cadastrar("B", "b@b.com", SENHA)
    with pytest.raises(DadosInvalidos, match="Limite de contas"):
        banco.cadastrar("C", "c@c.com", SENHA)


def test_autenticar(banco):
    conta = banco.cadastrar("Ana", "ana@email.com", SENHA)
    assert banco.autenticar("ana@email.com", SENHA) is conta


def test_credenciais_invalidas_tem_mensagem_unica(banco):
    banco.cadastrar("Ana", "ana@email.com", SENHA)
    casos = [
        ("ana@email.com", "errada123"), ("naoexiste@email.com", SENHA),
        ("", ""), ("ana@email.com", ""),
    ]  # fmt: skip
    mensagens = set()
    for email, senha in casos:
        with pytest.raises(CredenciaisInvalidas) as excinfo:
            banco.autenticar(email, senha)
        mensagens.add(str(excinfo.value))
    assert len(mensagens) == 1


@pytest.mark.parametrize("entrada", [None, "", "   ", "nao@existe.com"], ids=repr)
def test_buscar_entradas_estranhas(banco, entrada):
    assert banco.buscar(entrada) is None


def test_cadastros_simultaneos_do_mesmo_email_criam_uma_so_conta(banco):
    resultados = []
    barreira = threading.Barrier(8)

    def tentar(i: int) -> None:
        barreira.wait()
        try:
            banco.cadastrar(f"Pessoa {i}", "mesmo@email.com", SENHA)
            resultados.append("ok")
        except ErroBancario as erro:
            resultados.append(type(erro).__name__)

    threads = [threading.Thread(target=tentar, args=(i,)) for i in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert resultados.count("ok") == 1
    assert resultados.count("ContaJaExiste") == 7
    assert len(banco) == 1
