"""Testes do CLI com entrada simulada (input/getpass)."""

import contextlib
import io
import os
import unittest
from unittest import mock

import pytest

from cli_banking import cli

SENHA = "senha123"


def rodar(entradas, senhas=()):
    """Executa cli.main() com ``input`` e ``getpass`` simulados.

    Devolve (saida, prompts_do_input, prompts_do_getpass).
    """
    prompts_input, prompts_getpass = [], []
    fila_input, fila_senha = iter(entradas), iter(senhas)

    def proximo(fila):
        try:
            return next(fila)
        except StopIteration:
            raise EOFError from None  # como o input() real quando a entrada acaba

    def falso_input(prompt: str = "") -> str:
        prompts_input.append(prompt)
        return proximo(fila_input)

    def falso_getpass(prompt: str = "") -> str:
        prompts_getpass.append(prompt)
        return proximo(fila_senha)

    saida = io.StringIO()
    with (
        mock.patch("builtins.input", falso_input),
        mock.patch("cli_banking.cli.getpass", falso_getpass),
        mock.patch("cli_banking.cli.limpar_tela"),
        contextlib.redirect_stdout(saida),
    ):
        cli.main()
    return saida.getvalue(), prompts_input, prompts_getpass


# Atalhos de roteiro -----------------------------------------------------------
CRIAR_ANA = ["2", "Ana", "ana@email.com", ""]  # menu, nome, e-mail, pausa final
SENHAS_ANA = [SENHA, SENHA]  # senha + confirmação


class TestCLI(unittest.TestCase):
    def test_fluxo_completo_com_formato_brasileiro(self) -> None:
        saida, _, _ = rodar(
            [*CRIAR_ANA, "2", "1.500,00", "", "4", "1", "100", "", "3", "", "5", "3"], SENHAS_ANA
        )
        assert "Conta cadastrada com sucesso!" in saida
        assert "Depósito de R$ 1.500,00 realizado com sucesso!" in saida
        assert "Empréstimo de R$ 100,00 aprovado" in saida
        assert "+R$ 1.500,00 (saldo R$ 1.500,00)" in saida
        assert "+R$ 100,00 (saldo R$ 1.600,00)" in saida
        assert "Obrigado por usar nosso banco" in saida

    def test_senhas_pedidas_com_getpass_e_nunca_com_input(self) -> None:
        _, prompts_input, prompts_getpass = rodar([*CRIAR_ANA, "5", "3"], SENHAS_ANA)
        assert len(prompts_getpass) == 2
        assert not [p for p in prompts_input if "senha" in p.lower()]

    def test_menu_mostra_saldo_e_limite_de_emprestimo(self) -> None:
        saida, _, _ = rodar([*CRIAR_ANA, "2", "2000", "", "5", "3"], SENHAS_ANA)
        assert "Limite de empréstimo: R$ 600,00" in saida

    def test_valores_invalidos_sao_recusados_sem_alterar_saldo(self) -> None:
        for texto in ("nan", "inf", "abc", "", "1.500", "-5", "0", "10,005"):
            with self.subTest(texto=texto):
                saida, _, _ = rodar([*CRIAR_ANA, "2", texto, "", "5", "3"], SENHAS_ANA)
                assert "❌" in saida
                assert "realizado com sucesso" not in saida
                assert saida.count("Saldo Atual: R$ 0,00") == 2

    def test_saque_exige_senha_e_funciona(self) -> None:
        saida, _, _ = rodar(
            [*CRIAR_ANA, "2", "500", "", "1", "100", "", "5", "3"], [*SENHAS_ANA, SENHA]
        )
        assert "Saque de R$ 100,00 realizado com sucesso!" in saida

    def test_saque_com_tres_senhas_erradas_volta_ao_menu(self) -> None:
        saida, _, _ = rodar(
            [*CRIAR_ANA, "2", "500", "", "1", "", "5", "3"], [*SENHAS_ANA, "x1", "x2", "x3"]
        )
        assert saida.count("Senha incorreta") == 3
        assert "Saque de" not in saida

    def test_opcao_de_menu_invalida(self) -> None:
        saida, _, _ = rodar(["abc", "", "9", "", "3"])
        assert saida.count("Entrada inválida") == 2

    def test_varias_contas_na_mesma_execucao(self) -> None:
        saida, _, _ = rodar(
            [*CRIAR_ANA, "2", "100", "", "5", "2", "Bia", "bia@email.com", "", "3", "", "5", "3"],
            SENHAS_ANA + SENHAS_ANA,
        )
        assert "Nenhuma transação realizada." in saida  # extrato da Bia está vazio
        assert saida.count("Conta cadastrada com sucesso!") == 2

    def test_email_duplicado_nao_sobrescreve_e_volta_ao_menu(self) -> None:
        saida, _, _ = rodar(
            [*CRIAR_ANA, "5", "2", "Intruso", "ANA@email.com", "", "3"], SENHAS_ANA + SENHAS_ANA
        )
        assert "Já existe uma conta com este e-mail." in saida
        assert "Obrigado por usar" in saida

    def test_senhas_diferentes_tres_vezes_cancela_sem_encerrar_o_programa(self) -> None:
        saida, _, _ = rodar(["2", "Ana", "ana@email.com", "", "3"], [SENHA, "x1", "x2", "x3"])
        assert "Cadastro cancelado" in saida
        assert "Obrigado por usar" in saida

    def test_cadastro_repete_a_pergunta_ate_ser_valido(self) -> None:
        saida, _, _ = rodar(
            ["2", "", "Ana", "ruim", "ana@email.com", "", "5", "3"],
            ["curta1", "somenteletras", SENHA, SENHA],
        )
        for aviso in (
            "Informe o nome.",
            "Digite um e-mail válido.",
            "pelo menos 8",
            "letras e números",
        ):
            assert aviso in saida
        assert "Conta cadastrada com sucesso!" in saida

    def test_login_apos_sair_da_conta(self) -> None:
        saida, _, _ = rodar(
            [*CRIAR_ANA, "5", "1", "ANA@email.com", "", "5", "3"], [*SENHAS_ANA, SENHA]
        )
        assert "Bem-vindo de volta, Ana!" in saida

    def test_tres_logins_errados_voltam_ao_menu_inicial(self) -> None:
        saida, _, _ = rodar(
            ["1", "a@a.com", "", "a@a.com", "", "a@a.com", "", "", "3"], ["x1", "x2", "x3"]
        )
        assert "Limite de tentativas de login atingido." in saida
        assert "Obrigado por usar" in saida

    def test_ctrl_c_encerra_com_elegancia(self) -> None:
        with (
            mock.patch("builtins.input", side_effect=KeyboardInterrupt),
            mock.patch("cli_banking.cli.limpar_tela"),
            contextlib.redirect_stdout(io.StringIO()) as saida,
        ):
            cli.main()
        assert "Obrigado por usar" in saida.getvalue()

    def test_eof_no_meio_do_cadastro_encerra_com_elegancia(self) -> None:
        saida, _, _ = rodar(["2", "Ana"])  # acaba a entrada no meio
        assert "Obrigado por usar" in saida

    def test_nenhuma_funcao_do_cli_chama_sys_exit(self) -> None:
        with open(cli.__file__, encoding="utf-8") as f:
            assert "sys.exit" not in f.read()


if __name__ == "__main__":
    unittest.main()


# --------------------------------------------------------------------------- #
# Fluxos de empréstimo, saque sem saldo, menus inválidos e pontos de entrada
# --------------------------------------------------------------------------- #
DEPOSITAR_2000 = ["2", "2000", ""]


def test_saque_sem_saldo_avisa_e_volta_ao_menu():
    saida, _, _ = rodar([*CRIAR_ANA, "1", "", "5", "3"], SENHAS_ANA)
    assert "Saldo insuficiente para realizar saque." in saida


def test_emprestimo_sem_saldo_minimo_explica_o_motivo():
    saida, _, _ = rodar([*CRIAR_ANA, "4", "1", "", "5", "3"], SENHAS_ANA)
    assert "Valor máximo disponível: R$ 0,00" in saida
    assert "Saldo insuficiente para solicitar um empréstimo" in saida
    assert "R$ 800,00" in saida


def test_pagamento_de_emprestimo_parcial_total_e_sem_divida():
    roteiro = [
        *CRIAR_ANA, *DEPOSITAR_2000,
        "4", "1", "300", "",    # pede R$ 300 (limite é R$ 600)
        "4", "2", "100", "",    # paga R$ 100 -> deve R$ 200
        "4", "2", "200", "",    # quita
        "4", "2", "",           # nada pendente
        "5", "3",
    ]  # fmt: skip
    saida, _, _ = rodar(roteiro, SENHAS_ANA)
    assert "Total devido: R$ 300,00" in saida
    assert "Pagamento de R$ 100,00 realizado com sucesso!" in saida
    assert "Total devido: R$ 200,00" in saida
    assert "Pagamento de R$ 200,00 realizado com sucesso!" in saida
    assert "Nenhum empréstimo pendente." in saida


def test_pagamento_maior_que_a_divida_e_recusado():
    roteiro = [*CRIAR_ANA, *DEPOSITAR_2000, "4", "1", "300", "", "4", "2", "999", "", "5", "3"]
    saida, _, _ = rodar(roteiro, SENHAS_ANA)
    assert "Valor maior que a dívida atual" in saida
    assert "Pagamento de R$ 999,00" not in saida


def test_voltar_do_menu_de_emprestimo_nao_faz_nada():
    saida, _, _ = rodar([*CRIAR_ANA, "4", "3", "5", "3"], SENHAS_ANA)
    assert "Obrigado por usar" in saida
    assert "❌" not in saida


@pytest.mark.parametrize(
    "roteiro",
    [["9", ""], ["4", "9", ""], ["4", "abc", ""]],
    ids=["menu-da-conta", "submenu-numero", "submenu-texto"],
)
def test_opcoes_invalidas_dentro_da_conta(roteiro):
    saida, _, _ = rodar([*CRIAR_ANA, *roteiro, "5", "3"], SENHAS_ANA)
    assert "Entrada inválida" in saida


@pytest.mark.parametrize(
    ("plataforma", "comando"), [("win32", "cls"), ("linux", "clear"), ("darwin", "clear")]
)
def test_limpar_tela_usa_o_comando_da_plataforma(plataforma, comando):
    with (
        mock.patch.object(cli.sys, "platform", plataforma),
        mock.patch.object(cli.os, "system") as sistema,
    ):
        cli.limpar_tela()
    sistema.assert_called_once_with(comando)


def test_python_m_cli_banking_encerra_com_elegancia_sem_entrada():
    import subprocess
    import sys

    resultado = subprocess.run(
        [sys.executable, "-m", "cli_banking"],
        input="",
        capture_output=True,
        text=True,
        timeout=60,
        env={**os.environ, "TERM": "dumb"},
    )
    assert resultado.returncode == 0
    assert "Obrigado por usar nosso banco" in resultado.stdout
    assert "Traceback" not in resultado.stderr


def test_modulo_principal_chama_main():
    import runpy

    with (
        mock.patch("builtins.input", side_effect=EOFError),
        mock.patch("os.system"),
        contextlib.redirect_stdout(io.StringIO()) as saida,
    ):
        runpy.run_module("cli_banking", run_name="__main__")
    assert "Obrigado por usar" in saida.getvalue()


def test_servidor_de_desenvolvimento_usa_localhost_e_debug_desligado(monkeypatch):
    import runpy

    monkeypatch.setenv("SECRET_KEY", "x" * 32)
    monkeypatch.delenv("FLASK_DEBUG", raising=False)
    with mock.patch("flask.Flask.run") as executar:
        runpy.run_module("cli_banking.web", run_name="__main__")
    executar.assert_called_once_with(host="127.0.0.1", port=5000, debug=False)
