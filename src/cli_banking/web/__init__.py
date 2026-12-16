"""Interface web (Flask) do CLI Banking System.

Reaproveita a mesma classe ContaBancaria de src/bank.py — nenhuma regra
de negócio é duplicada aqui. A conta fica em memória (sessão de demonstração),
igual ao comportamento do CLI.

Segurança aplicada nesta camada:
* CSRF em todos os POST (Flask-WTF) e logout via POST;
* SECRET_KEY obrigatória (variável de ambiente) e debug só por FLASK_DEBUG;
* cookies HttpOnly / SameSite=Lax / Secure e sessão que expira por inatividade;
* limite de tentativas de login e de saque (força bruta);
* política de senha e validação de e-mail/tamanhos no backend;
* cabeçalhos de segurança (CSP, X-Frame-Options, no-store...).

* logs estruturados (``evento=... chave=valor``) sem senhas, hashes ou tokens, com
  e-mail mascarado e valores sanitizados contra injeção de linhas de log.

Execução:  SECRET_KEY=... python -m cli_banking.web   (ou: flask --app cli_banking.web run)
Produção:  gunicorn "cli_banking.web:create_app()"
"""

import logging
import os
import re
import secrets
from collections.abc import Callable
from datetime import timedelta
from decimal import Decimal
from typing import Any

from flask import Flask, Response, flash, redirect, render_template, request, session, url_for
from flask.typing import ResponseReturnValue
from flask_wtf.csrf import CSRFError, CSRFProtect

from cli_banking.apresentacao import linha_extrato, mensagem_sucesso
from cli_banking.banco import Banco
from cli_banking.bank import MAX_EMPRESTIMOS, ContaBancaria, Transacao
from cli_banking.erros import ErroBancario, SenhaIncorreta
from cli_banking.moeda import formatar_brl, parse_valor
from cli_banking.seguranca import MAX_EMAIL, LimitadorTentativas, normalizar_email

csrf = CSRFProtect()
log = logging.getLogger("cli_banking.web")


def mascarar_email(email: str) -> str:
    """``ana@email.com`` -> ``a***@email.com`` (logs não guardam o e-mail inteiro)."""
    local, arroba, dominio = (email or "").partition("@")
    return f"{local[:1]}***@{dominio}" if arroba and local else "***"


def _limpar_valor(valor: object) -> str:
    """Evita injeção de log: sem espaços, quebras, controle nem ``=`` (assim ``evento=`` só
    aparece como chave verdadeira, nunca dentro de um valor); tamanho limitado."""
    texto = re.sub(r"[\s\x00-\x1f\x7f=]+", "_", str(valor))
    return texto[:80]


def evento(nivel: int, nome: str, **campos: object) -> None:
    """Registra ``evento=<nome> campo=valor ...`` (nunca passe senha/hash/token aqui)."""
    partes = [f"evento={nome}"] + [f"{k}={_limpar_valor(v)}" for k, v in campos.items()]
    log.log(nivel, " ".join(partes))


def _configurar_logs() -> None:
    """Handler de stderr uma única vez; nível por ``LOG_LEVEL`` (padrão INFO)."""
    raiz = logging.getLogger("cli_banking")
    if not raiz.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
        raiz.addHandler(handler)
    nivel = logging.getLevelName(os.environ.get("LOG_LEVEL", "INFO").upper())
    raiz.setLevel(nivel if isinstance(nivel, int) else logging.INFO)


def _env_bool(nome: str, padrao: bool = False) -> bool:
    valor = os.environ.get(nome)
    if valor is None:
        return padrao
    return valor.strip().lower() in {"1", "true", "yes", "on"}


def _mensagem_bloqueio(segundos: int) -> str:
    minutos = max(1, -(-segundos // 60))
    unidade = "minuto" if minutos == 1 else "minutos"
    return f"Muitas tentativas. Tente novamente em {minutos} {unidade}."


def create_app(config: dict[str, Any] | None = None) -> Flask:
    """Cria e configura a aplicação (application factory)."""
    app = Flask(__name__)
    debug = _env_bool("FLASK_DEBUG")
    _configurar_logs()

    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY"),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        # Em HTTP puro (desenvolvimento) o navegador descartaria o cookie Secure.
        SESSION_COOKIE_SECURE=_env_bool("COOKIE_SECURE", padrao=not debug),
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=15),
        MAX_CONTENT_LENGTH=16 * 1024,
        MAX_FORM_MEMORY_SIZE=16 * 1024,
        TENTATIVAS_MAX=5,
        TENTATIVAS_JANELA=300,
        MAX_CONTAS=1000,
    )
    if config:
        app.config.update(config)

    if not app.config.get("SECRET_KEY"):
        if debug:
            app.config["SECRET_KEY"] = secrets.token_hex(32)
            app.logger.warning(
                "SECRET_KEY não definida: usando chave temporária (modo debug). "
                "As sessões serão perdidas ao reiniciar."
            )
        else:
            raise RuntimeError(
                "Defina a variável de ambiente SECRET_KEY. "
                'Gere uma com: python -c "import secrets; print(secrets.token_hex(32))"'
            )

    csrf.init_app(app)

    # Repositório de contas em memória (demonstração).
    banco = Banco(max_contas=app.config["MAX_CONTAS"])
    limite_login = LimitadorTentativas(
        app.config["TENTATIVAS_MAX"], app.config["TENTATIVAS_JANELA"]
    )
    limite_saque = LimitadorTentativas(
        app.config["TENTATIVAS_MAX"], app.config["TENTATIVAS_JANELA"]
    )
    app.extensions["banco"] = banco
    app.extensions["limite_login"] = limite_login
    app.extensions["limite_saque"] = limite_saque

    def conta_atual() -> ContaBancaria | None:
        return banco.buscar(session.get("email"))

    def iniciar_sessao(conta: ContaBancaria) -> None:
        session.clear()  # descarta qualquer estado anterior (anti session fixation)
        session.permanent = True  # expira após PERMANENT_SESSION_LIFETIME inativo
        session["email"] = conta.email

    app.add_template_filter(formatar_brl, "brl")
    app.add_template_filter(linha_extrato, "linha_extrato")

    @app.context_processor
    def constantes_de_template() -> dict[str, int]:
        return {"max_emprestimos": MAX_EMPRESTIMOS}

    # ------------------------------------------------------------------ #
    # Cabeçalhos e erros
    # ------------------------------------------------------------------ #
    @app.after_request
    def cabecalhos_de_seguranca(resp: Response) -> Response:
        h = resp.headers
        h["Content-Security-Policy"] = (
            "default-src 'none'; style-src 'self'; img-src 'self' data:; "
            "form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
        )
        h["X-Content-Type-Options"] = "nosniff"
        h["X-Frame-Options"] = "DENY"
        h["Referrer-Policy"] = "no-referrer"
        h["Permissions-Policy"] = "geolocation=(), camera=(), microphone=()"
        h["Cross-Origin-Opener-Policy"] = "same-origin"
        if request.is_secure:
            h["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        if request.endpoint != "static":
            h["Cache-Control"] = "no-store"  # dados financeiros não ficam em cache
        return resp

    @app.errorhandler(CSRFError)
    def csrf_invalido(_erro: CSRFError) -> ResponseReturnValue:
        evento(logging.WARNING, "csrf_invalido", ip=request.remote_addr, rota=request.path)
        flash("Sua sessão expirou ou o formulário é inválido. Tente novamente.", "erro")
        return redirect(url_for("index"))

    @app.errorhandler(413)
    def requisicao_grande(_erro: Exception) -> ResponseReturnValue:
        return "Requisição grande demais.", 413

    # ------------------------------------------------------------------ #
    # Rotas
    # ------------------------------------------------------------------ #
    @app.route("/saude")
    def saude() -> ResponseReturnValue:
        """Verificação de saúde para balanceadores/contêineres (sem sessão, sem dados)."""
        return {"status": "ok"}

    @app.route("/")
    def index() -> ResponseReturnValue:
        if conta_atual():
            return redirect(url_for("dashboard"))
        return render_template("index.html", tem_conta=len(banco) > 0)

    @app.route("/cadastrar", methods=["POST"])
    def cadastrar() -> ResponseReturnValue:
        nome = request.form.get("nome", "").strip()
        email = request.form.get("email", "").strip()
        senha = request.form.get("senha", "")
        confirmar = request.form.get("confirmar", "")

        if senha != confirmar:
            evento(logging.INFO, "cadastro_recusado", motivo="SenhasDiferentes")
            flash("As senhas devem ser iguais.", "erro")
            return redirect(url_for("index"))
        try:
            conta = banco.cadastrar(nome, email, senha)
        except ErroBancario as erro:
            evento(
                logging.INFO,
                "cadastro_recusado",
                motivo=type(erro).__name__,
                email=mascarar_email(email),
            )
            flash(str(erro), "erro")
            return redirect(url_for("index"))

        evento(logging.INFO, "cadastro_ok", conta=mascarar_email(conta.email))
        iniciar_sessao(conta)
        flash(f"Conta cadastrada com sucesso! Bem-vindo, {conta.titular}.", "ok")
        return redirect(url_for("dashboard"))

    @app.route("/login", methods=["POST"])
    def login() -> ResponseReturnValue:
        email = normalizar_email(request.form.get("email", ""))[:MAX_EMAIL]
        senha = request.form.get("senha", "")
        chave_ip, chave_email = f"ip:{request.remote_addr}", f"email:{email}"

        espera = max(
            limite_login.segundos_restantes(chave_ip), limite_login.segundos_restantes(chave_email)
        )
        if espera:
            evento(logging.WARNING, "login_bloqueado", ip=request.remote_addr, segundos=espera)
            flash(_mensagem_bloqueio(espera), "erro")
            return redirect(url_for("index"))

        try:
            conta = banco.autenticar(email, senha)
        except ErroBancario as erro:
            limite_login.registrar_falha(chave_ip)
            limite_login.registrar_falha(chave_email)
            evento(
                logging.WARNING, "login_falha", ip=request.remote_addr, email=mascarar_email(email)
            )
            flash(str(erro), "erro")
            return redirect(url_for("index"))

        limite_login.limpar(chave_email)
        evento(logging.INFO, "login_ok", conta=mascarar_email(conta.email))
        iniciar_sessao(conta)
        flash(f"Bem-vindo de volta, {conta.titular}!", "ok")
        return redirect(url_for("dashboard"))

    @app.route("/sair", methods=["POST"])
    def sair() -> ResponseReturnValue:
        conta = conta_atual()
        if conta:
            evento(logging.INFO, "logout", conta=mascarar_email(conta.email))
        session.clear()
        return redirect(url_for("index"))

    @app.route("/dashboard")
    def dashboard() -> ResponseReturnValue:
        conta = conta_atual()
        if not conta:
            return redirect(url_for("index"))
        return render_template(
            "dashboard.html",
            conta=conta,
            limite=conta.calcular_limite_emprestimo(),
            extrato=reversed(conta.extrato),
        )

    def operacao(acao: Callable[[ContaBancaria, Decimal], Transacao]) -> ResponseReturnValue:
        """Executa uma operação financeira e converte o resultado em flash."""
        conta = conta_atual()
        if not conta:
            return redirect(url_for("index"))
        try:
            valor = parse_valor(request.form.get("valor", ""))
            transacao = acao(conta, valor)
        except ErroBancario as erro:
            evento(
                logging.INFO,
                "operacao_recusada",
                conta=mascarar_email(conta.email),
                rota=request.endpoint,
                erro=type(erro).__name__,
            )
            flash(str(erro), "erro")
        else:
            evento(
                logging.INFO,
                "operacao_ok",
                conta=mascarar_email(conta.email),
                tipo=transacao.tipo.name,
                valor=transacao.valor,
            )
            flash(mensagem_sucesso(transacao), "ok")
        return redirect(url_for("dashboard"))

    @app.route("/depositar", methods=["POST"])
    def depositar() -> ResponseReturnValue:
        return operacao(lambda c, v: c.depositar(v))

    @app.route("/sacar", methods=["POST"])
    def sacar() -> ResponseReturnValue:
        conta = conta_atual()
        if not conta:
            return redirect(url_for("index"))

        chave = f"saque:{conta.email}"
        espera = limite_saque.segundos_restantes(chave)
        if espera:
            evento(
                logging.WARNING,
                "saque_bloqueado",
                conta=mascarar_email(conta.email),
                segundos=espera,
            )
            flash(_mensagem_bloqueio(espera), "erro")
            return redirect(url_for("dashboard"))

        senha = request.form.get("senha", "")

        def sacar_com_limite(c: ContaBancaria, valor: Decimal) -> Transacao:
            try:
                transacao = c.sacar(valor, senha)
            except SenhaIncorreta:
                limite_saque.registrar_falha(chave)
                evento(logging.WARNING, "saque_senha_incorreta", conta=mascarar_email(c.email))
                raise
            except ErroBancario:
                limite_saque.limpar(chave)  # a senha estava certa
                raise
            limite_saque.limpar(chave)
            return transacao

        return operacao(sacar_com_limite)

    @app.route("/emprestimo", methods=["POST"])
    def emprestimo() -> ResponseReturnValue:
        return operacao(lambda c, v: c.solicitar_emprestimo(v))

    @app.route("/pagar-emprestimo", methods=["POST"])
    def pagar_emprestimo() -> ResponseReturnValue:
        return operacao(lambda c, v: c.pagar_emprestimo(v))

    return app
