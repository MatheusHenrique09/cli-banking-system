"""Testes unitários de seguranca.py (hash, validações, limitador)."""

import pytest

from cli_banking.bank import ContaBancaria
from cli_banking.seguranca import (
    LimitadorTentativas,
    gastar_tempo_de_verificacao,
    hash_senha,
    normalizar_email,
    validar_email,
    validar_nome,
    validar_senha,
    verificar_hash,
)


class TestHashSenha:
    def test_hash_nao_contem_a_senha_e_tem_formato_esperado(self):
        h = hash_senha("segredo123")
        assert "segredo123" not in h
        assert len(h.split("$")) == 6
        assert h.startswith("scrypt$")

    def test_salt_aleatorio(self):
        assert hash_senha("igual1234") != hash_senha("igual1234")

    def test_verificacao(self):
        h = hash_senha("Correta123")
        assert verificar_hash("Correta123", h)
        assert not verificar_hash("correta123", h)
        assert not verificar_hash("", h)

    def test_unicode(self):
        assert verificar_hash("sênha🔑123", hash_senha("sênha🔑123"))

    @pytest.mark.parametrize("senha", [None, 123, b"bytes", "x" * 129], ids=repr)
    def test_senha_invalida_nunca_levanta_excecao(self, senha):
        assert not verificar_hash(senha, hash_senha("Correta123"))

    @pytest.mark.parametrize(
        "armazenado",
        [
            "", "abc", "scrypt$1$2", "md5$1$1$1$AA==$AA==", "scrypt$x$8$1$AA==$AA==",
            "scrypt$16384$8$1$!!$!!", None,
        ],
        ids=repr,
    )  # fmt: skip
    def test_hash_armazenado_invalido_nunca_levanta_excecao(self, armazenado):
        assert not verificar_hash("Correta123", armazenado)

    def test_hash_adulterado_e_recusado(self):
        partes = hash_senha("Correta123").split("$")
        partes[-1] = "AAAA" + partes[-1][4:]
        assert not verificar_hash("Correta123", "$".join(partes))

    def test_tempo_falso_nao_levanta(self):
        gastar_tempo_de_verificacao("qualquer")

    def test_conta_nao_guarda_senha_em_texto_puro(self):
        conta = ContaBancaria("Ana", "a@a.com", "Segredo12345")
        assert "Segredo12345" not in repr(vars(conta))
        assert conta.verificar_senha("Segredo12345")
        assert not conta.verificar_senha("Segredo1234")


class TestValidacoes:
    @pytest.mark.parametrize("senha", ["abcdefg1", "Senha123", "a1" * 64])
    def test_senha_valida(self, senha):
        assert validar_senha(senha) is None

    @pytest.mark.parametrize("senha", ["", "abc1", "abcdefgh", "12345678", "a1" * 65, None])
    def test_senha_invalida(self, senha):
        assert validar_senha(senha) is not None

    @pytest.mark.parametrize("email", ["a@b.co", "nome.sobrenome+tag@dominio.com.br"])
    def test_email_valido(self, email):
        assert validar_email(email) is None

    @pytest.mark.parametrize(
        "email",
        ["", "   ", "semarroba", "a@b", "a@b.", "a b@c.com", "@b.com", "a@@b.com",
         "x" * 250 + "@b.com", None],
        ids=lambda v: repr(v)[:20],
    )  # fmt: skip
    def test_email_invalido(self, email):
        assert validar_email(email) is not None

    def test_nome(self):
        assert validar_nome("Matheus") is None
        assert validar_nome("a" * 100) is None
        assert validar_nome("   ") is not None
        assert validar_nome("a" * 101) is not None

    def test_normalizar_email(self):
        assert normalizar_email("  Ana@Email.COM ") == "ana@email.com"


class Relogio:
    def __init__(self):
        self.t = 1000.0

    def __call__(self) -> float:
        return self.t


class TestLimitador:
    @pytest.fixture
    def relogio(self):
        return Relogio()

    @pytest.fixture
    def lim(self, relogio):
        return LimitadorTentativas(max_falhas=3, janela=60, relogio=relogio)

    def test_bloqueia_apos_max_falhas(self, lim):
        for _ in range(2):
            lim.registrar_falha("k")
        assert lim.segundos_restantes("k") == 0
        lim.registrar_falha("k")
        assert 0 < lim.segundos_restantes("k") <= 60

    def test_desbloqueia_apos_a_janela(self, lim, relogio):
        for _ in range(3):
            lim.registrar_falha("k")
        relogio.t += 59
        assert lim.segundos_restantes("k") > 0
        relogio.t += 2
        assert lim.segundos_restantes("k") == 0

    def test_chaves_sao_independentes(self, lim):
        for _ in range(3):
            lim.registrar_falha("a")
        assert lim.segundos_restantes("a") > 0
        assert lim.segundos_restantes("b") == 0

    def test_limpar(self, lim):
        for _ in range(3):
            lim.registrar_falha("k")
        lim.limpar("k")
        assert lim.segundos_restantes("k") == 0

    def test_falhas_antigas_nao_contam(self, lim, relogio):
        lim.registrar_falha("k")
        lim.registrar_falha("k")
        relogio.t += 61
        lim.registrar_falha("k")
        assert lim.segundos_restantes("k") == 0

    def test_janela_deslizante(self, lim, relogio):
        lim.registrar_falha("k")
        relogio.t += 30
        lim.registrar_falha("k")
        relogio.t += 10
        lim.registrar_falha("k")  # 3 falhas em 40 s
        assert lim.segundos_restantes("k") > 0
        relogio.t += 21  # a 1ª falha (t=0) expirou
        assert lim.segundos_restantes("k") == 0

    def test_limite_de_chaves_remove_as_expiradas(self, relogio):
        lim = LimitadorTentativas(max_falhas=3, janela=60, relogio=relogio)
        lim._MAX_CHAVES = 5
        for i in range(5):
            lim.registrar_falha(f"antiga{i}")
        relogio.t += 61
        lim.registrar_falha("nova")
        assert list(lim._falhas) == ["nova"]
