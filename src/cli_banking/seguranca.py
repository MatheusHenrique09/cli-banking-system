"""Utilitários de segurança: hash de senha, validações e limite de tentativas.

Usa apenas a biblioteca padrão (``hashlib.scrypt``, ``hmac``, ``secrets``),
então vale tanto para o CLI quanto para a interface web.
"""

import base64
import binascii
import hashlib
import hmac
import re
import secrets
import threading
import time
from collections.abc import Callable

# --------------------------------------------------------------------------- #
# Limites de entrada
# --------------------------------------------------------------------------- #
MAX_NOME = 100
MAX_EMAIL = 254  # limite prático do RFC 5321
MIN_SENHA = 8
MAX_SENHA = 128  # evita DoS: scrypt com senha gigante é caro

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")


def validar_nome(nome: str) -> str | None:
    """Devolve uma mensagem de erro ou None se o nome for válido."""
    nome = (nome or "").strip()
    if not nome:
        return "Informe o nome."
    if len(nome) > MAX_NOME:
        return f"O nome deve ter no máximo {MAX_NOME} caracteres."
    return None


def validar_email(email: str) -> str | None:
    """Devolve uma mensagem de erro ou None se o e-mail tiver formato válido."""
    email = (email or "").strip()
    if not email:
        return "Informe o e-mail."
    if len(email) > MAX_EMAIL or not _EMAIL_RE.match(email):
        return "Digite um e-mail válido."
    return None


def validar_senha(senha: str) -> str | None:
    """Política mínima: 8 a 128 caracteres, com ao menos uma letra e um número."""
    senha = senha or ""
    if len(senha) < MIN_SENHA:
        return f"A senha deve ter pelo menos {MIN_SENHA} caracteres."
    if len(senha) > MAX_SENHA:
        return f"A senha deve ter no máximo {MAX_SENHA} caracteres."
    if not re.search(r"[A-Za-z]", senha) or not re.search(r"\d", senha):
        return "A senha deve conter letras e números."
    return None


def normalizar_email(email: str) -> str:
    """Padroniza o e-mail para comparação (sem espaços, em minúsculas)."""
    return (email or "").strip().casefold()


# --------------------------------------------------------------------------- #
# Hash de senha (scrypt)
# --------------------------------------------------------------------------- #
SCRYPT_N = 2**14
SCRYPT_R = 8
SCRYPT_P = 1
SCRYPT_DKLEN = 32
_PREFIXO = "scrypt"


def _scrypt(senha: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(senha.encode("utf-8"), salt=salt, n=n, r=r, p=p, dklen=SCRYPT_DKLEN)


def hash_senha(senha: str) -> str:
    """Gera o hash ``scrypt$n$r$p$salt$hash`` (salt aleatório por senha)."""
    salt = secrets.token_bytes(16)
    derivado = _scrypt(senha, salt, SCRYPT_N, SCRYPT_R, SCRYPT_P)
    return "$".join(
        [
            _PREFIXO,
            str(SCRYPT_N),
            str(SCRYPT_R),
            str(SCRYPT_P),
            base64.b64encode(salt).decode("ascii"),
            base64.b64encode(derivado).decode("ascii"),
        ]
    )


def verificar_hash(senha: str, armazenado: str) -> bool:
    """Confere ``senha`` contra o hash em tempo constante.

    Nunca levanta exceção: entradas inválidas simplesmente retornam False.
    """
    if not isinstance(senha, str) or len(senha) > MAX_SENHA:
        return False
    try:
        prefixo, n, r, p, salt_b64, hash_b64 = armazenado.split("$")
        if prefixo != _PREFIXO:
            return False
        salt = base64.b64decode(salt_b64, validate=True)
        esperado = base64.b64decode(hash_b64, validate=True)
        calculado = _scrypt(senha, salt, int(n), int(r), int(p))
    except (ValueError, binascii.Error, AttributeError, TypeError):
        return False
    return hmac.compare_digest(calculado, esperado)


_HASH_FALSO = hash_senha(secrets.token_hex(16))


def gastar_tempo_de_verificacao(senha: str) -> None:
    """Executa uma verificação inútil, para que "e-mail inexistente" demore o
    mesmo que "senha errada" e não revele quais contas existem."""
    verificar_hash(senha, _HASH_FALSO)


# --------------------------------------------------------------------------- #
# Limite de tentativas (força bruta)
# --------------------------------------------------------------------------- #
class LimitadorTentativas:
    """Bloqueia uma chave após ``max_falhas`` falhas dentro de ``janela`` s.

    Janela deslizante em memória (adequado a uma instância única). Em produção
    com vários processos, use um armazenamento compartilhado (ex.: Redis).
    """

    _MAX_CHAVES = 10_000

    def __init__(
        self,
        max_falhas: int = 5,
        janela: float = 300.0,
        relogio: Callable[[], float] = time.monotonic,
    ) -> None:
        self.max_falhas = max_falhas
        self.janela = janela
        self._relogio = relogio
        self._falhas: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def _recentes(self, chave: str, agora: float) -> list[float]:
        lista = [t for t in self._falhas.get(chave, []) if agora - t < self.janela]
        if lista:
            self._falhas[chave] = lista
        else:
            self._falhas.pop(chave, None)
        return lista

    def segundos_restantes(self, chave: str) -> int:
        """0 se a chave pode tentar; senão, segundos até o desbloqueio."""
        with self._lock:
            agora = self._relogio()
            recentes = self._recentes(chave, agora)
            if len(recentes) < self.max_falhas:
                return 0
            desbloqueio = recentes[-self.max_falhas] + self.janela
            return max(1, int(desbloqueio - agora + 0.999))

    def registrar_falha(self, chave: str) -> None:
        with self._lock:
            agora = self._relogio()
            if len(self._falhas) >= self._MAX_CHAVES:
                for k in list(self._falhas):
                    self._recentes(k, agora)
            self._falhas.setdefault(chave, []).append(agora)

    def limpar(self, chave: str) -> None:
        with self._lock:
            self._falhas.pop(chave, None)
