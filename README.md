# 💰 CLI Banking System

Sistema bancário em Python com **regras de negócio compartilhadas** entre uma interface de linha de
comando (CLI) e uma interface web (Flask): várias contas, depósito, saque com senha, extrato e
empréstimos — com foco em corretude de dinheiro, segurança e testes.

![Python 3.10–3.14](https://img.shields.io/badge/python-3.10%20%E2%80%93%203.14-blue)
![Licença MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-green)
![Ruff](https://img.shields.io/badge/lint-ruff-261230)
![mypy strict](https://img.shields.io/badge/tipos-mypy%20strict-2a6db2)
[![CI](https://github.com/MatheusHenrique09/cli-banking-system/actions/workflows/ci.yml/badge.svg)](https://github.com/MatheusHenrique09/cli-banking-system/actions/workflows/ci.yml)

## 🎬 Demonstração

![Sessão no terminal: depósito, saque e extrato](assets/demo-terminal.png)

> ⚠️ **Projeto educacional.** Os dados ficam **em memória** (somem ao reiniciar). Não use para
> dinheiro real. Veja [Limitações](#-limitações-e-próximos-passos).

## Sumário

[Funcionalidades](#-funcionalidades) · [Início rápido](#-início-rápido) · [Exemplo de uso](#-exemplo-de-uso-cli) ·
[Regras de negócio](#-regras-de-negócio) · [Arquitetura](#-arquitetura) · [Segurança](#-segurança) ·
[Configuração](#-configuração) · [Produção e Docker](#-produção-e-docker) · [Desenvolvimento](#-desenvolvimento) ·
[Limitações](#-limitações-e-próximos-passos)

---

## ⚙️ Funcionalidades

- 👥 **Várias contas** identificadas por e-mail (sem duplicados), cadastro e login
- 💵 **Depósito** e 💸 **saque** (confirmado por senha)
- 📜 **Extrato** com data, tipo, valor e **saldo após cada operação**
- 💳 **Empréstimos**: até 2 simultâneos, limite por faixa de saldo, pagamento parcial ou total
- 🖥️ **CLI** (menus, senha sem eco) e 🌐 **web** (Flask) usando exatamente as mesmas regras
- 🔐 Senha com hash **scrypt**, CSRF, limite de tentativas, cabeçalhos de segurança, logs sem dados sensíveis
- 🧪 Testes unitários, de **propriedade** (hypothesis), de concorrência, de CLI e de web

---

## 🚀 Início rápido

Requer **Python 3.10 ou superior**.

```bash
git clone https://github.com/MatheusHenrique09/cli-banking-system.git
cd cli-banking-system
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e .
```

### CLI

```bash
cli-banking            # ou: python -m cli_banking
```

### Web

```bash
# A SECRET_KEY é obrigatória (assina os cookies de sessão). Gere uma:
export SECRET_KEY=$(python -c "import secrets; print(secrets.token_hex(32))")
export COOKIE_SECURE=0          # só para desenvolvimento em HTTP; em produção use HTTPS

python -m cli_banking.web       # ou: flask --app cli_banking.web run
# abra http://127.0.0.1:5000
```

Sem `SECRET_KEY` a aplicação **se recusa a iniciar** (de propósito). Com `FLASK_DEBUG=1` ela usa uma
chave temporária e avisa no log.

---

## 📌 Exemplo de uso (CLI)

Saída real do programa:

```
💳 ---- Caixa Eletrônico ---- 💳

👤 Ana
💰 Saldo Atual: R$ 1.500,00
📌 Limite de empréstimo: R$ 450,00

    1️⃣ - Saque
    2️⃣ - Depósito
    3️⃣ - Extrato
    4️⃣ - Empréstimo
    5️⃣ - Sair da conta
```

```
 == 📜 Extrato Bancário ==

👤 Titular: Ana
💰 Saldo atual: R$ 1.800,00
📌 Empréstimos pendentes: R$ 300,00

📊 Histórico de Transações:
  - 15/12/2026 10:30 - 📥 Depósito: +R$ 1.500,00 (saldo R$ 1.500,00)
  - 15/12/2026 10:31 - 💳 Empréstimo: +R$ 300,00 (saldo R$ 1.800,00)
```

Várias contas convivem na mesma execução; valores aceitam `1500`, `1500.50`, `1.500,50` ou
`R$ 1.500,50`; `Ctrl+C` e fim de entrada encerram sem erro.

---

## 📐 Regras de negócio

- **Dinheiro** é sempre `Decimal` com 2 casas. São rejeitados: `NaN`, infinito, texto, booleanos,
  mais de 2 casas decimais e valores acima de R$ 1.000.000.000,00. Nada é arredondado em silêncio.
- **Empréstimos**: no máximo **2 simultâneos**; quitar um libera a vaga. Pagamentos abatem primeiro
  o empréstimo mais antigo.
- **Limite por empréstimo**, sobre o *saldo próprio* (saldo − dívida, para que dinheiro emprestado
  não aumente o próprio limite):

  | Saldo próprio         | Limite do empréstimo |
  |-----------------------|----------------------|
  | abaixo de R$ 800,00   | sem direito          |
  | R$ 800,00 a R$ 1.000,00 | 10%                |
  | até R$ 2.000,00       | 30%                  |
  | até R$ 4.000,00       | 50%                  |
  | acima de R$ 4.000,00  | 100%                 |

  (tetos inclusivos; o resultado é truncado para centavos)
- **Saque** pode usar dinheiro emprestado (é a finalidade do empréstimo) e exige a senha.
- **Web**: `1.500` é recusado por ser ambíguo (R$ 1,50 ou R$ 1.500?). Use `1500` ou `1.500,00`.

---

## 🏗️ Arquitetura

```
  cli.py (terminal)       web/ (Flask)            ← só entrada e saída
         \                   /
          apresentacao.py · moeda.py              ← texto e valores para a pessoa usuária
                  \         /
          banco.py ── bank.py ── erros.py         ← regras de negócio (sem I/O)
                    seguranca.py                  ← hash, validações, limitador
```

```
src/cli_banking/
├── cli.py            # CLI: menus, getpass, tratamento de Ctrl+C/EOF
├── banco.py          # Banco: várias contas, e-mails únicos, autenticação
├── bank.py           # ContaBancaria, Transacao, Emprestimo
├── erros.py          # Exceções de domínio (ErroBancario e subclasses)
├── moeda.py          # normalizar_valor, parse_valor, formatar_brl
├── apresentacao.py   # mensagens e linhas de extrato (emojis, datas)
├── seguranca.py      # scrypt, validações, LimitadorTentativas
└── web/              # create_app(), rotas, templates, CSS
tests/                # pytest + hypothesis
```

- **`Banco`** guarda as contas por e-mail normalizado, recusa duplicados e autentica (mesma
  mensagem e mesmo custo de tempo para e-mail inexistente e senha errada). Trocar a persistência
  (ex.: SQLite) significa reimplementar só esta classe.
- **`ContaBancaria`** é *thread-safe* (trava por conta: saques simultâneos não gastam o mesmo saldo
  duas vezes), expõe saldo, extrato e empréstimos **somente leitura** e aceita um relógio injetável.
- **`Transacao`** é imutável (data, tipo, valor, saldo após). Emojis e "R$" só existem na camada de
  apresentação.
- **Exceções de domínio** (`ValorInvalido`, `SaldoInsuficiente`, `SenhaIncorreta`, `EmprestimoNegado`,
  `PagamentoInvalido`, `ContaJaExiste`…): `str(erro)` é a mensagem pronta para exibir; operações
  bem-sucedidas devolvem a `Transacao`.

---

## 🔐 Segurança

| Proteção | Onde |
|---|---|
| Senha guardada só como **hash scrypt** com salt, comparada em tempo constante | `seguranca.py`, `bank.py` |
| Política de senha (8–128 caracteres, letras e números), validação de e-mail e limites de tamanho | `seguranca.py` |
| **CSRF** em todos os formulários (Flask-WTF); logout somente via `POST` | `web/` |
| **Limite de tentativas**: 5 falhas em 5 min bloqueiam login (por IP **e** por e-mail) e saque | `LimitadorTentativas` |
| `SECRET_KEY` obrigatória; `debug` só com `FLASK_DEBUG=1`; sessão limpa a cada login | `create_app()` |
| Cookies `HttpOnly`, `SameSite=Lax`, `Secure`; sessão expira após 15 min sem uso | `create_app()` |
| CSP restritiva, `X-Frame-Options`, `nosniff`, `Cache-Control: no-store`, HSTS em HTTPS | `after_request` |
| Corpo de requisição limitado a 16 KB; no máximo 1000 contas na demonstração | `create_app()` |
| **Logs** estruturados: e-mail mascarado, sem senha/hash/token, valores sanitizados contra injeção de linhas | `web/` |
| Auditoria de dependências (`pip-audit`) e verificações de segurança do `ruff` (regras `S`) no CI | `.github/workflows/ci.yml` |

Para reportar uma vulnerabilidade, veja [SECURITY.md](SECURITY.md).

---

## 🔧 Configuração

| Variável | Padrão | Descrição |
|---|---|---|
| `SECRET_KEY` | — (**obrigatória**) | Chave que assina os cookies de sessão |
| `FLASK_DEBUG` | `0` | `1` liga o debug (e permite chave temporária) |
| `COOKIE_SECURE` | `1` (`0` em debug) | `0` desliga o flag `Secure` para testar em HTTP |
| `LOG_LEVEL` | `INFO` | Nível dos logs (`DEBUG`, `INFO`, `WARNING`, `ERROR`) |

---

## 🐳 Produção e Docker

```bash
export SECRET_KEY=$(python -c "import secrets; print(secrets.token_hex(32))")
docker compose up --build        # http://127.0.0.1:8000  (COOKIE_SECURE=0 por padrão no compose)
```

Sem Docker: `pip install ".[prod]"` e
`gunicorn "cli_banking.web:create_app()" --workers 1 --threads 4`.

- **Um único worker, de propósito**: contas e limitador de tentativas vivem em memória do processo;
  vários processos teriam "bancos" diferentes. A concorrência vem das threads (a conta é *thread-safe*).
- Atrás de proxy reverso/HTTPS, configure `werkzeug.middleware.proxy_fix.ProxyFix` para que o limitador
  veja o IP real, e deixe `COOKIE_SECURE=1`.
- A imagem roda sem root, com sistema de arquivos somente leitura e `HEALTHCHECK` em `/saude`.

---

## 🧪 Desenvolvimento

```bash
pip install -e ".[dev]"          # ou, com versões fixadas: pip install -r requirements-dev.txt
pre-commit install               # roda ruff e mypy a cada commit

pytest                           # todos os testes
pytest --cov                     # com cobertura (mínimo de 98% definido no pyproject.toml)
pytest --hypothesis-profile=ci   # propriedades com 300 exemplos (padrão: 100)
ruff check . && ruff format --check .
mypy                             # modo strict
```

**Estratégia de testes**

| Tipo | O que garante |
|---|---|
| Unitários (`parametrize`) | faixas e bordas do limite, entradas inválidas (`NaN`, `inf`, 3 casas…), cada exceção |
| **Propriedade** (`hypothesis`) | para *qualquer* entrada: nunca levanta erro inesperado; ida e volta `formatar_brl`↔`parse_valor`; nunca arredonda em silêncio |
| **Máquina de estados** (`hypothesis`) | sequências aleatórias de operações: saldo nunca negativo, saldo = soma do extrato, dívida = emprestado − pago, operação recusada não altera a conta |
| Concorrência | saques/depósitos/empréstimos simultâneos e cadastros duplicados em paralelo |
| CLI | fluxos completos com `input`/`getpass` simulados, `Ctrl+C`, fim de entrada |
| Web | CSRF, bloqueio por IP/e-mail, sessão, cabeçalhos, cookies, várias contas isoladas, logs sem segredos |

O CI (GitHub Actions) roda lint, formatação, tipos, testes em **Python 3.10 a 3.14**, build do pacote
com instalação limpa, auditoria de dependências e build da imagem Docker.

---

## 🚧 Limitações e próximos passos

- Persistência: dados só em memória. Próximo passo natural: SQLite/SQLAlchemy atrás da classe `Banco`.
- O limitador de tentativas e as contas são por processo (ver *Produção*); para escalar, use Redis/banco.
- Sem recuperação de senha, verificação de e-mail ou autenticação em dois fatores.
- O cadastro revela se um e-mail já existe ("Já existe uma conta…") — escolha comum de usabilidade
  em demonstrações, mas que um produto real deve reavaliar.

---

## 🤝 Contribuindo, histórico e licença

[CONTRIBUTING.md](CONTRIBUTING.md) · [CHANGELOG.md](CHANGELOG.md) · [SECURITY.md](SECURITY.md) ·
licenciado sob a [MIT License](LICENSE).

Desenvolvido por [Matheus Henrique](https://github.com/MatheusHenrique09)
