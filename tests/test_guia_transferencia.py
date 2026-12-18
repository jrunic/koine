"""Guia de transferência (#1686): o script embutido no guia roda e prova cada critério numa bancada sintética.
Em validação do plano, KOINE_TRANSF_SCRIPT aponta o arquivo; no repo, o teste extrai o bloco do guia."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
GUIA = ROOT / "docs/guias/transferir-conhecimento-entre-agentes.md"

from casas_transferencia import CHAVE, CPF, EMAIL, chave, cria_destino, cria_origem  # noqa: E402


def _bloco(texto):
    m = re.search(r"```python\n(#!/usr/bin/env python3\n.*?)\n```", texto, re.S)
    assert m, "o guia não traz o bloco do script"
    return m.group(1) + "\n"


SKILL = ROOT / "vault/habilidades/kn-06-transfere-conhecimento/koine_transferencia.py"


@pytest.fixture
def script(tmp_path):
    """KOINE_TRANSF_SCRIPT (harness de mutação); senão o bloco do guia, se ele existe; senão o script da skill."""
    fixo = os.environ.get("KOINE_TRANSF_SCRIPT")
    if fixo:
        return Path(fixo)
    if GUIA.is_file():
        p = tmp_path / "koine_transferencia.py"
        p.write_text(_bloco(GUIA.read_text(encoding="utf-8")), encoding="utf-8")
        return p
    return SKILL


def _env(casa, **extra):
    e = {k: v for k, v in os.environ.items()
         if k not in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "PASEO_HOME", "CLAUDE_CONFIG_DIR",
                      "CLAUDE_CODE_PROJECT_DIR_NAME", "KOINE_TRANSF_CRONTAB")}
    e.update(HOME=str(casa), USERPROFILE=str(casa), GIT_CONFIG_GLOBAL=os.devnull, **extra)
    return e


def kt(script, casa, *args, **extra):
    return subprocess.run([sys.executable, str(script), *args], env=_env(casa, **extra),
                          capture_output=True, text=True, timeout=120)


def hashes(raiz):
    saida = {}
    for r, _, arqs in os.walk(raiz):
        for a in arqs:
            p = os.path.join(r, a)
            saida[p] = hashlib.sha256(open(p, "rb").read()).hexdigest()
    return saida


def _decisoes(base, proj, h, inv, extras=None, skills=None, tudo_vai=True):
    """Roteiro fixo da dona: sensível e credencial do projeto 'vai' menos o que a bancada quer excluir."""
    ext = base / "extraidos"
    ext.mkdir(exist_ok=True)
    (ext / "transferencia-origem-teste-usuario.md").write_text("preferência da origem, validada\n")
    (ext / "transferencia-origem-teste-escopo-exemplo.md").write_text("---\npasta-referencias: home:refs\n---\n")
    roteiro = base / "ROTEIRO.md"
    roteiro.write_text("# Roteiro\n1. crie as pastas\n")
    achados = {}
    for a in inv["achados"]:
        if a["exige-decisao"]:
            achados[a["id"]] = "fica" if (a["arquivo"] in (".env", "rclone.conf") or a["regra"] == "nao-varrido") else "vai"
    d = {"extraidos": str(ext), "roteiro": str(roteiro), "achados": achados, "skills": skills or {"minha-skill": "vai"}}
    d.update(extras or {})
    arq = base / "decisoes.json"
    arq.write_text(json.dumps(d))
    return arq


def inventario(script, h, proj, cron):
    r = kt(script, h, "inventariar", str(proj), "--json", str(h.parent / "inv.json"), KOINE_TRANSF_CRONTAB=str(cron))
    assert r.returncode == 0, r.stderr
    return json.loads((h.parent / "inv.json").read_text()), r.stdout


def _sem_memoria(h, proj):
    shutil.rmtree(h / ".claude/projects")


# ---- critério 1: inventário sem omissão ------------------------------------------------------------------------

def test_inventario_lista_todas_as_classes(script, tmp_path):
    h, proj, cron = cria_origem(tmp_path)
    inv, saida = inventario(script, h, proj, cron)
    p = inv["projetos"][0]
    assert (p["escopo"], p["dominios"], p["agente"]) == ("exemplo", ["dominio-exemplo"], "agente-exemplo")
    c = inv["classes"]["proj1"]
    assert c["escopo"]["existe"] and c["dominios"][0]["existe"] and c["agente"]["existe"]
    assert inv["classes"]["_config"]["usuario"].endswith("usuario.md") and inv["classes"]["_config"]["ambiente-existe"]
    assert [r["escopo"] for r in inv["referencias"]] == ["exemplo"]
    assert {s["nome"]: s["citada"] for s in inv["skills"]} == {"minha-skill": True, "skill-nao-citada": False,
                                                                "skill-com-chave": False}
    assert len(inv["memoria"]) == 1 and "nota.md" in inv["memoria"][0]["arquivos"]
    assert "MEMÓRIA DA FERRAMENTA" in saida and CPF not in saida and EMAIL not in saida and CHAVE not in saida


# ---- critério 2: a memória não vai solta -----------------------------------------------------------------------

def test_montar_recusa_com_memoria_e_o_pacote_sai_sem_ela(script, tmp_path):
    h, proj, cron = cria_origem(tmp_path)
    inv, _ = inventario(script, h, proj, cron)
    dec = _decisoes(tmp_path, proj, h, inv)
    r = kt(script, h, "montar", str(tmp_path / "saida"), "--origem", "origem-teste", "--decisoes", str(dec), str(proj),
           KOINE_TRANSF_CRONTAB=str(cron))
    assert r.returncode == 3 and "memória da ferramenta" in r.stderr
    assert not (tmp_path / "saida").exists() or not any((tmp_path / "saida").iterdir())
    _sem_memoria(h, proj)
    r = kt(script, h, "montar", str(tmp_path / "saida"), "--origem", "origem-teste", "--decisoes", str(dec), str(proj),
           KOINE_TRANSF_CRONTAB=str(cron))
    assert r.returncode == 0, r.stderr
    z = zipfile.ZipFile(next((tmp_path / "saida").glob("*.zip")))
    assert not [n for n in z.namelist() if "memory" in n or "projects" in n or n.endswith("nota.md") and "refs" not in n]


def test_memoria_de_diretorio_unico_e_avisada(script, tmp_path):
    h, proj, cron = cria_origem(tmp_path)
    unico = tmp_path / "memoria-unica"
    unico.mkdir()
    (unico / "x.md").write_text("fato")
    (h / ".claude/settings.json").write_text(json.dumps({"autoMemoryDirectory": str(unico)}))
    inv, saida = inventario(script, h, proj, cron)
    assert inv["memoria"][0]["compartilhada-por-todos"] is True and "ÚNICO de todos os projetos" in saida


# ---- critério 3: sensível não passa sozinho --------------------------------------------------------------------

def test_sensivel_aparece_nos_quatro_lugares_e_so_o_decidido_entra(script, tmp_path):
    h, proj, cron = cria_origem(tmp_path)
    inv, saida = inventario(script, h, proj, cron)
    onde = {(a["onde"], a["regra"]) for a in inv["achados"]}
    assert ("arquivo", "email") in onde                 # (i) arquivo comum
    assert ("historico", "cpf") in onde                 # (ii) commit antigo, já removido do disco
    assert ("bak", "cpf") in onde                       # (iii) cópia .bak
    assert ("link", "cpf") in onde                      # (iv) atrás de link simbólico
    assert {m["motivo"] for m in inv["fora"]} >= {"git", "bak", "link"}
    assert all(not a["exige-decisao"] for a in inv["achados"] if a["onde"] in ("historico", "bak", "link"))
    assert CPF not in saida and EMAIL not in saida
    _sem_memoria(h, proj)
    dec = _decisoes(tmp_path, proj, h, inv)
    r = kt(script, h, "montar", str(tmp_path / "saida"), "--origem", "origem-teste", "--decisoes", str(dec), str(proj),
           KOINE_TRANSF_CRONTAB=str(cron))
    assert r.returncode == 0, r.stderr
    z = zipfile.ZipFile(next((tmp_path / "saida").glob("*.zip")))
    nomes = z.namelist()
    assert not [n for n in nomes if ".git" in n or n.endswith(".bak") or "atalho" in n or "antigo" in n]
    assert "projetos/proj1/contato.md" in nomes          # decidido "vai"
    assert "projetos/proj1/.env" not in nomes            # decidido "fica"
    conteudo = b"".join(z.read(n) for n in nomes if n.startswith("projetos/")).decode("utf-8", "replace")
    assert CPF not in conteudo


def test_montar_sem_decisao_nao_monta(script, tmp_path):
    h, proj, cron = cria_origem(tmp_path)
    _sem_memoria(h, proj)
    inv, _ = inventario(script, h, proj, cron)
    dec = _decisoes(tmp_path, proj, h, inv)
    d = json.loads(dec.read_text())
    faltando = next(i for i, v in d["achados"].items() if v == "vai")
    del d["achados"][faltando]
    dec.write_text(json.dumps(d))
    r = kt(script, h, "montar", str(tmp_path / "saida"), "--origem", "origem-teste", "--decisoes", str(dec), str(proj),
           KOINE_TRANSF_CRONTAB=str(cron))
    assert r.returncode == 4 and f"[{faltando}]" in r.stderr
    assert not (tmp_path / "saida").exists() or not any((tmp_path / "saida").iterdir())


def test_anonimizado_precisa_remover_a_regra(script, tmp_path):
    h, proj, cron = cria_origem(tmp_path)
    _sem_memoria(h, proj)
    inv, _ = inventario(script, h, proj, cron)
    dec = _decisoes(tmp_path, proj, h, inv)
    d = json.loads(dec.read_text())
    idc = next(a["id"] for a in inv["achados"] if a["arquivo"] == "contato.md" and a["regra"] == "email")
    ruim, bom = tmp_path / "ruim.md", tmp_path / "bom.md"
    ruim.write_text(f"contato: {EMAIL}\n")
    bom.write_text("contato: [removido]\n")
    d["achados"][idc] = f"anonimizado={ruim}"
    dec.write_text(json.dumps(d))
    r = kt(script, h, "montar", str(tmp_path / "s1"), "--origem", "origem-teste", "--decisoes", str(dec), str(proj),
           KOINE_TRANSF_CRONTAB=str(cron))
    assert r.returncode == 4 and "ainda aciona" in r.stderr
    d["achados"][idc] = f"anonimizado={bom}"
    dec.write_text(json.dumps(d))
    r = kt(script, h, "montar", str(tmp_path / "s2"), "--origem", "origem-teste", "--decisoes", str(dec), str(proj),
           KOINE_TRANSF_CRONTAB=str(cron))
    assert r.returncode == 0, r.stderr
    z = zipfile.ZipFile(next((tmp_path / "s2").glob("*.zip")))
    assert z.read("projetos/proj1/contato.md").decode() == "contato: [removido]\n"


# ---- critério 4: credencial não passa --------------------------------------------------------------------------

def test_credencial_dentro_do_que_vai_exige_decisao(script, tmp_path):
    h, proj, cron = cria_origem(tmp_path)
    _sem_memoria(h, proj)
    inv, _ = inventario(script, h, proj, cron)
    assert any(a["regra"] == "nome-de-credencial" and a["arquivo"] == ".env" for a in inv["achados"])
    dec = _decisoes(tmp_path, proj, h, inv, skills={"skill-com-chave": "vai"})
    d = json.loads(dec.read_text())
    for a in inv["achados"]:
        if a["item"] == "skill:skill-com-chave":      # a dona ainda não decidiu sobre a chave da skill
            del d["achados"][a["id"]]
    dec.write_text(json.dumps(d))
    r = kt(script, h, "montar", str(tmp_path / "saida"), "--origem", "origem-teste", "--decisoes", str(dec), str(proj),
           KOINE_TRANSF_CRONTAB=str(cron))
    assert r.returncode == 4 and "chave-sk" in r.stderr and "skill:skill-com-chave" in r.stderr
    d = json.loads(dec.read_text())
    for a in inv["achados"]:
        if a["item"] == "skill:skill-com-chave":
            d["achados"][a["id"]] = "vai"
    dec.write_text(json.dumps(d))
    ext = tmp_path / "extraidos"
    (ext / "transferencia-origem-teste-ambiente.md").write_text(f"chave: {CHAVE}\n")
    r = kt(script, h, "montar", str(tmp_path / "saida"), "--origem", "origem-teste", "--decisoes", str(dec), str(proj),
           KOINE_TRANSF_CRONTAB=str(cron))
    assert r.returncode == 4 and "extraidos:transferencia-origem-teste-ambiente.md" in r.stderr


def test_identidade_do_paseo_nunca_vai(script, tmp_path):
    h, proj, cron = cria_origem(tmp_path)
    _sem_memoria(h, proj)
    (proj / "daemon-keypair.json").write_text("identidade copiada por engano")
    inv, _ = inventario(script, h, proj, cron)
    dec = _decisoes(tmp_path, proj, h, inv)
    d = json.loads(dec.read_text())
    for a in inv["achados"]:
        if a["arquivo"] == "daemon-keypair.json":
            d["achados"][a["id"]] = "vai"
    dec.write_text(json.dumps(d))
    r = kt(script, h, "montar", str(tmp_path / "saida"), "--origem", "origem-teste", "--decisoes", str(dec), str(proj),
           KOINE_TRANSF_CRONTAB=str(cron))
    assert r.returncode == 4 and "nunca vai" in r.stderr


# ---- critério 5: rotina e kn-* não passam ----------------------------------------------------------------------

def test_rotinas_das_fontes_vao_para_o_manifesto_e_nao_para_o_pacote(script, tmp_path):
    h, proj, cron = cria_origem(tmp_path)
    inv, _ = inventario(script, h, proj, cron)
    assert {r["fonte"] for r in inv["rotinas"]} == {"paseo", "cron", "launchd"}
    assert all("comentario" not in r["onde"] for r in inv["rotinas"])      # linha comentada do cron não conta
    _sem_memoria(h, proj)
    dec = _decisoes(tmp_path, proj, h, inv)
    r = kt(script, h, "montar", str(tmp_path / "saida"), "--origem", "origem-teste", "--decisoes", str(dec), str(proj),
           KOINE_TRANSF_CRONTAB=str(cron))
    assert r.returncode == 0, r.stderr
    z = zipfile.ZipFile(next((tmp_path / "saida").glob("*.zip")))
    mf = json.loads(z.read("MANIFESTO.json"))
    assert {r["fonte"] for r in mf["rotinas-nao-transferidas"]} == {"paseo", "cron", "launchd"}
    assert not [n for n in z.namelist() if "schedules" in n or "plist" in n or "crontab" in n]
    assert any("rotina agendada" in x for x in mf["nao-transferido"])


def test_skill_do_catalogo_e_recusada(script, tmp_path):
    h, proj, cron = cria_origem(tmp_path)
    _sem_memoria(h, proj)
    inv, _ = inventario(script, h, proj, cron)
    dec = _decisoes(tmp_path, proj, h, inv, skills={"kn-99-encerra-sessao": "vai"})
    r = kt(script, h, "montar", str(tmp_path / "saida"), "--origem", "origem-teste", "--decisoes", str(dec), str(proj),
           KOINE_TRANSF_CRONTAB=str(cron))
    assert r.returncode == 2 and "catálogo do produto" in r.stderr


# ---- extraídos: nome e lugar -----------------------------------------------------------------------------------

def test_extraido_com_nome_fora_da_regra_e_recusado(script, tmp_path):
    h, proj, cron = cria_origem(tmp_path)
    _sem_memoria(h, proj)
    inv, _ = inventario(script, h, proj, cron)
    dec = _decisoes(tmp_path, proj, h, inv)
    (tmp_path / "extraidos/usuario.md").write_text("arquivo com nome de arquivo de usuário")
    r = kt(script, h, "montar", str(tmp_path / "saida"), "--origem", "origem-teste", "--decisoes", str(dec), str(proj),
           KOINE_TRANSF_CRONTAB=str(cron))
    assert r.returncode == 5 and "usuario.md" in r.stderr


@pytest.mark.parametrize("onde", ["config", "agentes-da-config", "refs", "agentes-fora"])
def test_extraidos_nos_lugares_proibidos_sao_recusados(script, tmp_path, onde):
    h, proj, cron = cria_origem(tmp_path)
    _sem_memoria(h, proj)
    inv, _ = inventario(script, h, proj, cron)
    dec = _decisoes(tmp_path, proj, h, inv)
    d = json.loads(dec.read_text())
    lugar = {"config": h / ".config/koine/montagem", "agentes-da-config": h / ".config/koine/agentes",
             "refs": h / "refs/montagem", "agentes-fora": h / "montagem/agentes"}[onde]
    lugar.mkdir(parents=True, exist_ok=True)
    for f in (tmp_path / "extraidos").iterdir():
        shutil.copy(f, lugar / f.name)
    d["extraidos"] = str(lugar)
    dec.write_text(json.dumps(d))
    r = kt(script, h, "montar", str(tmp_path / "saida"), "--origem", "origem-teste", "--decisoes", str(dec), str(proj),
           KOINE_TRANSF_CRONTAB=str(cron))
    assert r.returncode == 5, r.stderr
    assert ("agentes" in r.stderr) if onde == "agentes-fora" else ("dentro de" in r.stderr), r.stderr


# ---- critério 6: recebimento, sem colisão, sem perda de ficha --------------------------------------------------

def _pacote(script, tmp_path):
    h, proj, cron = cria_origem(tmp_path)
    _sem_memoria(h, proj)
    inv, _ = inventario(script, h, proj, cron)
    dec = _decisoes(tmp_path, proj, h, inv)
    r = kt(script, h, "montar", str(tmp_path / "saida"), "--origem", "origem-teste", "--decisoes", str(dec), str(proj),
           KOINE_TRANSF_CRONTAB=str(cron))
    assert r.returncode == 0, r.stderr
    return h, next((tmp_path / "saida").glob("*.zip"))


def test_receber_nao_altera_nenhum_arquivo_do_destino(script, tmp_path):
    h, zp = _pacote(script, tmp_path)
    d = cria_destino(tmp_path)
    antes = hashes(d)
    r = kt(script, d, "receber", str(zp), str(d / "recebimento"), "--versao-koine", "0.21.0")
    assert r.returncode == 0, r.stderr
    assert {k: v for k, v in hashes(d).items() if "recebimento" not in k} == antes
    assert (d / "recebimento/MANIFESTO.json").is_file() and (d / "recebimento/ROTEIRO.md").is_file()


@pytest.mark.parametrize("onde", ["config", "agentes"])
def test_receber_em_lugar_proibido_e_recusado(script, tmp_path, onde):
    h, zp = _pacote(script, tmp_path)
    d = cria_destino(tmp_path)
    (d / ".config/koine/escopos/e.md").write_text("---\npasta-referencias: home:refs-d\n---\n")
    lugar = {"config": d / ".config/koine/recebimento", "agentes": d / "x/agentes",
             "refs": d / "refs-d/recebimento"}[onde]
    r = kt(script, d, "receber", str(zp), str(lugar))
    assert r.returncode == 7 and not lugar.exists()


def test_receber_dentro_da_pasta_referencias_e_recusado(script, tmp_path):
    h, zp = _pacote(script, tmp_path)
    d = cria_destino(tmp_path)
    (d / ".config/koine/escopos/e.md").write_text("---\npasta-referencias: home:refs-d\n---\n")
    r = kt(script, d, "receber", str(zp), str(d / "refs-d/recebimento"))
    assert r.returncode == 7


def test_zip_com_caminho_que_sai_da_pasta_e_recusado(script, tmp_path):
    d = cria_destino(tmp_path)
    ruim = tmp_path / "ruim.zip"
    with zipfile.ZipFile(ruim, "w") as z:
        z.writestr("../fora.txt", "x")
    r = kt(script, d, "receber", str(ruim), str(d / "recebimento"))
    assert r.returncode == 6 and "sai da pasta" in r.stderr and not (d / "fora.txt").exists()


def test_acrescimo_aceita_so_insercao_e_recusa_perda_da_ficha(script, tmp_path):
    antes = tmp_path / "antes.md"
    antes.write_text("---\nnome: Fulana\n---\ncorpo\n")
    ok, perdeu, trocou = tmp_path / "ok.md", tmp_path / "perdeu.md", tmp_path / "trocou.md"
    ok.write_text("---\nnome: Fulana\n---\ncorpo\nlinha nova\n")
    perdeu.write_text("corpo\nlinha nova\n")
    trocou.write_text("---\nnome: Fulana\n---\ncorpo trocado\n")
    casa_ = tmp_path / "x"
    casa_.mkdir()
    assert kt(script, casa_, "acrescimo", str(antes), str(ok)).returncode == 0
    r = kt(script, casa_, "acrescimo", str(antes), str(perdeu))
    assert r.returncode == 6 and "primeira linha" in r.stderr
    r = kt(script, casa_, "acrescimo", str(antes), str(trocou))
    assert r.returncode == 6 and "apagadas ou trocadas" in r.stderr


def _recebido(script, tmp_path):
    h, zp = _pacote(script, tmp_path)
    d = cria_destino(tmp_path)
    r = kt(script, d, "receber", str(zp), str(d / "recebimento"))
    assert r.returncode == 0, r.stderr
    return d, d / "recebimento"


def test_colisoes_aponta_cada_item_plantado(script, tmp_path):
    d, rec = _recebido(script, tmp_path)
    cfg = d / ".config/koine"
    (cfg / "escopos/exemplo.md").write_text("---\npasta-referencias: home:outras-refs\n---\n")   # homônimo, outra pasta
    (cfg / "habilidades/minha-skill").mkdir(parents=True)
    (cfg / "habilidades/minha-skill/SKILL.md").write_text("do destino")
    (d / "projetos/proj1").mkdir(parents=True)
    r = kt(script, d, "colisoes", str(rec), "--projetos", str(d / "projetos"))
    assert r.returncode == 1
    tipos = {linha.split(":")[0] for linha in r.stdout.splitlines()}
    assert {"escopo-homonimo-outra-referencia", "dominio-ausente", "agente-ausente", "skill-homonima",
            "pasta-ja-existe", "caminho-da-origem", "conta-ou-credencial-citada", "agendamento-citado"} <= tipos


def test_colisoes_aponta_escopo_ausente(script, tmp_path):
    d, rec = _recebido(script, tmp_path)
    r = kt(script, d, "colisoes", str(rec))
    assert "escopo-ausente" in r.stdout and "transferencia-origem-teste-escopo-exemplo.md" in r.stdout


def test_colisoes_nao_aponta_o_que_esta_certo(script, tmp_path):
    d, rec = _recebido(script, tmp_path)
    cfg = d / ".config/koine"
    (cfg / "escopos/exemplo.md").write_text("---\npasta-referencias: home:refs\n---\n")
    (cfg / "dominios/dominio-exemplo.md").write_text("x")
    (cfg / "agentes/agente-exemplo.md").write_text("x")
    r = kt(script, d, "colisoes", str(rec))
    tipos = {linha.split(":")[0] for linha in r.stdout.splitlines()}
    assert not tipos & {"escopo-ausente", "escopo-homonimo-outra-referencia", "dominio-ausente", "agente-ausente",
                        "skill-homonima", "pasta-ja-existe"}


# ---- critério 7: o manifesto confere --------------------------------------------------------------------------

def _extrai(zp, destino):
    with zipfile.ZipFile(zp) as z:
        z.extractall(destino)
    return destino


def test_conferir_acusa_corrompido_faltando_a_mais_e_manifesto_ruim(script, tmp_path):
    h, zp = _pacote(script, tmp_path)
    d = cria_destino(tmp_path)
    base = _extrai(zp, tmp_path / "e")
    assert kt(script, d, "conferir", str(base)).returncode == 0
    (base / "projetos/proj1/limpo.md").write_text("alterado")
    r = kt(script, d, "conferir", str(base))
    assert r.returncode == 6 and "corrompido (o hash não bate): projetos/proj1/limpo.md" in r.stderr
    (base / "projetos/proj1/limpo.md").unlink()
    (base / "projetos/proj1/contato.md").unlink()
    (base / "extra.txt").write_text("a mais")
    r = kt(script, d, "conferir", str(base))
    assert "faltando: projetos/proj1/limpo.md" in r.stderr and "faltando: projetos/proj1/contato.md" in r.stderr
    assert "a mais (não está no manifesto): extra.txt" in r.stderr
    (base / "MANIFESTO.json").write_text("{ não é json")
    assert "ilegível" in kt(script, d, "conferir", str(base)).stderr


def test_conferir_acusa_manifesto_que_nao_bate_com_o_pacote(script, tmp_path):
    h, zp = _pacote(script, tmp_path)
    d = cria_destino(tmp_path)
    base = _extrai(zp, tmp_path / "e")
    mf = json.loads((base / "MANIFESTO.json").read_text())
    mf["arquivos"] = [e for e in mf["arquivos"] if e["caminho"] != "projetos/proj1/limpo.md"]
    (base / "MANIFESTO.json").write_text(json.dumps(mf))
    assert "a mais (não está no manifesto): projetos/proj1/limpo.md" in kt(script, d, "conferir", str(base)).stderr


def test_adulteracao_com_hash_refeito_nao_e_detectada(script, tmp_path):
    """Limite declarado no guia (critério 7): quem altera o arquivo e refaz o hash passa."""
    h, zp = _pacote(script, tmp_path)
    d = cria_destino(tmp_path)
    base = _extrai(zp, tmp_path / "e")
    (base / "projetos/proj1/limpo.md").write_text("adulterado")
    mf = json.loads((base / "MANIFESTO.json").read_text())
    for e in mf["arquivos"]:
        if e["caminho"] == "projetos/proj1/limpo.md":
            e["sha256"] = hashlib.sha256(b"adulterado").hexdigest()
    (base / "MANIFESTO.json").write_text(json.dumps(mf))
    assert kt(script, d, "conferir", str(base)).returncode == 0


# ---- critério 12: versão mínima --------------------------------------------------------------------------------

def test_versao_menor_que_a_minima_e_apontada(script, tmp_path):
    h, zp = _pacote(script, tmp_path)
    d = cria_destino(tmp_path)
    base = _extrai(zp, tmp_path / "e")
    r = kt(script, d, "conferir", str(base), "--versao-koine", "0.20.2")
    assert r.returncode == 6 and "menor que a mínima 0.21.0" in r.stderr
    assert kt(script, d, "conferir", str(base), "--versao-koine", "0.21.0").returncode == 0
    assert kt(script, d, "conferir", str(base), "--versao-koine", "0.22.1").returncode == 0


# ---- montagem: bordas ------------------------------------------------------------------------------------------

def test_montar_recusa_destino_cheio_e_origem_invalida_e_pasta_inexistente(script, tmp_path):
    h, proj, cron = cria_origem(tmp_path)
    _sem_memoria(h, proj)
    inv, _ = inventario(script, h, proj, cron)
    dec = _decisoes(tmp_path, proj, h, inv)
    cheio = tmp_path / "cheio"
    cheio.mkdir()
    (cheio / "x").write_text("x")
    assert kt(script, h, "montar", str(cheio), "--origem", "origem-teste", "--decisoes", str(dec), str(proj)).returncode == 2
    assert kt(script, h, "montar", str(tmp_path / "s"), "--origem", "Origem Teste", "--decisoes", str(dec), str(proj)).returncode == 2
    assert kt(script, h, "montar", str(tmp_path / "s"), "--origem", "origem-teste", "--decisoes", str(dec),
              str(tmp_path / "nao-existe")).returncode == 2


def test_montar_sem_roteiro_e_recusado(script, tmp_path):
    h, proj, cron = cria_origem(tmp_path)
    _sem_memoria(h, proj)
    inv, _ = inventario(script, h, proj, cron)
    dec = _decisoes(tmp_path, proj, h, inv)
    d = json.loads(dec.read_text())
    d["roteiro"] = ""
    dec.write_text(json.dumps(d))
    r = kt(script, h, "montar", str(tmp_path / "saida"), "--origem", "origem-teste", "--decisoes", str(dec), str(proj),
           KOINE_TRANSF_CRONTAB=str(cron))
    assert r.returncode == 2 and "roteiro" in r.stderr


def test_nao_segue_link_e_nao_leva_arquivo_gerado(script, tmp_path):
    h, proj, cron = cria_origem(tmp_path)
    _sem_memoria(h, proj)
    (proj / "AGENTS.md").write_text("<!-- gerado por kn-agente -->\nantigo gerado\n")
    inv, _ = inventario(script, h, proj, cron)
    assert any(f["motivo"] == "gerado" and f["arquivo"] == "AGENTS.md" for f in inv["fora"])
    dec = _decisoes(tmp_path, proj, h, inv)
    r = kt(script, h, "montar", str(tmp_path / "saida"), "--origem", "origem-teste", "--decisoes", str(dec), str(proj),
           KOINE_TRANSF_CRONTAB=str(cron))
    assert r.returncode == 0, r.stderr
    nomes = zipfile.ZipFile(next((tmp_path / "saida").glob("*.zip"))).namelist()
    assert "projetos/proj1/AGENTS.md" not in nomes and "projetos/proj1/atalho.md" not in nomes


def test_sem_git_o_historico_nao_e_varrido_e_isso_e_dito(script, tmp_path):
    h, proj, cron = cria_origem(tmp_path, com_git=False)
    inv, saida = inventario(script, h, proj, cron)
    assert not [a for a in inv["achados"] if a["onde"] == "historico"]
    h2, proj2, cron2 = cria_origem(tmp_path / "g")
    env_sem_git = _env(h2, PATH=str(tmp_path))
    r = subprocess.run([sys.executable, str(script), "inventariar", str(proj2)], env=env_sem_git, capture_output=True,
                       text=True)
    assert "histórico do git NÃO varrido" in r.stdout


def test_o_script_nao_escreve_na_casa_ao_inventariar(script, tmp_path):
    h, proj, cron = cria_origem(tmp_path)
    antes = hashes(h)
    inventario(script, h, proj, cron)
    depois = {k: v for k, v in hashes(h).items()}
    assert {k: v for k, v in depois.items() if "/.git/" not in k} == {k: v for k, v in antes.items() if "/.git/" not in k}


@pytest.mark.skipif(not GUIA.is_file(), reason="o guia ainda não existe (validação do plano)")
def test_o_bloco_do_guia_e_o_script_validado():
    texto = GUIA.read_text(encoding="utf-8")
    assert _bloco(texto).startswith("#!/usr/bin/env python3\n")


@pytest.mark.skipif(not (GUIA.is_file() and SKILL.is_file()), reason="guia ou skill ainda não existem")
def test_o_script_do_guia_e_o_da_skill_sao_o_mesmo():
    assert _bloco(GUIA.read_text(encoding="utf-8")) == SKILL.read_text(encoding="utf-8")


# ---- novos controles da revisão do dev-10 (17/12/2026) -----------------------------------------------------------

def _monta(script, tmp_path, h, proj, cron, dec, saida="saida", extra=()):
    return kt(script, h, "montar", str(tmp_path / saida), "--origem", "origem-teste", "--decisoes", str(dec), str(proj),
              *extra, KOINE_TRANSF_CRONTAB=str(cron))


def test_repositorio_maior_divide_a_memoria_e_o_fato_da_pasta_que_fica_nao_vai(script, tmp_path):
    h, proj, cron = cria_origem(tmp_path, repo_maior=True)
    inv, saida = inventario(script, h, proj, cron)
    m = inv["memoria"][0]
    assert m["divide-com-o-repositorio"] is True and "irma.md" in m["arquivos"]
    assert "divide a memória dele" in saida
    # o histórico do repositório MAIOR também é varrido, só no que toca a pasta do projeto
    assert any(a["onde"] == "historico" and a["regra"] == "cpf" for a in inv["achados"])
    dec = _decisoes(tmp_path, proj, h, inv)
    assert _monta(script, tmp_path, h, proj, cron, dec).returncode == 3
    shutil.rmtree(h / ".claude/projects")           # a dona migra a memória inteira (guia de correção)
    r = _monta(script, tmp_path, h, proj, cron, dec)
    assert r.returncode == 0, r.stderr
    z = zipfile.ZipFile(next((tmp_path / "saida").glob("*.zip")))
    tudo = b"".join(z.read(n) for n in z.namelist()).decode("utf-8", "replace")
    assert "fato da pasta irmã" not in tudo and "pasta que fica" not in tudo


def test_zip_com_ponto_ponto_no_meio_do_nome_e_recusado(script, tmp_path):
    d = cria_destino(tmp_path)
    ruim = tmp_path / "ruim.zip"
    with zipfile.ZipFile(ruim, "w") as z:
        z.writestr("sub/../x.txt", "x")
    r = kt(script, d, "receber", str(ruim), str(d / "recebimento"))
    assert r.returncode == 6 and "sai da pasta" in r.stderr


def test_manifesto_valido_de_outro_programa_e_recusado(script, tmp_path):
    h, zp = _pacote(script, tmp_path)
    d = cria_destino(tmp_path)
    base = _extrai(zp, tmp_path / "e")
    mf = json.loads((base / "MANIFESTO.json").read_text())
    mf["gerado-por"] = "outro_programa"
    (base / "MANIFESTO.json").write_text(json.dumps(mf))
    assert "ilegível" in kt(script, d, "conferir", str(base)).stderr


def test_binario_exige_decisao_e_so_fica_de_fora_se_ela_disser(script, tmp_path):
    h, proj, cron = cria_origem(tmp_path)
    _sem_memoria(h, proj)
    inv, _ = inventario(script, h, proj, cron)
    binario = next(a for a in inv["achados"] if a["arquivo"] == "planilha.xlsx" and a["regra"] == "nao-varrido")
    dec = _decisoes(tmp_path, proj, h, inv)
    d = json.loads(dec.read_text())
    del d["achados"][binario["id"]]
    dec.write_text(json.dumps(d))
    r = _monta(script, tmp_path, h, proj, cron, dec)
    assert r.returncode == 4 and "nao-varrido" in r.stderr
    d["achados"][binario["id"]] = "fica"
    dec.write_text(json.dumps(d))
    assert _monta(script, tmp_path, h, proj, cron, dec, "s2").returncode == 0
    assert "projetos/proj1/planilha.xlsx" not in zipfile.ZipFile(next((tmp_path / "s2").glob("*.zip"))).namelist()


def test_arquivo_grande_demais_nao_e_varrido_e_exige_decisao(script, tmp_path):
    h, proj, cron = cria_origem(tmp_path)
    (proj / "grande.txt").write_text("a" * (6 * 1024 * 1024))
    inv, _ = inventario(script, h, proj, cron)
    assert any(a["arquivo"] == "grande.txt" and a["regra"] == "nao-varrido" for a in inv["achados"])


def test_link_para_diretorio_e_varrido_e_nao_entra(script, tmp_path):
    h, proj, cron = cria_origem(tmp_path)
    _sem_memoria(h, proj)
    inv, _ = inventario(script, h, proj, cron)
    assert any(a["onde"] == "link" and a["arquivo"].startswith("atalho-dir/") and a["regra"] == "cpf"
               for a in inv["achados"])
    assert any(f["motivo"] == "link" and f["arquivo"] == "atalho-dir" for f in inv["fora"])
    dec = _decisoes(tmp_path, proj, h, inv)
    assert _monta(script, tmp_path, h, proj, cron, dec).returncode == 0
    nomes = zipfile.ZipFile(next((tmp_path / "saida").glob("*.zip"))).namelist()
    assert not [n for n in nomes if "atalho-dir" in n or "outro.md" in n]


def test_configuracao_do_cliente_de_backup_e_achada_pelo_nome_e_pelo_conteudo(script, tmp_path):
    h, proj, cron = cria_origem(tmp_path)
    inv, _ = inventario(script, h, proj, cron)
    regras = {a["regra"] for a in inv["achados"] if a["arquivo"] == "rclone.conf"}
    assert regras == {"nome-de-credencial", "segredo-atribuido"}


def test_referencias_vao_com_decisao_e_so_as_da_pasta(script, tmp_path):
    h, proj, cron = cria_origem(tmp_path)
    _sem_memoria(h, proj)
    inv, _ = inventario(script, h, proj, cron)
    dec = _decisoes(tmp_path, proj, h, inv, extras={"referencias": {"exemplo": ["nota.md", "paciente.md"]}})
    d = json.loads(dec.read_text())
    paciente = next(a for a in inv["achados"] if a["arquivo"] == "paciente.md" and a["regra"] == "cpf")
    assert d["achados"][paciente["id"]] == "vai"
    del d["achados"][paciente["id"]]
    dec.write_text(json.dumps(d))
    r = _monta(script, tmp_path, h, proj, cron, dec)
    assert r.returncode == 4 and "referencias:exemplo:paciente.md" in r.stderr
    d["achados"][paciente["id"]] = "vai"
    dec.write_text(json.dumps(d))
    assert _monta(script, tmp_path, h, proj, cron, dec, "s2").returncode == 0
    z = zipfile.ZipFile(next((tmp_path / "s2").glob("*.zip")))
    assert {"referencias/exemplo/nota.md", "referencias/exemplo/paciente.md"} <= set(z.namelist())
    d["referencias"] = {"exemplo": ["../trabalho/proj1/limpo.md"]}
    dec.write_text(json.dumps(d))
    r = _monta(script, tmp_path, h, proj, cron, dec, "s3")
    assert r.returncode == 2 and "não é um arquivo regular" in r.stderr


def test_manifesto_leva_as_classes_e_as_referencias_disponiveis(script, tmp_path):
    h, zp = _pacote(script, tmp_path)
    mf = json.loads(zipfile.ZipFile(zp).read("MANIFESTO.json"))
    c = mf["classes"]["proj1"]
    assert c["escopo"]["existe"] and c["dominios"][0]["existe"] and c["agente"]["existe"]
    assert mf["classes"]["_config"]["usuario"].endswith("usuario.md")
    assert mf["referencias-disponiveis"][0]["escopo"] == "exemplo"
    assert [e["classe"] for e in mf["arquivos"] if e["classe"] == "roteiro"] == ["roteiro"]


def test_roteiro_com_dado_sensivel_exige_decisao(script, tmp_path):
    h, proj, cron = cria_origem(tmp_path)
    _sem_memoria(h, proj)
    inv, _ = inventario(script, h, proj, cron)
    dec = _decisoes(tmp_path, proj, h, inv)
    (tmp_path / "ROTEIRO.md").write_text(f"# Roteiro\nfale com {EMAIL}\n")
    r = _monta(script, tmp_path, h, proj, cron, dec)
    assert r.returncode == 4 and "roteiro:ROTEIRO.md" in r.stderr


def test_skill_candidata_e_varrida_no_inventario(script, tmp_path):
    h, proj, cron = cria_origem(tmp_path)
    inv, _ = inventario(script, h, proj, cron)
    assert any(a["item"] == "skill:skill-com-chave" and a["regra"] == "chave-sk" for a in inv["achados"])


def test_anonimizado_com_outro_dado_e_recusado(script, tmp_path):
    h, proj, cron = cria_origem(tmp_path)
    _sem_memoria(h, proj)
    inv, _ = inventario(script, h, proj, cron)
    dec = _decisoes(tmp_path, proj, h, inv)
    d = json.loads(dec.read_text())
    idc = next(a["id"] for a in inv["achados"] if a["arquivo"] == "contato.md" and a["regra"] == "email")
    outro = tmp_path / "outro-dado.md"
    outro.write_text(f"contato removido, mas o CPF {CPF} ficou\n")
    d["achados"][idc] = f"anonimizado={outro}"
    dec.write_text(json.dumps(d))
    r = _monta(script, tmp_path, h, proj, cron, dec)
    assert r.returncode == 4 and "ainda aciona" in r.stderr and "cpf" in r.stderr


def test_sem_a_versao_o_aviso_diz_que_nao_conferiu(script, tmp_path):
    h, zp = _pacote(script, tmp_path)
    d = cria_destino(tmp_path)
    r = kt(script, d, "receber", str(zp), str(d / "recebimento"))
    assert r.returncode == 0 and "versão do Koine não foi conferida" in r.stderr


# ---- achados do leitor independente, rodada 1 de origem (17/12/2026) ---------------------------------------------

def test_montar_mostra_o_manifesto_legivel_e_nao_avisa_de_versao(script, tmp_path):
    h, proj, cron = cria_origem(tmp_path)
    _sem_memoria(h, proj)
    inv, _ = inventario(script, h, proj, cron)
    dec = _decisoes(tmp_path, proj, h, inv)
    r = _monta(script, tmp_path, h, proj, cron, dec)
    assert r.returncode == 0, r.stderr
    for trecho in ("Vai no pacote:", "projetos/proj1/contato.md", "extraidos/transferencia-origem-teste-usuario.md",
                   "ROTEIRO.md", "Ficou de fora:", "bak: proj1/CONTEXTO.md.bak", "link: proj1/atalho.md", "Rotinas que continuam na origem:",
                   "Nunca vai:"):
        assert trecho in r.stdout, trecho
    assert "AVISO" not in r.stderr            # a autoconferência do próprio montar não cobra a versão do Koine


# ---- achados do leitor de destino, rodada 1 (17/12/2026): conferência final de `colisoes --depois` ------------------

def test_colisoes_depois_confere_o_estado_do_destino_e_fecha_limpo(script, tmp_path):
    d, rec = _recebido(script, tmp_path)
    cfg = d / ".config/koine"
    r = kt(script, d, "colisoes", str(rec), "--projetos", str(d / "projetos"), "--depois")
    assert r.returncode == 1 and "escopo-ausente" in r.stdout and "caminho-da-origem" in r.stdout
    # o dono trata do jeito dele: escopo com outro nome, o agente DELE, domínio novo, skill instalada, pasta nova limpa
    (cfg / "escopos/exemplo-origem.md").write_text("---\npasta-referencias: home:refs-d\n---\n")
    (cfg / "dominios/dominio-exemplo.md").write_text("x")
    (cfg / "habilidades/minha-skill").mkdir(parents=True)
    (cfg / "habilidades/minha-skill/SKILL.md").write_text("x")
    novo = d / "projetos/proj1"
    novo.mkdir(parents=True)
    (novo / "CONTEXTO.md").write_text(
        "---\nescopo: exemplo-origem\ndominios: [dominio-exemplo]\nagente: agente-destino\n---\nlimpo\n")
    r = kt(script, d, "colisoes", str(rec), "--projetos", str(d / "projetos"), "--depois")
    assert r.returncode == 0, r.stdout
    # sem --depois o mesmo estado ainda acusa (a pasta existe, a skill existe, o agente e o escopo do pacote não existem)
    r = kt(script, d, "colisoes", str(rec), "--projetos", str(d / "projetos"))
    assert r.returncode == 1 and "pasta-ja-existe" in r.stdout and "agente-ausente" in r.stdout


def test_colisoes_depois_acusa_o_que_ainda_cita_a_origem_na_pasta_criada(script, tmp_path):
    d, rec = _recebido(script, tmp_path)
    cfg = d / ".config/koine"
    (cfg / "escopos/exemplo.md").write_text("---\npasta-referencias: home:refs-d\n---\n")
    (cfg / "dominios/dominio-exemplo.md").write_text("x")
    (cfg / "agentes/agente-exemplo.md").write_text("x")
    novo = d / "projetos/proj1"
    novo.mkdir(parents=True)
    (novo / "CONTEXTO.md").write_text("---\nescopo: exemplo\nagente: agente-exemplo\n---\nrotina no cron toda segunda; use a conta de serviço\n")
    r = kt(script, d, "colisoes", str(rec), "--projetos", str(d / "projetos"), "--depois")
    assert r.returncode == 1
    assert "agendamento-citado: projetos/proj1/CONTEXTO.md" in r.stdout and "conta-ou-credencial-citada" in r.stdout
