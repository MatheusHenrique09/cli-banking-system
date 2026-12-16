# Changelog

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/);
versionamento [SemVer](https://semver.org/lang/pt-BR/).

## [1.0.0] — 2026-12-15

Revisão completa do projeto original (CLI + web de uma conta única em memória).

### Corrigido
- `NaN` e `inf` eram aceitos como valor e corrompiam o saldo.
- Erros de `float` em dinheiro (pagar R$ 0,10 de R$ 0,30 deixava R$ 0,19999…).
- Limite de empréstimo crescia usando o próprio dinheiro emprestado.
- `qtd_emprestimos` só zerava quando **toda** a dívida era quitada; agora cada empréstimo é individual.
- Cadastro sobrescrevia a conta existente de qualquer pessoa.
- Saques simultâneos podiam gastar o mesmo saldo duas vezes.
- `1.500` na web virava R$ 1,50; agora é recusado por ser ambíguo.

### Segurança
- Senha com hash scrypt + salt (antes: texto puro), comparação em tempo constante.
- CSRF em todos os formulários; logout via `POST`.
- Limite de tentativas de login (por IP e por e-mail) e de saque.
- `SECRET_KEY` obrigatória (antes: valor fixo no código); `debug` só por variável de ambiente.
- Cookies `HttpOnly`/`SameSite`/`Secure`, sessão com expiração, cabeçalhos de segurança (CSP etc.).
- Política de senha, validação de e-mail e limites de tamanho no backend.
- Logs estruturados sem dados sensíveis e protegidos contra injeção de linhas.

### Adicionado
- Classe `Banco` (várias contas, e-mails únicos), `Transacao` imutável, exceções de domínio.
- Extrato com saldo após cada operação; valores no formato brasileiro (`R$ 1.500,50`).
- CLI com menu inicial (entrar/criar/encerrar), `getpass`, limite de empréstimo no menu.
- Rota `/saude`, `Dockerfile` (sem root, `HEALTHCHECK`), `docker-compose.yml`, gunicorn.
- Pacote instalável (`pyproject.toml`, layout `src/`, comando `cli-banking`).
- Testes de propriedade e de máquina de estados (hypothesis), de concorrência, de CLI e de web.
- CI (GitHub Actions), `pre-commit`, Dependabot, `ruff`, `mypy --strict`, cobertura mínima de 98%.

### Alterado
- **Quebra de compatibilidade:** `ContaBancaria` levanta exceções (`ErroBancario` e subclasses) em vez de
  devolver `(bool, str)`; operações com sucesso devolvem a `Transacao`.
- Saldo, extrato e empréstimos são somente leitura.
- Estrutura em pacote `cli_banking`; execução por `python -m cli_banking` / `cli-banking`.
- Python mínimo: **3.10** (versões anteriores já estão fora de suporte).
- Mensagens, emojis e formatação saíram das regras de negócio para `apresentacao.py` e `moeda.py`.
