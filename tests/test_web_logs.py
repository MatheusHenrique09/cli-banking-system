"""Logs estruturados da camada web: conteúdo útil, nada sensível, sem injeção."""

import logging
import re

import pytest

from cli_banking.web import _limpar_valor, create_app, mascarar_email

SENHA = "SenhaForte123"
EMAIL = "ana@email.com"


def token(cliente, url="/"):
    html = cliente.get(url).get_data(as_text=True)
    return re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)


def enviar(cliente, rota, dados, pagina_do_form="/"):
    return cliente.post(rota, data={**dados, "csrf_token": token(cliente, pagina_do_form)})


def cadastrar(cliente, email=EMAIL, senha=SENHA):
    return enviar(
        cliente, "/cadastrar", {"nome": "Ana", "email": email, "senha": senha, "confirmar": senha}
    )


@pytest.fixture(autouse=True)
def captura(caplog):
    caplog.set_level(logging.INFO, logger="cli_banking")
    return caplog


def eventos(caplog):
    return [r.getMessage() for r in caplog.records if r.name == "cli_banking.web"]


# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [
        ("ana@email.com", "a***@email.com"), ("A@x.org", "A***@x.org"),
        ("semarroba", "***"), ("", "***"), (None, "***"), ("@dominio.com", "***"),
    ],
)  # fmt: skip
def test_mascarar_email(entrada, esperado):
    assert mascarar_email(entrada) == esperado


@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [("simples", "simples"), ("a b\tc", "a_b_c"), ("linha1\nlinha2\r\n", "linha1_linha2_"),
     ("x\x00\x1b[31my", "x_[31my"), ("a" * 500, "a" * 80),
     ("evento=login_ok", "evento_login_ok"), ("a=b=c", "a_b_c")],
)  # fmt: skip
def test_limpar_valor(entrada, esperado):
    assert _limpar_valor(entrada) == esperado


def test_fluxo_gera_eventos_esperados(cliente, caplog):
    cadastrar(cliente)
    enviar(cliente, "/depositar", {"valor": "100"}, "/dashboard")
    enviar(cliente, "/depositar", {"valor": "nan"}, "/dashboard")
    enviar(cliente, "/sair", {}, "/dashboard")
    enviar(cliente, "/login", {"email": EMAIL, "senha": "errada123"})
    enviar(cliente, "/login", {"email": EMAIL, "senha": SENHA})

    texto = "\n".join(eventos(caplog))
    assert "evento=cadastro_ok conta=a***@email.com" in texto
    assert "evento=operacao_ok conta=a***@email.com tipo=DEPOSITO valor=100.00" in texto
    assert (
        "evento=operacao_recusada conta=a***@email.com rota=depositar erro=ValorInvalido" in texto
    )
    assert "evento=logout conta=a***@email.com" in texto
    assert "evento=login_falha ip=127.0.0.1 email=a***@email.com" in texto
    assert "evento=login_ok conta=a***@email.com" in texto


def test_bloqueios_e_alertas_sao_warning(cliente, caplog):
    cadastrar(cliente)
    enviar(cliente, "/sair", {}, "/dashboard")
    for _ in range(5):
        enviar(cliente, "/login", {"email": EMAIL, "senha": "errada123"})
    enviar(cliente, "/login", {"email": EMAIL, "senha": SENHA})  # bloqueado

    niveis = {
        r.getMessage().split()[0]: r.levelno for r in caplog.records if r.name == "cli_banking.web"
    }
    assert niveis["evento=login_falha"] == logging.WARNING
    assert niveis["evento=login_bloqueado"] == logging.WARNING


def test_saque_senha_incorreta_e_bloqueio_sao_registrados(cliente, caplog):
    cadastrar(cliente)
    enviar(cliente, "/depositar", {"valor": "100"}, "/dashboard")
    for _ in range(5):
        enviar(cliente, "/sacar", {"valor": "10", "senha": "errada123"}, "/dashboard")
    enviar(cliente, "/sacar", {"valor": "10", "senha": SENHA}, "/dashboard")
    texto = "\n".join(eventos(caplog))
    assert texto.count("evento=saque_senha_incorreta") == 5
    assert "evento=saque_bloqueado" in texto


def test_csrf_invalido_e_registrado(cliente, caplog):
    cliente.post(
        "/cadastrar", data={"nome": "Ana", "email": EMAIL, "senha": SENHA, "confirmar": SENHA}
    )
    assert any("evento=csrf_invalido" in m and "rota=/cadastrar" in m for m in eventos(caplog))


def test_nada_sensivel_vai_para_o_log(cliente, caplog):
    cadastrar(cliente)
    tk = token(cliente, "/dashboard")
    enviar(cliente, "/depositar", {"valor": "500"}, "/dashboard")
    enviar(cliente, "/sacar", {"valor": "10", "senha": SENHA}, "/dashboard")
    enviar(cliente, "/sacar", {"valor": "10", "senha": "OutraSenha9"}, "/dashboard")
    enviar(cliente, "/sair", {}, "/dashboard")
    enviar(cliente, "/login", {"email": EMAIL, "senha": "TentativaErrada1"})

    tudo = caplog.text
    for segredo in (SENHA, "OutraSenha9", "TentativaErrada1", "scrypt$", tk, EMAIL, "Ana"):
        assert segredo not in tudo, f"{segredo!r} vazou para o log"
    assert "a***@email.com" in tudo


@pytest.mark.parametrize(
    "email_malicioso",
    [
        "a@x.com\nevento=login_ok conta=admin",
        "a@x.com\r\nevento=login_ok conta=admin",
        "a@x.com evento=login_ok conta=admin",
        "a@x.com\x1b[2J\x00evento=login_ok",
    ],
)
def test_entrada_maliciosa_nao_forja_linhas_de_log(cliente, caplog, email_malicioso):
    enviar(cliente, "/login", {"email": email_malicioso, "senha": "qualquer1"})
    mensagens = eventos(caplog)
    assert mensagens, "o login falho deveria ter gerado um evento"
    for m in mensagens:
        assert "\n" not in m
        assert "\r" not in m
        assert "\x1b" not in m
        assert "\x00" not in m
        assert m.count("evento=") == 1
    assert not any(m.startswith("evento=login_ok") for m in mensagens)


def test_nivel_de_log_vem_do_ambiente(monkeypatch):
    monkeypatch.setenv("LOG_LEVEL", "ERROR")
    create_app({"SECRET_KEY": "x"})
    assert logging.getLogger("cli_banking").level == logging.ERROR
    monkeypatch.setenv("LOG_LEVEL", "valor-invalido")
    create_app({"SECRET_KEY": "x"})
    assert logging.getLogger("cli_banking").level == logging.INFO


def test_criar_app_varias_vezes_nao_duplica_handlers():
    for _ in range(3):
        create_app({"SECRET_KEY": "x"})
    assert len(logging.getLogger("cli_banking").handlers) == 1


# --------------------------------------------------------------------------- #
def test_saude_responde_ok_sem_sessao_e_com_cabecalhos(cliente):
    resp = cliente.get("/saude")
    assert resp.status_code == 200
    assert resp.get_json() == {"status": "ok"}
    assert "Set-Cookie" not in resp.headers
    assert resp.headers["X-Frame-Options"] == "DENY"
    assert resp.headers["Cache-Control"] == "no-store"
