"""Testes de integração da camada web (CSRF, bloqueio, cabeçalhos, cookies)."""

import os
import re
import unittest
from unittest import mock

import pytest

try:
    import flask
    import flask_wtf  # noqa: F401
except ImportError:  # pragma: no cover
    flask = None


SENHA = "SenhaForte123"
EMAIL = "ana@email.com"


@unittest.skipIf(flask is None, "Flask/Flask-WTF não instalados")
class BaseWeb(unittest.TestCase):
    def setUp(self) -> None:
        from cli_banking.web import create_app

        self.app = create_app(
            {"SECRET_KEY": "teste", "SESSION_COOKIE_SECURE": False, "TESTING": True}
        )
        self.c = self.app.test_client()
        self.relogio = mock.Mock(return_value=1000.0)
        for chave in ("limite_login", "limite_saque"):
            self.app.extensions[chave]._relogio = self.relogio

    # utilidades -------------------------------------------------------- #
    def token(self, url: str = "/") -> str:
        html = self.c.get(url).get_data(as_text=True)
        return re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)

    def post(self, url: str, dados: dict, pagina_do_form: str = "/", **kw):
        dados = {**dados, "csrf_token": self.token(pagina_do_form)}
        return self.c.post(url, data=dados, **kw)

    def cadastrar(self, **extra) -> None:
        dados = {"nome": "Ana", "email": EMAIL, "senha": SENHA, "confirmar": SENHA}
        dados.update(extra)
        self.post("/cadastrar", dados)

    def sair(self) -> None:
        self.post("/sair", {}, pagina_do_form="/dashboard")

    def mensagens(self, resp) -> str:
        return " ".join(
            re.findall(r'class="flash \w+"[^>]*>(.*?)</p>', resp.get_data(as_text=True))
        )

    @property
    def banco(self):
        return self.app.extensions["banco"]

    @property
    def conta(self):
        return self.banco.buscar(EMAIL)

    def novo_cliente(self):
        """Outro navegador (cookies separados) falando com o mesmo servidor."""
        return self.app.test_client()

    def cadastrar_em(self, cliente, nome: str, email: str, senha: str = SENHA):
        html = cliente.get("/").get_data(as_text=True)
        token = re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)
        return cliente.post(
            "/cadastrar",
            data={
                "nome": nome,
                "email": email,
                "senha": senha,
                "confirmar": senha,
                "csrf_token": token,
            },
            follow_redirects=True,
        )


class TestConfiguracao(BaseWeb):
    def test_secret_key_e_obrigatoria(self) -> None:
        from cli_banking.web import create_app

        with mock.patch.dict(os.environ, {}, clear=True), pytest.raises(RuntimeError):
            create_app()

    def test_secret_key_vem_do_ambiente(self) -> None:
        from cli_banking.web import create_app

        with mock.patch.dict(os.environ, {"SECRET_KEY": "abc"}, clear=True):
            assert create_app().config["SECRET_KEY"] == "abc"

    def test_debug_sem_chave_usa_chave_temporaria_aleatoria(self) -> None:
        from cli_banking.web import create_app

        with mock.patch.dict(os.environ, {"FLASK_DEBUG": "1"}, clear=True):
            a, b = create_app(), create_app()
        assert len(a.config["SECRET_KEY"]) == 64
        assert a.config["SECRET_KEY"] != b.config["SECRET_KEY"]
        assert not a.config["SESSION_COOKIE_SECURE"]

    def test_cookie_seguro_por_padrao_fora_do_debug(self) -> None:
        from cli_banking.web import create_app

        with mock.patch.dict(os.environ, {}, clear=True):
            app = create_app({"SECRET_KEY": "x"})
        assert app.config["SESSION_COOKIE_SECURE"]
        assert app.config["SESSION_COOKIE_HTTPONLY"]
        assert app.config["SESSION_COOKIE_SAMESITE"] == "Lax"

    def test_debug_nao_fica_ligado_por_padrao(self) -> None:
        assert not self.app.debug


class TestCSRF(BaseWeb):
    def test_post_sem_token_e_rejeitado(self) -> None:
        resp = self.c.post(
            "/cadastrar",
            data={"nome": "Ana", "email": EMAIL, "senha": SENHA, "confirmar": SENHA},
            follow_redirects=True,
        )
        assert self.conta is None
        assert "expirou" in self.mensagens(resp)

    def test_post_com_token_invalido_e_rejeitado(self) -> None:
        self.token()
        self.c.post(
            "/cadastrar",
            data={
                "nome": "Ana",
                "email": EMAIL,
                "senha": SENHA,
                "confirmar": SENHA,
                "csrf_token": "falso",
            },
        )
        assert self.conta is None

    def test_post_com_token_valido_funciona(self) -> None:
        self.cadastrar()
        assert self.conta is not None

    def test_operacoes_financeiras_exigem_token(self) -> None:
        self.cadastrar()
        for rota in ("/depositar", "/sacar", "/emprestimo", "/pagar-emprestimo"):
            with self.subTest(rota=rota):
                self.c.post(rota, data={"valor": "100", "senha": SENHA})
        assert self.conta.saldo == 0
        assert self.conta.extrato == ()

    def test_deposito_com_token_funciona(self) -> None:
        self.cadastrar()
        self.post("/depositar", {"valor": "100,00"}, pagina_do_form="/dashboard")
        assert self.conta.saldo == 100

    def test_todos_os_formularios_tem_token(self) -> None:
        self.cadastrar()
        html = self.c.get("/dashboard").get_data(as_text=True)
        assert html.count("<form") == html.count('name="csrf_token"')
        assert html.count("<form") >= 5


class TestLogout(BaseWeb):
    def test_get_nao_desloga(self) -> None:
        self.cadastrar()
        assert self.c.get("/sair").status_code == 405
        assert self.c.get("/dashboard").status_code == 200

    def test_post_sem_token_nao_desloga(self) -> None:
        self.cadastrar()
        self.c.post("/sair")
        assert self.c.get("/dashboard").status_code == 200

    def test_post_com_token_desloga(self) -> None:
        self.cadastrar()
        self.sair()
        assert self.c.get("/dashboard").status_code == 302

    def test_botao_sair_nao_e_link(self) -> None:
        self.cadastrar()
        assert 'href="/sair"' not in self.c.get("/dashboard").get_data(as_text=True)


class TestCadastro(BaseWeb):
    def test_rejeita_dados_invalidos(self) -> None:
        casos = {
            "senha curta": {"senha": "abc1", "confirmar": "abc1"},
            "senha sem numero": {"senha": "somenteletras", "confirmar": "somenteletras"},
            "senha sem letra": {"senha": "12345678", "confirmar": "12345678"},
            "senha enorme": {"senha": "a1" * 70, "confirmar": "a1" * 70},
            "senhas diferentes": {"confirmar": "Outra12345"},
            "email invalido": {"email": "naoemail"},
            "nome vazio": {"nome": "   "},
            "nome gigante": {"nome": "x" * 101},
        }
        for nome, extra in casos.items():
            with self.subTest(caso=nome):
                self.cadastrar(**extra)
                assert self.conta is None

    def test_email_e_normalizado(self) -> None:
        self.cadastrar(email="  ANA@Email.COM ")
        assert self.conta.email == EMAIL

    def test_senha_nao_fica_na_conta(self) -> None:
        self.cadastrar()
        assert SENHA not in repr(vars(self.conta))

    def test_corpo_gigante_e_recusado(self) -> None:
        self.token()
        resp = self.c.post("/cadastrar", data={"nome": "a" * 20000, "csrf_token": self.token()})
        assert resp.status_code == 413


class TestLogin(BaseWeb):
    def setUp(self) -> None:
        super().setUp()
        self.cadastrar()
        self.sair()

    def tentar(self, email: str = EMAIL, senha: str = SENHA):
        return self.post("/login", {"email": email, "senha": senha}, follow_redirects=True)

    def test_login_valido(self) -> None:
        assert "Bem-vindo de volta" in self.mensagens(self.tentar())

    def test_login_ignora_caixa_do_email(self) -> None:
        assert "Bem-vindo de volta" in self.mensagens(self.tentar(email="ANA@EMAIL.COM"))

    def test_mensagem_igual_para_senha_errada_e_email_inexistente(self) -> None:
        a = self.mensagens(self.tentar(senha="errada123"))
        b = self.mensagens(self.tentar(email="outro@email.com"))
        assert a == b
        assert "incorretos" in a

    def test_bloqueio_apos_5_falhas_mesmo_com_senha_certa(self) -> None:
        for _ in range(5):
            self.tentar(senha="errada123")
        assert "Muitas tentativas" in self.mensagens(self.tentar())
        assert self.c.get("/dashboard").status_code == 302

    def test_bloqueio_por_ip_quando_testa_varios_emails(self) -> None:
        """Credential stuffing: e-mails diferentes, mesmo IP."""
        for i in range(5):
            self.tentar(email=f"vitima{i}@email.com", senha="errada123")
        assert "Muitas tentativas" in self.mensagens(self.tentar())

    def test_bloqueio_por_email_vale_para_qualquer_ip(self) -> None:
        for _ in range(5):
            self.tentar(senha="errada123")
        outro_ip = self.post(
            "/login",
            {"email": EMAIL, "senha": SENHA},
            follow_redirects=True,
            environ_overrides={"REMOTE_ADDR": "10.9.8.7"},
        )
        assert "Muitas tentativas" in self.mensagens(outro_ip)

    def test_login_descarta_estado_anterior_da_sessao(self) -> None:
        with self.c.session_transaction() as sess:
            sess["plantado"] = "valor"
        self.tentar()
        with self.c.session_transaction() as sess:
            assert "plantado" not in sess
            assert sess["email"] == EMAIL

    def test_cadastro_tambem_descarta_estado_anterior(self) -> None:
        with self.c.session_transaction() as sess:
            sess["plantado"] = "valor"
        self.cadastrar_em(self.c, "Bia", "bia@email.com", "OutraSenha999")  # e-mail novo: sucesso
        with self.c.session_transaction() as sess:
            assert "plantado" not in sess
            assert sess["email"] == "bia@email.com"

    def test_desbloqueia_depois_da_janela(self) -> None:
        for _ in range(5):
            self.tentar(senha="errada123")
        self.relogio.return_value += 301
        assert "Bem-vindo de volta" in self.mensagens(self.tentar())

    def test_4_falhas_nao_bloqueiam(self) -> None:
        for _ in range(4):
            self.tentar(senha="errada123")
        assert "Bem-vindo de volta" in self.mensagens(self.tentar())

    def test_login_inicia_sessao_permanente_com_expiracao(self) -> None:
        self.tentar()
        cookie = list(self.c.get("/dashboard").headers.getlist("Set-Cookie"))
        # sessão permanente é renovada a cada requisição e carrega Expires
        assert any("Expires=" in h for h in cookie)


class TestSaque(BaseWeb):
    def setUp(self) -> None:
        super().setUp()
        self.cadastrar()
        self.post("/depositar", {"valor": "1000"}, pagina_do_form="/dashboard")

    def sacar(self, valor: str, senha: str):
        return self.post(
            "/sacar",
            {"valor": valor, "senha": senha},
            pagina_do_form="/dashboard",
            follow_redirects=True,
        )

    def test_saque_correto(self) -> None:
        self.sacar("100", SENHA)
        assert self.conta.saldo == 900

    def test_bloqueio_apos_5_senhas_erradas_no_saque(self) -> None:
        for _ in range(5):
            assert "Senha incorreta" in self.mensagens(self.sacar("10", "errada123"))
        assert "Muitas tentativas" in self.mensagens(self.sacar("10", SENHA))
        assert self.conta.saldo == 1000

    def test_valor_invalido_com_senha_certa_nao_conta_como_falha(self) -> None:
        for _ in range(10):
            self.sacar("nan", SENHA)
        assert (self.sacar("10", SENHA) and self.conta.saldo) == 990


class TestCabecalhos(BaseWeb):
    def test_cabecalhos_de_seguranca(self) -> None:
        h = self.c.get("/").headers
        assert "default-src 'none'" in h["Content-Security-Policy"]
        assert "frame-ancestors 'none'" in h["Content-Security-Policy"]
        assert h["X-Frame-Options"] == "DENY"
        assert h["X-Content-Type-Options"] == "nosniff"
        assert h["Referrer-Policy"] == "no-referrer"
        assert h["Cache-Control"] == "no-store"

    def test_estaticos_podem_usar_cache(self) -> None:
        assert self.c.get("/static/style.css").headers.get("Cache-Control") != "no-store"

    def test_hsts_apenas_em_https(self) -> None:
        assert "Strict-Transport-Security" not in self.c.get("/").headers
        https = self.c.get("/", base_url="https://localhost")
        assert "Strict-Transport-Security" in https.headers

    def test_nenhum_script_ou_estilo_inline(self) -> None:
        # A CSP bloqueia inline; as páginas não podem depender disso.
        self.cadastrar()
        for url in ("/", "/dashboard"):
            html = self.c.get(url).get_data(as_text=True)
            assert "<script" not in html
            assert "<style" not in html
            assert ' style="' not in html

    def test_cookie_de_sessao_tem_flags(self) -> None:
        from cli_banking.web import create_app

        app = create_app({"SECRET_KEY": "x", "SESSION_COOKIE_SECURE": True})
        cookie = app.test_client().get("/").headers["Set-Cookie"]
        for flag in ("HttpOnly", "Secure", "SameSite=Lax"):
            assert flag in cookie


class TestVariasContas(BaseWeb):
    """Fecha a lacuna da Parte 2: cadastro não pode sobrescrever nem invadir contas."""

    def test_cadastro_duplicado_nao_sobrescreve_a_conta(self) -> None:
        self.cadastrar()
        self.post("/depositar", {"valor": "100"}, pagina_do_form="/dashboard")

        intruso = self.novo_cliente()
        resp = self.cadastrar_em(intruso, "Intruso", EMAIL, senha="SenhaDoIntruso9")
        assert "Já existe uma conta" in self.mensagens(resp)
        assert intruso.get("/dashboard").status_code == 302  # não entrou

        assert self.conta.titular == "Ana"
        assert self.conta.saldo == 100
        assert self.conta.verificar_senha(SENHA)
        assert not self.conta.verificar_senha("SenhaDoIntruso9")

    def test_duplicado_com_caixa_diferente_tambem_e_recusado(self) -> None:
        self.cadastrar()
        resp = self.cadastrar_em(self.novo_cliente(), "Outro", "ANA@EMAIL.COM")
        assert "Já existe uma conta" in self.mensagens(resp)
        assert len(self.banco) == 1

    def test_duas_pessoas_veem_apenas_a_propria_conta(self) -> None:
        self.cadastrar()
        self.post("/depositar", {"valor": "100"}, pagina_do_form="/dashboard")

        bia = self.novo_cliente()
        self.cadastrar_em(bia, "Bia", "bia@email.com", "OutraSenha999")
        html = bia.get("/dashboard").get_data(as_text=True)
        assert "Olá, Bia" in html
        assert "R$ 0,00" in html
        assert "R$ 100,00" not in html
        assert "Ana" not in html

        html_ana = self.c.get("/dashboard").get_data(as_text=True)
        assert "Olá, Ana" in html_ana
        assert "R$ 100,00" in html_ana

    def test_operacao_de_uma_pessoa_nao_afeta_a_outra(self) -> None:
        self.cadastrar()
        bia = self.novo_cliente()
        self.cadastrar_em(bia, "Bia", "bia@email.com", "OutraSenha999")
        self.post("/depositar", {"valor": "250"}, pagina_do_form="/dashboard")
        assert self.conta.saldo == 250
        assert self.banco.buscar("bia@email.com").saldo == 0

    def test_sessao_apontando_para_conta_inexistente_nao_da_acesso(self) -> None:
        self.cadastrar()
        with self.c.session_transaction() as sess:
            sess["email"] = "fantasma@email.com"
        assert self.c.get("/dashboard").status_code == 302

    def test_login_na_conta_certa_apos_varios_cadastros(self) -> None:
        self.cadastrar()
        self.sair()
        self.cadastrar_em(self.c, "Bia", "bia@email.com", "OutraSenha999")
        self.sair()
        resp = self.post(
            "/login", {"email": "bia@email.com", "senha": "OutraSenha999"}, follow_redirects=True
        )
        assert "Bem-vindo de volta, Bia" in self.mensagens(resp)

    def test_limite_de_contas_da_demonstracao(self) -> None:
        from cli_banking.web import create_app

        app = create_app({"SECRET_KEY": "x", "SESSION_COOKIE_SECURE": False, "MAX_CONTAS": 1})
        primeira = self.cadastrar_em(app.test_client(), "A", "a@a.com")
        assert "Conta cadastrada com sucesso" in self.mensagens(primeira)

        segunda = self.cadastrar_em(app.test_client(), "B", "b@b.com")
        assert "Limite de contas" in self.mensagens(segunda)
        assert len(app.extensions["banco"]) == 1


class TestExibicao(BaseWeb):
    def test_valores_e_extrato_em_formato_brasileiro(self) -> None:
        self.cadastrar()
        self.post("/depositar", {"valor": "1.500,50"}, pagina_do_form="/dashboard")
        resp = self.post(
            "/sacar",
            {"valor": "500", "senha": SENHA},
            pagina_do_form="/dashboard",
            follow_redirects=True,
        )
        html = resp.get_data(as_text=True)
        assert "Saque de R$ 500,00 realizado com sucesso!" in self.mensagens(resp)
        assert "R$ 1.000,50" in html  # saldo
        assert "+R$ 1.500,50 (saldo R$ 1.500,50)" in html
        assert "-R$ 500,00 (saldo R$ 1.000,50)" in html
        assert html.index("Saque:") < html.index("Depósito:")  # mais recente primeiro
        assert "0/2 usados" in html

    def test_extrato_vazio(self) -> None:
        self.cadastrar()
        assert "Nenhuma transação realizada." in self.c.get("/dashboard").get_data(as_text=True)

    def test_mensagens_de_erro_do_dominio_chegam_ao_usuario(self) -> None:
        self.cadastrar()
        casos = [
            ("/depositar", {"valor": "nan"}, "número válido"),
            ("/depositar", {"valor": "0"}, "maior que zero"),
            ("/sacar", {"valor": "10", "senha": SENHA}, "Saldo insuficiente"),
            ("/emprestimo", {"valor": "10"}, "mínimo R$ 800,00"),
            ("/pagar-emprestimo", {"valor": "10"}, "não possui empréstimos"),
        ]
        for rota, dados, trecho in casos:
            with self.subTest(rota=rota):
                resp = self.post(rota, dados, pagina_do_form="/dashboard", follow_redirects=True)
                assert trecho in self.mensagens(resp)


class TestAcesso(BaseWeb):
    def test_rotas_protegidas_sem_login(self) -> None:
        assert self.c.get("/dashboard").status_code == 302
        token = self.token()
        for rota in ("/depositar", "/sacar", "/emprestimo", "/pagar-emprestimo"):
            with self.subTest(rota=rota):
                resp = self.c.post(rota, data={"valor": "10", "senha": "x", "csrf_token": token})
                assert resp.status_code == 302
                assert resp.headers["Location"].endswith("/")


if __name__ == "__main__":
    unittest.main()
