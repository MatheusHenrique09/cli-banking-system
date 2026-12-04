# 💰 CLI Banking System

Sistema bancário interativo em linha de comando (CLI) desenvolvido em Python com arquitetura modular, Programação Orientada a Objetos (POO), validações robustas e cobertura de testes unitários.

---

## 🛠️ Tecnologias Utilizadas

- **Python 3.x** - Linguagem principal
- **POO (Programação Orientada a Objetos)** - Arquitetura baseada em classes
- **unittest** - Framework de testes integrado
- **Arquitetura Modular** - Separação de responsabilidades (MVC simplificado)

---

## 📂 Estrutura do Projeto

```
cli-banking-system/
├── src/
│   ├── main.py        # Interface CLI e menu principal
│   └── bank.py        # Lógica bancária (Conta, Transações)
├── tests/
│   └── test_bank.py   # Testes unitários
├── LICENSE
└── README.md
```

---

## ⚙️ Funcionalidades

- ✅ **Criação de Contas:** Registro de novas contas bancárias
- 💵 **Depósito:** Adicionar saldo à conta
- 💸 **Saque:** Retirada de valores com validação de saldo
- 📊 **Consulta de Saldo:** Visualização do saldo atual
- 📜 **Extrato:** Histórico completo de transações
- 🔒 **Validações:** Verificações de segurança e integridade de dados
- 🧪 **Testes Automatizados:** Cobertura com `unittest`

---

## 🚀 Como Executar

### Pré-requisitos
- Python 3.7 ou superior

### Instalação e Execução

```bash
# Clone o repositório
git clone https://github.com/MatheusHenrique09/cli-banking-system.git
cd cli-banking-system

# Execute o sistema
python src/main.py
```

### Executar Testes

```bash
# Rodar todos os testes
python -m unittest discover tests

# Rodar teste específico
python -m unittest tests.test_bank
```

---

## 📌 Exemplo de Uso

```
=== Sistema Bancário CLI ===

1. Criar Conta
2. Depositar
3. Sacar
4. Consultar Saldo
5. Ver Extrato
0. Sair

Escolha uma opção: 1
Digite o nome do titular: João Silva
Número da conta: 12345
Conta criada com sucesso!
```

---

## 🏗️ Arquitetura

O sistema utiliza POO para modelar entidades do mundo real:

- **Classe `Conta`:** Representa uma conta bancária com saldo e histórico
- **Classe `Banco`:** Gerencia múltiplas contas e operações
- **Validações:** Tratamento de erros e validações de entrada
- **Testes Unitários:** Garantia de qualidade através de testes automatizados

---

## 📄 Licença

Este projeto está licenciado sob a [MIT License](LICENSE).

---

Desenvolvido por [Matheus Henrique](https://github.com/MatheusHenrique09)