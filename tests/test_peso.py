"""#1702 — medida do peso por camada. Os limites vêm de `peso.LIMITES_KB`: o teste
nunca cola o número, para o ajuste fino da tabela medida não quebrar a suíte."""
import os

import pytest

from koine import peso
from koine.contexto import ContextoMontado

FM = "---\ntipo: x\n---\n"


def _arq(pasta, nome, corpo, fm=FM):
    p = pasta / nome
    p.write_text(fm + corpo, encoding="utf-8")
    return str(p)


def _kb(n):
    return "x" * (n * 1024)


def test_mede_o_corpo_sem_o_frontmatter(tmp_path):
    u = _arq(tmp_path, "u.md", "# Titulo\n" + "a" * 100)
    camadas = {c.nome: c for c in peso.medir(usuario=u)}
    assert camadas["Usuário"].bytes == len(("## Titulo\n" + "a" * 100).encode())


def test_camada_acima_do_limite_excede_e_abaixo_nao(tmp_path):
    grande = _arq(tmp_path, "a.md", _kb(peso.LIMITES_KB["Agente"] + 1))
    pequeno = _arq(tmp_path, "u.md", "curto")
    ex = peso.excessos(peso.medir(usuario=pequeno, agente=grande))
    assert [c.nome for c in ex] == ["Agente"]
    assert ex[0].limite == peso.LIMITES_KB["Agente"] * 1024


def test_exatamente_no_limite_nao_excede(tmp_path):
    p = _arq(tmp_path, "a.md", "", fm="")
    corpo = "y" * (peso.LIMITES_KB["Agente"] * 1024)
    (tmp_path / "a.md").write_text(corpo, encoding="utf-8")
    assert peso.excessos(peso.medir(agente=p)) == []


def test_koine_e_hermes_medem_mas_nunca_alertam(tmp_path):
    k = _arq(tmp_path, "KOINE.md", _kb(500))
    camadas = peso.medir(koine=k)
    assert camadas[0].nome == "Koine" and camadas[0].limite is None
    assert peso.excessos(camadas) == []


def test_referencias_somam_os_indices_com_a_dedup_do_render(tmp_path):
    IDX = "---\ntipo: indice\n---\n## Domínio\n\ns\n## Entradas\n\n- `a.md` — {d}\n- `b.md` — y\n"
    i1 = tmp_path / "kn-indice-um.md"
    i2 = tmp_path / "kn-indice-dois.md"
    i1.write_text(IDX.format(d="d" * 200), encoding="utf-8")
    i2.write_text(IDX.format(d="d" * 200), encoding="utf-8")        # as duas entradas repetem
    so_um = [c for c in peso.medir(indice_paths=[str(i1)]) if c.nome == "Referências"][0].bytes
    dois = [c for c in peso.medir(indice_paths=[str(i1), str(i2)]) if c.nome == "Referências"][0].bytes
    assert so_um < dois < 2 * so_um       # a segunda entra como referência cruzada, mais curta


def test_arquivo_ilegivel_ou_ausente_degrada_sem_excecao(tmp_path):
    ok = _arq(tmp_path, "u.md", "oi")
    camadas = peso.medir(usuario=ok, agente=str(tmp_path / "nao-existe.md"),
                         escopo=str(tmp_path))     # diretório no lugar de arquivo
    assert [c.nome for c in camadas] == ["Usuário"]


def test_de_cm_em_bootstrap_ignora_escopo_e_indices(tmp_path):
    e = _arq(tmp_path, "e.md", _kb(peso.LIMITES_KB["Escopo"] + 1))
    cm = ContextoMontado(bootstrap=True, escopo_path=e)
    assert "Escopo" not in [c.nome for c in peso.de_cm(cm)]


def test_de_cm_nunca_levanta(tmp_path):
    class Quebrado:
        def __getattr__(self, nome):
            raise RuntimeError("boom")
    assert peso.de_cm(Quebrado()) == []


# --- emendas do dev-10 (18/12/2026) --------------------------------------------

def test_agente_que_mora_no_vault_mede_mas_nao_alerta(tmp_path, monkeypatch):
    """O Hermes é o agente do vault instalado (somente leitura): mandar destilar o que o
    usuário não pode editar não tem remédio. O agente do USUÁRIO, na configuração, alerta."""
    vault = tmp_path / "vault"
    (vault / "agentes").mkdir(parents=True)
    monkeypatch.setattr("koine.paths.vault_dir", lambda: str(vault))
    hermes = _arq(vault / "agentes", "hermes.md", _kb(peso.LIMITES_KB["Agente"] + 5))
    do_usuario = _arq(tmp_path, "leia.md", _kb(peso.LIMITES_KB["Agente"] + 5))
    c_vault = [c for c in peso.medir(agente=hermes) if c.nome == "Agente"][0]
    c_user = [c for c in peso.medir(agente=do_usuario) if c.nome == "Agente"][0]
    assert c_vault.limite is None and not c_vault.excedeu
    assert c_user.limite is not None and c_user.excedeu


def test_pasta_irma_do_vault_com_o_mesmo_prefixo_nao_e_vault(tmp_path, monkeypatch):
    vault = tmp_path / "vault"
    irma = tmp_path / "vault-meu"
    vault.mkdir(); irma.mkdir()
    monkeypatch.setattr("koine.paths.vault_dir", lambda: str(vault))
    a = _arq(irma, "a.md", _kb(peso.LIMITES_KB["Agente"] + 5))
    assert [c for c in peso.medir(agente=a) if c.nome == "Agente"][0].excedeu
