"""Módulo de testes unitários para a classe ContaBancaria."""

import unittest
import sys
import os

# Adiciona o diretório 'src' ao caminho do Python para importação dos módulos
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../src")))

from bank import ContaBancaria


class TestContaBancaria(unittest.TestCase):
    """Testes para validar operações e regras de negócio da ContaBancaria."""

    def setUp(self) -> None:
        """Instância de conta criada antes de cada teste."""
        self.conta = ContaBancaria(
            titular="Matheus Henrique",
            email="matheus@email.com",
            senha="senhaSegura123"
        )

    def test_deposito_valido(self) -> None:
        """Garante que o depósito com valor positivo altera o saldo e registra o extrato."""
        sucesso, mensagem = self.conta.depositar(100.0)
        self.assertTrue(sucesso)
        self.assertEqual(self.conta.saldo, 100.0)
        self.assertIn("Depósito: +R$ 100.00", self.conta.extrato[0])

    def test_deposito_invalido(self) -> None:
        """Garante que depósitos com valor <= 0 sejam rejeitados."""
        sucesso, mensagem = self.conta.depositar(-50.0)
        self.assertFalse(sucesso)
        self.assertEqual(self.conta.saldo, 0.0)

    def test_saque_com_sucesso(self) -> None:
        """Valida se o saque é efetuado quando há saldo e a senha está correta."""
        self.conta.depositar(200.0)
        sucesso, mensagem = self.conta.sacar(50.0, "senhaSegura123")
        self.assertTrue(sucesso)
        self.assertEqual(self.conta.saldo, 150.0)

    def test_saque_senha_incorreta(self) -> None:
        """Garante a rejeição do saque ao informar senha errada."""
        self.conta.depositar(200.0)
        sucesso, mensagem = self.conta.sacar(50.0, "senhaErrada")
        self.assertFalse(sucesso)
        self.assertEqual(self.conta.saldo, 200.0)

    def test_saque_saldo_insuficiente(self) -> None:
        """Garante a rejeição do saque quando o valor é superior ao saldo."""
        self.conta.depositar(100.0)
        sucesso, mensagem = self.conta.sacar(150.0, "senhaSegura123")
        self.assertFalse(sucesso)
        self.assertEqual(self.conta.saldo, 100.0)

    def test_calculo_limite_emprestimo(self) -> None:
        """Testa as faixas de cálculo de empréstimo dinâmico."""
        # Abaixo de 800
        self.conta.depositar(500.0)
        self.assertEqual(self.conta.calcular_limite_emprestimo(), 0.0)

        # Entre 800 e 1000 (10%)
        self.conta.depositar(400.0) # Saldo: 900
        self.assertEqual(self.conta.calcular_limite_emprestimo(), 90.0)

    def test_limite_maximo_emprestimos(self) -> None:
        """Garante que o usuário não pode solicitar mais de 2 empréstimos simultâneos."""
        self.conta.depositar(5000.0)
        self.conta.solicitar_emprestimo(500.0)
        self.conta.solicitar_emprestimo(500.0)

        # Tentativa do 3º empréstimo
        sucesso, mensagem = self.conta.solicitar_emprestimo(500.0)
        self.assertFalse(sucesso)
        self.assertEqual(self.conta.qtd_emprestimos, 2)

    def test_pagamento_emprestimo_com_sucesso(self) -> None:
        """Valida a quitação parcial/total do empréstimo."""
        self.conta.depositar(2000.0)
        self.conta.solicitar_emprestimo(500.0) # Saldo: 2500, Empréstimo: 500

        sucesso, mensagem = self.conta.pagar_emprestimo(500.0)
        self.assertTrue(sucesso)
        self.assertEqual(self.conta.saldo_emprestimo, 0.0)
        self.assertEqual(self.conta.qtd_emprestimos, 0)


if __name__ == "__main__":
    unittest.main()