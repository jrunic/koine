"""#1385 — o índice de um escopo não desce na pasta-referências de outro escopo.

Casas sintéticas: nenhum nome real de pasta de mentorada.
"""
import os
import sys

import pytest

from koine import indice

REF = """---
title: Ref
description: {desc}
dominios: [tecnologia]
---

# Corpo
"""

ESCOPO = """---
type: escopo
nome: {nome}
pasta-referencias: abs:{pasta}
---

# {nome}
"""


def _ref(pasta, nome, desc="uma nota"):
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / nome).write_text(REF.format(desc=desc), encoding="utf-8")


def _escopo(home, slug, pasta):
    d = home / ".config" / "koine" / "escopos"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{slug}.md").write_text(ESCOPO.format(nome=slug, pasta=pasta), encoding="utf-8")


@pytest.fixture
def casa(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    refs = tmp_path / "refs"
    _ref(refs, "propria.md")
    return home, refs


def _entradas(refs):
    txt = (refs / "kn-indice-tecnologia.md").read_text(encoding="utf-8")
    return [l.split("`")[1] for l in txt.splitlines() if l.startswith("- `")]


def test_subpasta_que_e_pasta_de_outro_escopo_nao_entra(casa):
    home, refs = casa
    _ref(refs / "outra", "alheia.md")
    _escopo(home, "externo", refs / "outra")
    indice.gerar(str(refs), ["tecnologia"])
    assert _entradas(refs) == ["propria.md"]


def test_subpasta_comum_continua_entrando(casa):
    home, refs = casa
    _ref(refs / "comum", "dela.md")
    _escopo(home, "externo", refs.parent / "longe")
    indice.gerar(str(refs), ["tecnologia"])
    assert _entradas(refs) == ["comum/dela.md", "propria.md"]


def test_reserva_subpasta_com_indice_proprio_fica_de_fora_e_avisa(casa, capsys):
    home, refs = casa
    _ref(refs / "sub", "alheia.md")
    (refs / "sub" / "kn-indice-tecnologia.md").write_text("---\ntipo: indice\n---\n", encoding="utf-8")
    indice.gerar(str(refs), ["tecnologia"])
    assert _entradas(refs) == ["propria.md"]
    err = capsys.readouterr().err
    assert "sub" in err and "índice próprio" in err   # nunca em silêncio


def test_declaracao_que_nao_resolve_nao_esconde_nada(casa):
    home, refs = casa
    _ref(refs / "sub", "dela.md")
    _escopo(home, "quebrado", "/nao/existe/em/lugar/nenhum")
    d = home / ".config" / "koine" / "escopos"
    (d / "sem-pasta.md").write_text("---\ntype: escopo\nnome: x\n---\n", encoding="utf-8")
    (d / "torto.md").write_text("---\npasta-referencias: sem-prefixo\n---\n", encoding="utf-8")
    indice.gerar(str(refs), ["tecnologia"])
    assert _entradas(refs) == ["propria.md", "sub/dela.md"]


def test_mesma_pasta_em_dois_escopos_nao_se_esconde_a_si_mesma(casa):
    home, refs = casa
    _escopo(home, "um", refs)
    _escopo(home, "dois", refs)
    indice.gerar(str(refs), ["tecnologia"])
    assert _entradas(refs) == ["propria.md"]


def test_grafias_diferentes_da_mesma_pasta_sao_reconhecidas(casa):
    home, refs = casa
    _ref(refs / "outra", "alheia.md")
    _escopo(home, "externo", f"{refs}/x/../outra/")      # barra final e segmento ..
    indice.gerar(str(refs), ["tecnologia"])
    assert _entradas(refs) == ["propria.md"]


@pytest.mark.skipif(sys.platform == "win32", reason="link simbólico de diretório pede privilégio no Windows")
def test_pasta_redirecionada_por_link_e_reconhecida(casa, tmp_path):
    home, refs = casa
    _ref(refs / "outra", "alheia.md")
    atalho = tmp_path / "atalho-para-outra"          # o escopo declara o link, o disco tem a pasta real
    os.symlink(refs / "outra", atalho)
    _escopo(home, "externo", atalho)
    indice.gerar(str(refs), ["tecnologia"])
    assert _entradas(refs) == ["propria.md"]


def test_pasta_de_outro_escopo_acima_da_raiz_nao_afeta(casa):
    home, refs = casa
    _escopo(home, "pai", refs.parent)
    indice.gerar(str(refs), ["tecnologia"])
    assert _entradas(refs) == ["propria.md"]


def test_a_skill_do_modo_skills_carrega_a_mesma_regra():
    """A skill reimplementa a varredura em prosa (paridade declarada). Prosa não
    executa: este teste prende o TEXTO às duas regras do código, para que mexer
    numa sem a outra quebre aqui."""
    raiz = os.path.dirname(os.path.dirname(__file__))
    texto = open(os.path.join(raiz, "vault", "habilidades", "kn-12-prepara-contexto", "SKILL.md"),
                 encoding="utf-8").read()
    assert "Não desça" in texto
    assert "declarada por **outro** escopo" in texto
    assert "`kn-indice-*.md` próprio" in texto
    assert "não listada" in texto                      # a nota no próprio índice


# --- emendas do dev-10 (18/12/2026) --------------------------------------------

@pytest.mark.parametrize("valor", ["[home:x]", "123", "{a: b}"])
def test_escopo_de_outro_com_pasta_que_nao_e_texto_nao_derruba_o_indice(casa, valor):
    """Arquivo de escopo de terceiro é leitura acessória: campo malformado é ignorado,
    nunca derruba o launch de todas as pastas (regressão medida contra a base)."""
    home, refs = casa
    d = home / ".config" / "koine" / "escopos"
    d.mkdir(parents=True, exist_ok=True)
    (d / "torto.md").write_text(
        f"---\ntype: escopo\nnome: torto\npasta-referencias: {valor}\n---\n", encoding="utf-8")
    indice.gerar(str(refs), ["tecnologia"])
    assert _entradas(refs) == ["propria.md"]


def test_subpasta_pulada_por_declaracao_aparece_como_nota_no_proprio_indice(casa):
    """O agente enxerga o que foi pulado (o stderr pode não chegar em sessão remota)."""
    home, refs = casa
    _ref(refs / "outra", "alheia.md")
    _escopo(home, "externo", refs / "outra")
    indice.gerar(str(refs), ["tecnologia"])
    txt = (refs / "kn-indice-tecnologia.md").read_text(encoding="utf-8")
    assert "outra/" in txt and "outro escopo" in txt and "não listada" in txt
    assert _entradas(refs) == ["propria.md"]          # a nota não é uma entrada


def test_subpasta_pulada_pela_reserva_tambem_aparece_como_nota(casa):
    home, refs = casa
    _ref(refs / "sub", "alheia.md")
    (refs / "sub" / "kn-indice-tecnologia.md").write_text("x", encoding="utf-8")
    indice.gerar(str(refs), ["tecnologia"])
    txt = (refs / "kn-indice-tecnologia.md").read_text(encoding="utf-8")
    assert "sub/" in txt and "não listada" in txt


def test_sem_subpasta_pulada_nao_ha_nota(casa):
    home, refs = casa
    indice.gerar(str(refs), ["tecnologia"])
    assert "não listada" not in (refs / "kn-indice-tecnologia.md").read_text(encoding="utf-8")


def test_o_aviso_do_stderr_nao_repete_quando_a_nota_ja_esta_no_indice(casa, capsys):
    home, refs = casa
    _ref(refs / "sub", "alheia.md")
    (refs / "sub" / "kn-indice-tecnologia.md").write_text("x", encoding="utf-8")
    indice.gerar(str(refs), ["tecnologia"])
    primeiro = capsys.readouterr().err
    indice.gerar(str(refs), ["tecnologia"])
    segundo = capsys.readouterr().err
    assert "sub/" in primeiro and "sub/" not in segundo
