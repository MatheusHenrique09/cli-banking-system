"""Interface de linha de comando (CLI) do sistema bancário.

Usa as mesmas regras (``Banco``/``ContaBancaria``) e a mesma leitura de valores
da interface web. Aqui ficam só entrada/saída de terminal.
"""

import os
import sys
from collections.abc import Callable
from decimal import Decimal
from getpass import getpass

from cli_banking.apresentacao import linha_extrato, mensagem_sucesso
from cli_banking.banco import Banco
from cli_banking.bank import MAX_EMPRESTIMOS, SALDO_MINIMO_EMPRESTIMO, ContaBancaria, Transacao
from cli_banking.erros import ErroBancario
from cli_banking.moeda import formatar_brl, parse_valor
from cli_banking.seguranca import validar_email, validar_nome, validar_senha

MAX_TENTATIVAS = 3


# --------------------------------------------------------------------------- #
# Entrada e saída
# --------------------------------------------------------------------------- #
def limpar_tela() -> None:
    """Limpa o terminal de acordo com o sistema operacional."""
    os.system("cls" if sys.platform == "win32" else "clear")  # noqa: S605  # comando constante, sem entrada do usuário


def pausar() -> None:
    """Pausa a execução até o usuário pressionar Enter."""
    input("\n🔄 Pressione Enter para continuar...")


def ler_valor(prompt: str) -> Decimal:
    """Lê um valor em R$ (aceita 1500, 1500.50, 1.500,50).

    Raises:
        ValorInvalido: texto inválido (tratado por quem chama, via ``tentar``).
    """
    return parse_valor(input(prompt))


def ler_opcao(prompt: str, minimo: int, maximo: int) -> int | None:
    """Lê um número de menu; devolve None (e avisa) se for inválido."""
    try:
        opcao = int(input(prompt))
    except ValueError:
        opcao = None
    if opcao is None or not minimo <= opcao <= maximo:
        print(f"\n⚠️ Entrada inválida! Digite um número entre {minimo} e {maximo}.")
        pausar()
        return None
    return opcao


def ler_validado(prompt: str, validar: Callable[[str], str | None], secreto: bool = False) -> str:
    """Repete a pergunta até o valor passar na validação (mostrando o motivo)."""
    while True:
        valor = getpass(prompt) if secreto else input(prompt).strip()
        erro = validar(valor)
        if not erro:
            return valor
        print(f"⚠️  {erro}\n")


def tentar(acao: Callable[[], Transacao]) -> bool:
    """Executa uma operação e imprime sucesso (✅) ou o motivo da recusa (❌)."""
    try:
        transacao = acao()
    except ErroBancario as erro:
        print(f"\n❌ {erro}")
        return False
    print(f"\n✅ {mensagem_sucesso(transacao)}")
    return True


# --------------------------------------------------------------------------- #
# Cadastro e login
# --------------------------------------------------------------------------- #
def cadastrar_conta(banco: Banco) -> ContaBancaria | None:
    """Cadastra uma conta nova. Devolve None se não concluir (nunca encerra o programa)."""
    limpar_tela()
    print("👋 ==== Bem-vindo ao nosso banco! ==== 👋\n")
    print("  == 📌 Cadastro de Conta == \n")

    nome = ler_validado("📝 Digite o seu nome: ", validar_nome)
    email = ler_validado("📧 Digite o email: ", validar_email)
    print("   (mínimo de 8 caracteres, com letras e números)")
    senha = ler_validado("🔑 Digite a senha: ", validar_senha, secreto=True)

    for tentativa in range(1, MAX_TENTATIVAS + 1):
        if getpass("🔄 Confirme a senha: ") == senha:
            break
        print(f"⚠️  As senhas devem ser iguais. Tentativa {tentativa}/{MAX_TENTATIVAS}.\n")
    else:
        print("\n❌ Não foi possível confirmar a senha. Cadastro cancelado.")
        pausar()
        return None

    try:
        conta = banco.cadastrar(nome, email, senha)
    except ErroBancario as erro:
        print(f"\n❌ {erro}")
        pausar()
        return None

    print("\n✅ Conta cadastrada com sucesso!")
    pausar()
    return conta


def login(banco: Banco) -> ContaBancaria | None:
    """Autentica um usuário (até 3 tentativas). Devolve a conta ou None."""
    for tentativa in range(1, MAX_TENTATIVAS + 1):
        limpar_tela()
        print("👋 ==== Bem-vindo ao nosso banco! ==== 👋\n")
        print(" == 🔐 Login de Usuário ==\n")
        email = input("📧 Digite o email: ").strip()
        senha = getpass("🔑 Digite a senha: ")

        try:
            conta = banco.autenticar(email, senha)
        except ErroBancario as erro:
            print(f"\n⚠️  {erro} Tentativa {tentativa}/{MAX_TENTATIVAS}.")
            pausar()
            continue

        print(f"\n✅ Bem-vindo de volta, {conta.titular}! Acesso concedido.")
        pausar()
        return conta

    print("\n❌ Limite de tentativas de login atingido.")
    pausar()
    return None


# --------------------------------------------------------------------------- #
# Operações da conta
# --------------------------------------------------------------------------- #
def pedir_senha_do_saque(conta: ContaBancaria) -> str | None:
    """Pede a senha (até 3 tentativas). Devolve a senha correta ou None."""
    print(f"🔒 {conta.titular}, digite a senha para realizar o saque!\n")
    for tentativa in range(1, MAX_TENTATIVAS + 1):
        senha = getpass("🔑 Senha: ")
        if conta.verificar_senha(senha):
            return senha
        print(f"❌ Senha incorreta. Tentativas restantes: {MAX_TENTATIVAS - tentativa}")
    return None


def fluxo_saque(conta: ContaBancaria) -> None:
    """Pede a senha e executa o saque."""
    limpar_tela()
    print("\n == 💵 Saque ==\n")
    if conta.saldo == 0:
        print("❌ Saldo insuficiente para realizar saque.")
        pausar()
        return

    senha = pedir_senha_do_saque(conta)
    if senha is not None:
        limpar_tela()
        print("\n 💸 == Caixa Eletrônico de Saque 💸 ==\n")
        print(f"🛑 Saldo Atual: {formatar_brl(conta.saldo)}")
        tentar(lambda: conta.sacar(ler_valor("\n💰 Digite o valor do saque: R$ "), senha))
    pausar()


def fluxo_deposito(conta: ContaBancaria) -> None:
    limpar_tela()
    print("\n == 💰 Depósito == \n")
    tentar(lambda: conta.depositar(ler_valor("💵 Digite o valor do depósito: R$ ")))
    pausar()


def fluxo_extrato(conta: ContaBancaria) -> None:
    limpar_tela()
    print("\n == 📜 Extrato Bancário == \n")
    print(f"👤 Titular: {conta.titular}")
    print(f"💰 Saldo atual: {formatar_brl(conta.saldo)}")
    print(f"📌 Empréstimos pendentes: {formatar_brl(conta.saldo_emprestimo)}\n")
    print("📊 Histórico de Transações:")

    if conta.extrato:
        for transacao in conta.extrato:
            print(f"  - {linha_extrato(transacao)}")
    else:
        print("  🚫 Nenhuma transação realizada.")
    pausar()


def fluxo_emprestimo(conta: ContaBancaria) -> None:
    limpar_tela()
    print("\n == 📌 Empréstimo Bancário == \n")
    print(" === 💳 Menu de Empréstimos 💳 ===\n")
    print("    1️⃣ - Solicitar empréstimo")
    print("    2️⃣ - Pagamento de empréstimos")
    print("    3️⃣ - Voltar\n")

    opcao = ler_opcao("👉 Digite a opção desejada: ", 1, 3)
    if opcao == 1:
        limite = conta.calcular_limite_emprestimo()
        limpar_tela()
        print(f"\n💡 Empréstimos em uso: {conta.qtd_emprestimos}/{MAX_EMPRESTIMOS}\n")
        print("=" * 40)
        print(f"💰 Valor máximo disponível: {formatar_brl(limite)}")
        print("=" * 40)
        if limite == 0:
            print(
                "\n❌ Saldo insuficiente para solicitar um empréstimo "
                f"(mínimo de {formatar_brl(SALDO_MINIMO_EMPRESTIMO)} de saldo próprio)."
            )
        else:
            tentar(
                lambda: conta.solicitar_emprestimo(
                    ler_valor("\n💵 Digite o valor do empréstimo: R$ ")
                )
            )
        pausar()
    elif opcao == 2:
        if conta.qtd_emprestimos == 0:
            print("\n❌ Nenhum empréstimo pendente.")
        else:
            print("=" * 40)
            print("📌 Empréstimos Pendentes")
            print(f"💰 Total devido: {formatar_brl(conta.saldo_emprestimo)}")
            print(f"💵 Saldo disponível em conta: {formatar_brl(conta.saldo)}")
            print("=" * 40)
            tentar(
                lambda: conta.pagar_emprestimo(ler_valor("\n💵 Digite o valor do pagamento: R$ "))
            )
        pausar()


def menu_da_conta(conta: ContaBancaria) -> None:
    """Menu principal de uma conta logada; retorna ao escolher "Sair da conta"."""
    while True:
        limpar_tela()
        print("💳 ---- Caixa Eletrônico ---- 💳\n")
        print(f"👤 {conta.titular}")
        print(f"💰 Saldo Atual: {formatar_brl(conta.saldo)}")
        print(f"📌 Limite de empréstimo: {formatar_brl(conta.calcular_limite_emprestimo())}\n")
        print("    1️⃣ - Saque")
        print("    2️⃣ - Depósito")
        print("    3️⃣ - Extrato")
        print("    4️⃣ - Empréstimo")
        print("    5️⃣ - Sair da conta\n")

        opcao = ler_opcao("👉 Digite a opção desejada: ", 1, 5)
        if opcao == 1:
            fluxo_saque(conta)
        elif opcao == 2:
            fluxo_deposito(conta)
        elif opcao == 3:
            fluxo_extrato(conta)
        elif opcao == 4:
            fluxo_emprestimo(conta)
        elif opcao == 5:
            return


def main() -> None:
    """Menu inicial: várias contas na mesma execução; Ctrl+C/Ctrl+D encerram com elegância."""
    banco = Banco()
    try:
        while True:
            limpar_tela()
            print("👋 ==== Bem-vindo ao nosso banco! ==== 👋\n")
            print("    1️⃣ - Entrar")
            print("    2️⃣ - Criar conta")
            print("    3️⃣ - Encerrar\n")

            opcao = ler_opcao("👉 Digite a opção desejada: ", 1, 3)
            conta: ContaBancaria | None = None
            if opcao == 1:
                conta = login(banco)
            elif opcao == 2:
                conta = cadastrar_conta(banco)
            elif opcao == 3:
                break
            if conta:
                menu_da_conta(conta)
    except (KeyboardInterrupt, EOFError):
        print()
    limpar_tela()
    print("👋 Obrigado por usar nosso banco! Saindo do programa...")


if __name__ == "__main__":
    main()
