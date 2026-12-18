"""Guia e explicação da destilação (#1704): o que os documentos prometem existe, e nada neles vaza dado de ninguém."""
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
GUIA = ROOT / "docs/guias/destilar-o-contexto.md"
EXPLICACAO = ROOT / "docs/explicacoes/por-que-contexto-grande-custa.md"
SKILL = ROOT / "vault/habilidades/kn-07-destila-contexto"

import casas_destilacao as cd  # noqa: E402

# só padrões GENÉRICOS moram no repo público: a lista de nomes (pessoas, clientes, máquinas, vocabulário interno) fica na
# varredura anti-vazamento da pasta de trabalho, rodada antes de todo push, para o repo não carregar o que ele proíbe
PROIBIDO = ["/home/", "/Users/", "C:\\Users"]
DATA_COMPLETA = re.compile(r"\b\d{2}/\d{2}/\d{4}\b")


def _texto(p):
    return p.read_text(encoding="utf-8")


def _ficha(texto):
    m = re.match(r"---\n(.*?)\n---\n", texto, re.S)
    assert m
    return dict(re.findall(r"^([\w-]+):\s*(.*)$", m.group(1), re.M))


@pytest.mark.parametrize("arq,tipo", [(GUIA, "guia"), (EXPLICACAO, "explicacao")])
def test_ficha_do_documento(arq, tipo):
    f = _ficha(_texto(arq))
    assert f["tipo"] == tipo and f["projeto"] == "koine" and f["escopo"] == "repo:koine"
    assert f["status"] in ("rascunho", "ativo") and f["plataforma"] == '"*"' and "tecnologia" in f["dominios"]


@pytest.mark.parametrize("arq", [GUIA, EXPLICACAO])
def test_documento_publico_nao_nomeia_ninguem(arq):
    texto = _texto(arq)
    for nome in PROIBIDO:
        assert nome not in texto, nome


@pytest.mark.parametrize("arq", [GUIA, EXPLICACAO])
def test_documento_publico_nao_tem_data_completa_de_trabalho_real(arq):
    """Exemplos usam data fictícia dentro de bloco de código; no texto corrido não há data de instalação real."""
    sem_codigo = re.sub(r"```.*?```", "", _texto(arq), flags=re.S)
    sem_codigo = re.sub(r"`[^`]*`", "", sem_codigo)
    assert not DATA_COMPLETA.findall(sem_codigo), DATA_COMPLETA.findall(sem_codigo)


@pytest.mark.parametrize("arq", [GUIA, EXPLICACAO])
def test_links_relativos_resolvem(arq):
    for alvo in re.findall(r"\]\(([^)#]+\.md)(?:#[^)]*)?\)", _texto(arq)):
        assert not alvo.startswith("http")
        assert (arq.parent / alvo).resolve().is_file(), alvo


def test_os_comandos_do_script_citados_no_guia_existem():
    script = SKILL / "koine_destilacao.py"
    ajuda = subprocess.run([sys.executable, str(script), "--help"], capture_output=True, text=True).stdout
    for cmd in set(re.findall(r"koine_destilacao\.py (\S+)", _texto(GUIA))):
        assert cmd in ajuda, cmd


def test_os_codigos_de_saida_da_tabela_sao_os_do_comando():
    from koine import troca
    texto = _texto(GUIA)
    esperado = {"13": troca.ORIGINAL_MUDOU, "14": troca.FICHA_ALTERADA, "15": troca.RELATORIO_VELHO,
                "16": troca.GATE_ABERTO, "12": troca.ALVO_PROIBIDO, "10": troca.FALHA_DE_ESCRITA}
    for codigo, valor in esperado.items():
        assert str(valor) == codigo
        assert re.search(rf"^\| {codigo} \|", texto, re.M), codigo
    assert "koine trocar preparar" in texto and "koine trocar aplicar" in texto


def test_o_relatorio_de_exemplo_do_guia_e_um_relatorio_valido(tmp_path):
    from koine import frontmatter  # noqa: F401  (garante o src no path)
    blocos = re.findall(r"```json\n(.*?)\n```", _texto(GUIA), re.S)
    rel = next(json.loads(b) for b in blocos if '"formato"' in b)
    h, pasta = cd.cria_casa(tmp_path)
    aud = tmp_path / "aud"
    import os
    env = {k: v for k, v in os.environ.items() if k not in ("PASEO_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME")}
    env.update(HOME=str(h), PYTHONPATH=str(ROOT / "src"))
    r = subprocess.run([sys.executable, "-m", "koine", "trocar", "preparar", pasta / "CONTEXTO.md", aud, "--tipo", "contexto"],
                       env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    marcador = json.loads((aud / "MANIFESTO.json").read_text())["marcador"]
    (aud / "destilado.md").write_text(cd.DESTILADO_CONTEXTO_BOM, encoding="utf-8")
    # o guia manda registrar a auditoria ANTES de o auditor rodar (o `auditar` faz isso sozinho; à mão, o `registrar`)
    r = subprocess.run([sys.executable, str(SKILL / "koine_destilacao.py"), "registrar", str(aud)], env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    rel["marcador"] = marcador
    (aud / "relatorio.json").write_text(json.dumps(rel), encoding="utf-8")
    r = subprocess.run([sys.executable, str(SKILL / "koine_destilacao.py"), "selar", str(aud)], env=env, capture_output=True, text=True)
    assert r.returncode == 24, r.stderr          # o exemplo tem um erro alto em aberto: o gate segura
    assert "inválido" not in r.stderr


def test_o_arquivo_de_cortes_do_guia_e_json_valido():
    blocos = re.findall(r"```json\n(.*?)\n```", _texto(GUIA), re.S)
    cortes = next(json.loads(b) for b in blocos if '"cortados"' in b)
    assert set(cortes) <= {"cortados", "novos"} and all(v.strip() for v in cortes["cortados"].values())


def test_guia_e_skill_se_citam():
    assert "/kn-07-destila-contexto" in _texto(GUIA)
    assert "destilar-o-contexto.md" in _texto(SKILL / "SKILL.md")
    assert "por-que-contexto-grande-custa.md" in _texto(SKILL / "SKILL.md")


def test_a_explicacao_cita_a_medicao_sem_identificar_a_instalacao():
    texto = _texto(EXPLICACAO)
    assert "Numa instalação real" in texto
    for kb in ("31 KB", "63 KB", "120 KB"):
        assert kb in texto
    assert not re.search(r"\b\d{2}/\d{2}/\d{4}\b", texto)       # sem datas


def test_catalogo_readme_changelog_e_guias_vizinhos_apontam_para_a_skill():
    assert "kn-07-destila-contexto" in _texto(ROOT / "docs/referencias/habilidades.md")
    assert "## `kn-07-destila-contexto`" in _texto(ROOT / "docs/referencias/habilidades.md")
    assert "/kn-07-destila-contexto" in _texto(ROOT / "README.md")
    assert "kn-07-destila-contexto" in _texto(ROOT / "CHANGELOG.md")
    assert "destilar-o-contexto.md" in _texto(ROOT / "docs/guias/onde-o-agente-grava-o-que-aprende.md")
    assert "kn-07-destila-contexto" in _texto(ROOT / "vault/habilidades/kn-06-transfere-conhecimento/SKILL.md")
    assert "kn-07-destila-contexto" in _texto(ROOT / "vault/habilidades/kn-12-prepara-contexto/SKILL.md")
