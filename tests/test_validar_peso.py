"""#1702 — `koine validar` mostra o MESMO cálculo do launch, sem escrever nada."""
import hashlib
import os

from koine import cli, peso
from koine import validar as _validar


def _arvore(raiz):
    saida = {}
    for r, _, arqs in os.walk(raiz):
        for a in arqs:
            p = os.path.join(r, a)
            saida[p] = hashlib.sha256(open(p, "rb").read()).hexdigest()
    return saida


def _engorda_usuario(koine_home, kb):
    usuario = os.path.join(koine_home["cfg"], "teste.md")
    with open(usuario, "a", encoding="utf-8") as f:
        f.write("x" * (kb * 1024))


def test_validar_e_launch_chegam_ao_mesmo_tamanho_por_camada(koine_home, monkeypatch):
    monkeypatch.setenv("HOME", koine_home["home"])
    _engorda_usuario(koine_home, peso.LIMITES_KB["Usuário"] + 1)
    cm = cli._montar_cm("hermes", koine_home["trab"])        # o launch regenera o índice aqui
    do_launch = peso.de_cm(cm)
    do_validar = _validar.pesos_da_pasta(koine_home["trab"])
    assert do_launch and do_validar == do_launch
    assert [c.nome for c in peso.excessos(do_validar)] == ["Usuário"]


def test_validar_nao_escreve_nem_normaliza_o_disco(koine_home, monkeypatch, capsys):
    monkeypatch.setenv("HOME", koine_home["home"])
    # frontmatter torto de propósito: o launch o consertaria no disco (e faria .bak)
    ctx = os.path.join(koine_home["trab"], "CONTEXTO.md")
    open(ctx, "w", encoding="utf-8").write(
        "---\ntype: contexto\nescopo: fixture\ndominios: [tecnologia]\n"
        "descricao: Vendas B2B: metas\n---\n\n# Pasta\n")
    antes = _arvore(koine_home["home"])
    cli.main(["validar", koine_home["trab"]])
    assert _arvore(koine_home["home"]) == antes
    assert not [p for p in _arvore(koine_home["home"]) if p.endswith(".bak")]


def test_relatorio_marca_o_excesso_e_diz_que_mede_o_indice_em_disco(koine_home, monkeypatch, capsys):
    monkeypatch.setenv("HOME", koine_home["home"])
    _engorda_usuario(koine_home, peso.LIMITES_KB["Usuário"] + 1)
    cli.main(["validar", koine_home["trab"]])
    out = capsys.readouterr().out
    assert "Peso do contexto" in out
    assert "Usuário" in out and "acima da referência" in out
    assert "índices" in out and "em disco" in out


def test_sem_excesso_o_relatorio_diz_que_esta_tudo_dentro(koine_home, monkeypatch, capsys):
    monkeypatch.setenv("HOME", koine_home["home"])
    cli.main(["validar", koine_home["trab"]])
    out = capsys.readouterr().out
    assert "Peso do contexto" in out and "acima da referência" not in out


def test_o_excesso_de_peso_nao_muda_o_codigo_de_saida(koine_home, monkeypatch):
    monkeypatch.setenv("HOME", koine_home["home"])
    base = cli.main(["validar", koine_home["trab"]])
    _engorda_usuario(koine_home, peso.LIMITES_KB["Usuário"] + 1)
    assert cli.main(["validar", koine_home["trab"]]) == base
