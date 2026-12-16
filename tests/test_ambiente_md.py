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
