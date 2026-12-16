"""O `ambiente.md` (tema 3, memória da ferramenta) e o arquivo do usuário.

O arquivo do usuário é "o único `.md` na raiz da configuração". Medido em
16/12/2026: um `ambiente.md` criado ao lado dele fazia a camada do usuário sumir
sem erro. O nome fica reservado; o arquivo mora em `ambiente/ambiente.md`."""
import os

import pytest

from koine import agente, bootstrap, contexto, paths


def _cfg(tmp_path, *nomes):
    cfg = tmp_path / "cfg"
    cfg.mkdir()
    for n in nomes:
        (cfg / n).write_text("---\ntype: usuario\nnome: X\n---\n\n# X\n", encoding="utf-8")
    return str(cfg)


def test_md_de_usuario_exclui_o_nome_reservado(tmp_path):
    cfg = _cfg(tmp_path, "teste.md", "ambiente.md")
    assert paths.md_de_usuario(cfg) == ["teste.md"]


def test_o_nome_reservado_vale_em_qualquer_caixa(tmp_path):
    # Nome em maiúsculas e extensão minúscula: `Ambiente.MD` sairia pelo
    # `endswith(".md")` e não discriminaria o `lower()`.
    cfg = _cfg(tmp_path, "teste.md", "AMBIENTE.md")
    assert paths.md_de_usuario(cfg) == ["teste.md"]


def test_agente_usuario_path_sobrevive_ao_ambiente_na_raiz(tmp_path):
    cfg = _cfg(tmp_path, "teste.md", "ambiente.md")
    assert agente.usuario_path(cfg) == os.path.join(cfg, "teste.md")


def test_contexto_usuario_opcional_sobrevive_ao_ambiente_na_raiz(tmp_path):
    cfg = _cfg(tmp_path, "teste.md", "ambiente.md")
    assert contexto._achar_usuario_opcional(cfg) == os.path.join(cfg, "teste.md")


def test_contexto_usuario_estrito_sobrevive_ao_ambiente_na_raiz(tmp_path):
    cfg = _cfg(tmp_path, "teste.md", "ambiente.md")
    assert contexto._achar_usuario(cfg) == os.path.join(cfg, "teste.md")


def test_ambiente_sozinho_na_raiz_nao_conta_como_onboarding(tmp_path):
    cfg = _cfg(tmp_path, "ambiente.md")
    assert bootstrap.usuario_onboarded(cfg) is False


def test_dois_arquivos_de_usuario_continuam_ambiguos(tmp_path):
    # A regra do único `.md` não muda: só o nome reservado sai da contagem.
    cfg = _cfg(tmp_path, "ana.md", "bia.md")
    assert agente.usuario_path(cfg) == ""
    assert contexto._achar_usuario_opcional(cfg) == ""


def _resolver_com(tmp_path, monkeypatch, com_ambiente, modo="valida"):
    from tests.test_paseo_canal import _preparar_pasta_valida
    trab = _preparar_pasta_valida(tmp_path, monkeypatch)
    cfg = os.path.join(os.environ["HOME"], ".config", "koine")
    if com_ambiente:
        os.makedirs(os.path.join(cfg, "ambiente"))
        with open(os.path.join(cfg, "ambiente", "ambiente.md"), "w", encoding="utf-8") as f:
            f.write("---\ntype: ambiente\n---\n\nPython 3.11.\n")
    if modo == "sem_contexto":
        return contexto.resolver("", str(trab), sem_contexto=True), cfg
    if modo == "bootstrap":
        (trab / "CONTEXTO.md").write_text("---\nbootstrap: true\n---\n\n# B\n", encoding="utf-8")
    return contexto.resolver("", str(trab)), cfg


@pytest.mark.parametrize("modo", ["valida", "sem_contexto", "bootstrap"])
def test_resolver_preenche_ambiente_path_em_todos_os_ramos(modo, tmp_path, monkeypatch):
    # A camada é do usuário e vale em todo ramo que carrega o arquivo do usuário.
    cm, cfg = _resolver_com(tmp_path, monkeypatch, True, modo)
    assert cm.ambiente_path == os.path.join(cfg, "ambiente", "ambiente.md")


@pytest.mark.parametrize("modo", ["valida", "sem_contexto", "bootstrap"])
def test_resolver_deixa_ambiente_path_vazio_sem_o_arquivo(modo, tmp_path, monkeypatch):
    cm, _ = _resolver_com(tmp_path, monkeypatch, False, modo)
    assert cm.ambiente_path == ""


def test_resolver_nao_confunde_ambiente_na_raiz_com_o_da_subpasta(tmp_path, monkeypatch):
    # Um `ambiente.md` solto na raiz NÃO é a camada de ambiente (o lugar é a
    # subpasta), e também não derruba o arquivo do usuário.
    from tests.test_paseo_canal import _preparar_pasta_valida
    trab = _preparar_pasta_valida(tmp_path, monkeypatch)
    cfg = os.path.join(os.environ["HOME"], ".config", "koine")
    with open(os.path.join(cfg, "ambiente.md"), "w", encoding="utf-8") as f:
        f.write("---\ntype: ambiente\n---\n\nsolto\n")
    cm = contexto.resolver("", str(trab))
    assert cm.ambiente_path == ""
    assert cm.usuario_path == os.path.join(cfg, "teste.md")


from koine import adapters  # noqa: E402
from koine.contexto import ContextoMontado  # noqa: E402

MARCA = "AMBIENTE-PLANTADO-XYZ"


def _cm_com_ambiente(tmp_path):
    def w(n, t):
        p = str(tmp_path / n)
        with open(p, "w", encoding="utf-8") as f:
            f.write(t)
        return p
    return ContextoMontado(
        usuario_path=w("u.md", "# U\nx"), koine_path=w("k.md", "# K\nx"),
        agente_path=w("hermes.md", "# H\nx"), escopo_path=w("e.md", "# E\nx"),
        indice_paths=[w("kn-indice-tecnologia.md", "# I\nx")],
        contexto_path=w("CONTEXTO.md", "# C\nx"), pasta_abs=str(tmp_path),
        ambiente_path=w("ambiente-fonte.md", f"---\ntype: ambiente\n---\n\n{MARCA}\n"))


def _conteudos(lanc):
    return list(lanc.arquivos_externos.values()) + list(lanc.arquivos_working_dir.values())


@pytest.mark.parametrize("cliente", sorted(adapters.REGISTRY))
def test_todo_adapter_entrega_a_camada_de_ambiente_no_lancamento(cliente, tmp_path):
    lanc = adapters.get(cliente).renderizar(_cm_com_ambiente(tmp_path))
    assert any(MARCA in c for c in _conteudos(lanc)), cliente


@pytest.mark.parametrize("cliente", sorted(adapters.REGISTRY))
def test_todo_adapter_entrega_a_camada_de_ambiente_no_koine_gerar(cliente, tmp_path):
    _, conteudo = adapters.get(cliente).renderizar_para_pasta(_cm_com_ambiente(tmp_path))
    assert MARCA in conteudo, cliente


@pytest.mark.parametrize("cliente", sorted(adapters.REGISTRY))
def test_sem_ambiente_nenhum_adapter_entrega_a_marca(cliente, tmp_path):
    cm = _cm_com_ambiente(tmp_path)
    cm.ambiente_path = ""
    lanc = adapters.get(cliente).renderizar(cm)
    assert not any(MARCA in c for c in _conteudos(lanc)), cliente
