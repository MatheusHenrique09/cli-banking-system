# Contribuindo

## Ambiente

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pre-commit install
```

## Antes de abrir um PR

Tudo isto roda no CI; rode localmente para falhar rápido:

```bash
ruff check . && ruff format --check .
mypy
pytest --cov                     # exige 98% de cobertura
```

## Convenções

- **Dinheiro é `Decimal`**, nunca `float`. Entradas passam por `normalizar_valor`/`parse_valor`.
- **Regras de negócio não imprimem nem formatam texto**: lançam exceções de `erros.py` e devolvem
  `Transacao`. Mensagens, emojis e "R$" ficam em `apresentacao.py` / `moeda.py`.
- **Nunca registre** senha, hash, token CSRF ou e-mail completo em logs (use `mascarar_email` e `evento`).
- Mudou uma regra? Atualize a tabela do README **e** os testes de borda correspondentes.
- Toda correção de bug começa por um teste que falha.

## Testes

- Casos pontuais: `pytest` com `parametrize` e as fixtures de `tests/conftest.py`.
- Invariantes: adicione uma propriedade ou regra em `tests/test_propriedades.py` (hypothesis).
- Teste que nunca falha não protege nada: ao escrever um teste de segurança ou de concorrência,
  desligue a proteção de propósito e confirme que o teste quebra.
