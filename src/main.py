"""Interface de linha de comando (CLI) do sistema bancário."""

import os
import sys
from bank import ContaBancaria


def limpar_tela() -> None:
    """Limpa o terminal de acordo com o sistema operacional."""
    os.system("cls" if sys.platform == "win32" else "clear")


def pausar() -> None:
    """Pausa a execução até o usuário pressionar Enter."""
    input("\n🔄 Pressione Enter para continuar...")


def cadastrar_conta() -> ContaBancaria:
    """Guia o usuário pelo cadastro inicial de conta."""
    limpar_tela()
    print("👋 ==== Bem-vindo ao nosso banco! ==== 👋\n")
    print("  == 📌 Cadastro de Conta == \n")

    nome = input("📝 Digite o seu nome: ").strip()
    limpar_tela()
    print(f"\n👋 Olá, {nome}! Seja bem-vindo ao nosso banco.\n")

    while True:
        print(" == 🔒 Cadastro de Segurança ==\n")
        print("=" * 30)
        email = input("📧 Digite o email: ").strip()
        senha = input("🔑 Digite a senha: ").strip()
        print("=" * 30)
        pausar()
        limpar_tela()

        for tentativa in range(1, 4):
            print(" == 🔒 Confirme a senha: == ")
            senha_confirmada = input("\n🔄 Senha: ").strip()

            if senha != senha_confirmada:
                limpar_tela()
                print(f"⚠️  As senhas devem ser iguais. Tentativa {tentativa}/3.\n")
            else:
                print("\n✅ Conta cadastrada com sucesso!")
                pausar()
                return ContaBancaria(titular=nome, email=email, senha=senha)

        print("\n❌ Limite de tentativas atingido. Encerrando programa...")
        sys.exit()


def login(conta: ContaBancaria) -> bool:
    """Realiza o processo de login do usuário cadastrado."""
    limpar_tela()
    for tentativa in range(1, 4):
        limpar_tela()
        print("👋 ==== Bem-vindo ao nosso banco! ==== 👋\n")
        print(" == 🔐 Login de Usuário ==\n")
        email_digitado = input("📧 Digite o email: ").strip()
        senha_digitada = input("🔑 Digite a senha: ").strip()

        if email_digitado == conta.email and conta.verificar_senha(senha_digitada):
            print(f"\n✅ Bem-vindo de volta, {conta.titular}! Acesso concedido.")
            pausar()
            return True
        else:
            print(f"\n⚠️  Email ou senha incorretos. Tentativa {tentativa}/3.")
            pausar()

    print("\n❌ Limite de tentativas de login atingido. Encerrando...")
    return False


def fluxo_saque(conta: ContaBancaria) -> None:
    """Executa o fluxo de interface do saque."""
    limpar_tela()
    print("\n == 💵 Saque ==\n")
    if conta.saldo == 0:
        print("❌ Saldo insuficiente para realizar saque.")
        pausar()
        return

    print(f"🔒 {conta.titular}, digite a senha para realizar o saque!\n")
    for tentativa in range(1, 4):
        senha_digitada = input("🔑 Senha: ").strip()
        if conta.verificar_senha(senha_digitada):
            try:
                limpar_tela()
                print("\n 💸 == Caixa Eletrônico de Saque 💸 ==\n")
                print(f"🛑 Saldo Atual: R$ {conta.saldo:.2f}")
                valor = float(input("\n💰 Digite o valor do saque: R$ "))
                
                sucesso, mensagem = conta.sacar(valor, senha_digitada)
                if sucesso:
                    print(f"\n✅ {mensagem}")
                else:
                    print(f"\n❌ {mensagem}")
                pausar()
                return
            except ValueError:
                print("\n⚠️ Entrada inválida! Digite um número válido.")
                pausar()
                return
        else:
            print(f"❌ Senha incorreta. Tentativas restantes: {3 - tentativa}")

    pausar()


def fluxo_deposito(conta: ContaBancaria) -> None:
    """Executa o fluxo de interface do depósito."""
    limpar_tela()
    print("\n == 💰 Depósito == \n")
    try:
        valor = float(input("💵 Digite o valor do depósito: R$ "))
        sucesso, mensagem = conta.depositar(valor)
        if sucesso:
            print(f"\n✅ {mensagem}")
        else:
            print(f"\n❌ {mensagem}")
    except ValueError:
        print("\n❌ Entrada inválida! Digite um número válido.")

    pausar()


def fluxo_extrato(conta: ContaBancaria) -> None:
    """Exibe o extrato e informações gerais da conta."""
    limpar_tela()
    print("\n == 📜 Extrato Bancário == \n")
    print(f"👤 Titular: {conta.titular}")
    print(f"💰 Saldo atual: R$ {conta.saldo:.2f}")
    print(f"📌 Empréstimos pendentes: R$ {conta.saldo_emprestimo:.2f}\n")
    print("📊 Histórico de Transações:")

    if conta.extrato:
        for transacao in conta.extrato:
            print(f"  - {transacao}")
    else:
        print("  🚫 Nenhuma transação realizada.")

    pausar()


def fluxo_emprestimo(conta: ContaBancaria) -> None:
    """Exibe o menu e lida com operações de empréstimo."""
    limpar_tela()
    print("\n == 📌 Empréstimo Bancário == \n")
    print(" === 💳 Menu de Empréstimos 💳 ===\n")
    print("    1️⃣ - Solicitar empréstimo")
    print("    2️⃣ - Pagamento de empréstimos")
    print("    3️⃣ - Voltar\n")

    try:
        opcao = int(input("👉 Digite a opção desejada: "))
    except ValueError:
        print("\n❌ Entrada inválida! Digite um número válido.")
        pausar()
        return

    if opcao == 1:
        limite = conta.calcular_limite_emprestimo()
        limpar_tela()
        print(f"\n💡 Limite de empréstimos utilizados: {conta.qtd_emprestimos}/2\n")
        print("=" * 40)
        print(f"💰 Valor máximo disponível: R$ {limite:.2f}")
        print("=" * 40)

        if limite == 0:
            print("\n❌ Saldo insuficiente para solicitar um empréstimo (mínimo de R$ 800,00 de saldo).")
            pausar()
            return

        try:
            valor = float(input("\n💵 Digite o valor do empréstimo: R$ "))
            sucesso, mensagem = conta.solicitar_emprestimo(valor)
            if sucesso:
                print(f"\n✅ {mensagem}")
            else:
                print(f"\n❌ {mensagem}")
        except ValueError:
            print("\n❌ Entrada inválida! Digite um número válido.")

        pausar()

    elif opcao == 2:
        if conta.saldo_emprestimo == 0:
            print("\n❌ Nenhum empréstimo pendente.")
            pausar()
            return

        try:
            print("=" * 40)
            print("📌 Empréstimos Pendentes")
            print(f"💰 Total devido: R$ {conta.saldo_emprestimo:.2f}")
            print(f"💵 Saldo disponível em conta: R$ {conta.saldo:.2f}")
            print("=" * 40)

            valor = float(input("\n💵 Digite o valor do pagamento: R$ "))
            sucesso, mensagem = conta.pagar_emprestimo(valor)
            if sucesso:
                print(f"\n✅ {mensagem}")
            else:
                print(f"\n❌ {mensagem}")
        except ValueError:
            print("\n❌ Entrada inválida! Digite um número válido.")

        pausar()


def main() -> None:
    """Fluxo principal de execução do sistema."""
    conta = cadastrar_conta()

    if not login(conta):
        return

    while True:
        limpar_tela()
        print("💳 ---- Caixa Eletrônico ---- 💳\n")
        print(f"💰 Saldo Atual: R$ {conta.saldo:.2f}\n")
        print("    1️⃣ - Saque")
        print("    2️⃣ - Depósito")
        print("    3️⃣ - Extrato")
        print("    4️⃣ - Empréstimo")
        print("    5️⃣ - Sair\n")

        try:
            opcao = int(input("👉 Digite a opção desejada: "))
        except ValueError:
            print("\n⚠️ Entrada inválida! Digite um número entre 1 e 5.")
            pausar()
            continue

        if opcao == 1:
            fluxo_saque(conta)
        elif opcao == 2:
            fluxo_deposito(conta)
        elif opcao == 3:
            fluxo_extrato(conta)
        elif opcao == 4:
            fluxo_emprestimo(conta)
        elif opcao == 5:
            limpar_tela()
            print("👋 Obrigado por usar nosso banco! Saindo do programa...")
            break
        else:
            print("\n⚠️ Opção inválida! Tente novamente.")
            pausar()


if __name__ == "__main__":
    main()