"""Exceções de domínio do sistema bancário.

Toda regra violada levanta uma subclasse de ``ErroBancario``; ``str(erro)`` é
a mensagem pronta para mostrar ao usuário. Assim a camada de regras não
devolve mais tuplas ``(bool, str)`` e CLI/web decidem como exibir o erro.
"""


class ErroBancario(Exception):
    """Base de todos os erros de regra de negócio."""


class ValorInvalido(ErroBancario, ValueError):
    """Valor monetário inválido (não numérico, não finito, <= 0, fora da faixa)."""


class SaldoInsuficiente(ErroBancario):
    """A conta não tem saldo para a operação."""


class SenhaIncorreta(ErroBancario):
    """Senha de confirmação não confere."""


class EmprestimoNegado(ErroBancario):
    """Pedido de empréstimo recusado (sem saldo mínimo, limite, quantidade)."""


class PagamentoInvalido(ErroBancario):
    """Pagamento de empréstimo recusado (sem dívida ou acima do devido)."""


class DadosInvalidos(ErroBancario):
    """Dados de cadastro inválidos (nome, e-mail, senha) ou limite de contas."""


class ContaJaExiste(ErroBancario):
    """Já existe uma conta com este e-mail."""


class CredenciaisInvalidas(ErroBancario):
    """E-mail ou senha incorretos (mensagem genérica, de propósito)."""
