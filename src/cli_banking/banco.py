"""O ``Banco``: guarda várias contas, impede e-mails duplicados e autentica."""

import threading
from collections.abc import Callable
from datetime import datetime

from cli_banking.bank import ContaBancaria
from cli_banking.erros import ContaJaExiste, CredenciaisInvalidas, DadosInvalidos
from cli_banking.seguranca import (
    gastar_tempo_de_verificacao,
    normalizar_email,
    validar_email,
    validar_nome,
    validar_senha,
)


class Banco:
    """Repositório em memória de contas, identificadas pelo e-mail normalizado.

    É a única porta de entrada para criar e autenticar contas; CLI e web
    usam a mesma instância de regras. Trocar a persistência (ex.: SQLite)
    significa reimplementar esta classe, sem mexer nas telas.
    """

    def __init__(
        self,
        max_contas: int = 1000,
        relogio: Callable[[], datetime] = datetime.now,
    ) -> None:
        self.max_contas = max_contas
        self._relogio = relogio
        self._contas: dict[str, ContaBancaria] = {}
        self._lock = threading.Lock()

    def __len__(self) -> int:
        return len(self._contas)

    def __contains__(self, email: str) -> bool:
        return normalizar_email(email) in self._contas

    def buscar(self, email: str | None) -> ContaBancaria | None:
        """Devolve a conta do e-mail ou None (não verifica senha)."""
        if not email:
            return None
        return self._contas.get(normalizar_email(email))

    def cadastrar(self, titular: str, email: str, senha: str) -> ContaBancaria:
        """Cria uma conta nova.

        Raises:
            DadosInvalidos: nome/e-mail/senha fora da política ou banco cheio.
            ContaJaExiste: já existe conta com este e-mail.
        """
        erro = validar_nome(titular) or validar_email(email) or validar_senha(senha)
        if erro:
            raise DadosInvalidos(erro)

        chave = normalizar_email(email)
        self._checar_vaga(chave)
        # O hash (lento) é calculado fora da trava; a checagem é refeita ao inserir.
        conta = ContaBancaria(titular.strip(), chave, senha, relogio=self._relogio)
        with self._lock:
            self._checar_vaga(chave)
            self._contas[chave] = conta
        return conta

    def _checar_vaga(self, chave: str) -> None:
        if chave in self._contas:
            raise ContaJaExiste("Já existe uma conta com este e-mail.")
        if len(self._contas) >= self.max_contas:
            raise DadosInvalidos("Limite de contas desta demonstração atingido.")

    def autenticar(self, email: str, senha: str) -> ContaBancaria:
        """Devolve a conta se e-mail e senha conferem.

        Raises:
            CredenciaisInvalidas: mensagem única para e-mail inexistente e
                senha errada, com o mesmo custo de tempo nos dois casos.
        """
        conta = self.buscar(email)
        if conta is None:
            gastar_tempo_de_verificacao(senha)
            raise CredenciaisInvalidas("E-mail ou senha incorretos.")
        if not conta.verificar_senha(senha):
            raise CredenciaisInvalidas("E-mail ou senha incorretos.")
        return conta
