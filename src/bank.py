"""Módulo de regras de negócio para o sistema bancário.

Este módulo define a classe ContaBancaria, responsável por gerenciar
saldos, validações de senha, depósitos, saques, extratos e a lógica
dinâmica de concessão e pagamento de empréstimos.
"""

from datetime import datetime
from typing import List, Tuple


class ContaBancaria:
    """Classe que representa uma conta bancária e suas operações financeiras."""

    def __init__(self, titular: str, email: str, senha: str) -> None:
        """Inicializa uma nova conta bancária.

        Args:
            titular (str): Nome do titular da conta.
            email (str): E-mail do titular para autenticação.
            senha (str): Senha de acesso do titular.
        """
        self.titular: str = titular
        self.email: str = email
        self.__senha: str = senha
        self.saldo: float = 0.0
        self.saldo_emprestimo: float = 0.0
        self.qtd_emprestimos: int = 0
        self.extrato: List[str] = []

    def verificar_senha(self, senha: str) -> bool:
        """Verifica se a senha fornecida corresponde à senha cadastrada.

        Args:
            senha (str): Senha a ser validada.

        Returns:
            bool: True se for válida, False caso contrário.
        """
        return self.__senha == senha

    def depositar(self, valor: float) -> Tuple[bool, str]:
        """Realiza um depósito na conta.

        Args:
            valor (float): Valor a ser depositado.

        Returns:
            Tuple[bool, str]: Status da operação e mensagem explicativa.
        """
        if valor <= 0:
            return False, "O valor do depósito deve ser maior que zero."

        self.saldo += valor
        data_str = datetime.now().strftime("%d/%m/%Y %H:%M")
        self.extrato.append(f"{data_str} - 📥 Depósito: +R$ {valor:.2f}")
        return True, f"Depósito de R$ {valor:.2f} realizado com sucesso!"

    def sacar(self, valor: float, senha_digitada: str) -> Tuple[bool, str]:
        """Realiza um saque caso a senha e o saldo estejam válidos.

        Args:
            valor (float): Valor a ser sacado.
            senha_digitada (str): Senha do titular para confirmação.

        Returns:
            Tuple[bool, str]: Status da operação e mensagem explicativa.
        """
        if not self.verificar_senha(senha_digitada):
            return False, "Senha incorreta."

        if valor <= 0:
            return False, "O valor do saque deve ser maior que zero."

        if valor > self.saldo:
            return False, "Saldo insuficiente para realizar o saque."

        self.saldo -= valor
        data_str = datetime.now().strftime("%d/%m/%Y %H:%M")
        self.extrato.append(f"{data_str} - 💸 Saque: -R$ {valor:.2f}")
        return True, f"Saque de R$ {valor:.2f} realizado com sucesso!"

    def calcular_limite_emprestimo(self) -> float:
        """Calcula o limite máximo de empréstimo disponível baseado no saldo.

        Returns:
            float: Limite permitido para solicitação de empréstimo.
        """
        if self.saldo < 800:
            return 0.0
        elif 800 <= self.saldo <= 1000:
            porcentagem = 0.10
        elif 1000 < self.saldo <= 2000:
            porcentagem = 0.30
        elif 2000 < self.saldo <= 4000:
            porcentagem = 0.50
        else:
            porcentagem = 1.00

        return self.saldo * porcentagem

    def solicitar_emprestimo(self, valor: float) -> Tuple[bool, str]:
        """Solicita um empréstimo bancário.

        Args:
            valor (float): Valor solicitado.

        Returns:
            Tuple[bool, str]: Status do pedido e mensagem explicativa.
        """
        if self.qtd_emprestimos >= 2:
            return False, "Você já atingiu o limite máximo de 2 empréstimos simultâneos."

        limite = self.calcular_limite_emprestimo()
        if limite == 0:
            return False, "Saldo insuficiente para solicitar empréstimo (mínimo R$ 800,00 de saldo)."

        if valor <= 0 or valor > limite:
            return False, f"Valor excede o limite permitido (Máximo disponível: R$ {limite:.2f})."

        self.saldo += valor
        self.saldo_emprestimo += valor
        self.qtd_emprestimos += 1
        data_str = datetime.now().strftime("%d/%m/%Y %H:%M")
        self.extrato.append(f"{data_str} - 💳 Empréstimo: +R$ {valor:.2f}")
        return True, f"Empréstimo de R$ {valor:.2f} aprovado e creditado na conta!"

    def pagar_emprestimo(self, valor: float) -> Tuple[bool, str]:
        """Efetua o pagamento parcial ou total da dívida de empréstimo.

        Args:
            valor (float): Valor a ser pago.

        Returns:
            Tuple[bool, str]: Status da transação e mensagem explicativa.
        """
        if self.saldo_emprestimo == 0:
            return False, "Você não possui empréstimos pendentes."

        if valor <= 0:
            return False, "O valor do pagamento deve ser maior que zero."

        if valor > self.saldo:
            return False, "Saldo insuficiente na conta para realizar este pagamento."

        if valor > self.saldo_emprestimo:
            return False, f"Valor maior que a dívida atual (Dívida total: R$ {self.saldo_emprestimo:.2f})."

        self.saldo -= valor
        self.saldo_emprestimo -= valor

        if self.saldo_emprestimo == 0:
            self.qtd_emprestimos = 0

        data_str = datetime.now().strftime("%d/%m/%Y %H:%M")
        self.extrato.append(f"{data_str} - 💳 Pagamento de Empréstimo: -R$ {valor:.2f}")
        return True, f"Pagamento de R$ {valor:.2f} realizado com sucesso!"