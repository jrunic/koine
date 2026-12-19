"""Skill `kn-07-destila-contexto`: o script único que mora ao lado do SKILL.md, provado em casas sintéticas.
Em validação (harness de mutação), KOINE_DEST_SCRIPT aponta o arquivo; no repo, o teste usa o da skill."""
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
SKILL = ROOT / "vault/habilidades/kn-07-destila-contexto"

import casas_destilacao as cd  # noqa: E402


@pytest.fixture
def script():
    return Path(os.environ.get("KOINE_DEST_SCRIPT") or SKILL / "koine_destilacao.py")


def _env(home):
    e = {k: v for k, v in os.environ.items()
         if k not in ("PASEO_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "CLAUDE_CONFIG_DIR")}
    e.update(HOME=str(home), USERPROFILE=str(home), PYTHONPATH=str(ROOT / "src"), PYTHONDONTWRITEBYTECODE="1")
    return e


def kd(script, home, *args, env_extra=None):
    r = subprocess.run([os.environ.get("KOINE_DEST_PY") or sys.executable, str(script), *map(str, args)], env={**_env(home), **(env_extra or {})}, capture_output=True,
                       text=True, timeout=60, stdin=subprocess.DEVNULL)
    return r.returncode, r.stdout, r.stderr


def koine(home, *args):
    r = subprocess.run([sys.executable, "-m", "koine", *map(str, args)], env=_env(home), capture_output=True,
                       text=True, timeout=60, stdin=subprocess.DEVNULL)
    return r.returncode, r.stdout, r.stderr


def modulo(script):
    spec = importlib.util.spec_from_file_location("koine_destilacao_sob_teste", script)
    m = importlib.util.module_from_spec(spec)
    antes, sys.dont_write_bytecode = sys.dont_write_bytecode, True     # não deixa __pycache__ na pasta da skill (iria no zip)
    try:
        spec.loader.exec_module(m)
    finally:
        sys.dont_write_bytecode = antes
    return m


def auditoria(tmp_path, home, pasta, original=None, destilado=None, tipo="contexto"):
    """Prepara a pasta de auditoria pelo comando do produto e grava o destilado. Devolve (pasta_aud, marcador)."""
    alvo = pasta / "CONTEXTO.md"
    if original is not None:
        alvo.write_text(original, encoding="utf-8")
    aud = tmp_path / "auditoria"
    rc, out, err = koine(home, "trocar", "preparar", alvo, aud, "--tipo", tipo)
    assert rc == 0, err
    (aud / "destilado.md").write_text(destilado if destilado is not None else cd.DESTILADO_CONTEXTO_BOM, encoding="utf-8")
    return aud, json.loads((aud / "MANIFESTO.json").read_text())["marcador"]


def _sha(caminho):
    import hashlib
    return hashlib.sha256(Path(caminho).read_bytes()).hexdigest()


def relatorio(aud, marcador, itens, depois_do_destilado=True, registrar=True):
    """Grava o relatório do auditor. Antes dele a skill REGISTRA a auditoria (hash do destilado que o auditor vai ler):
    aqui o teste simula esse registro, como no caminho manual."""
    if depois_do_destilado:
        time.sleep(0.02)
    if registrar and not (aud / "auditoria.json").exists():
        (aud / "auditoria.json").write_text(json.dumps(
            {"formato": 1, "estado": "aguardando", "sha256_destilado": _sha(aud / "destilado.md"), "decisoes": {}}), encoding="utf-8")
    (aud / "relatorio.json").write_text(json.dumps({"formato": 1, "marcador": marcador, "itens": itens}), encoding="utf-8")


def item(i, tipo="omissao", grav="baixa", sit="aberto", desc="linha 3 do original, linha 3 do destilado"):
    return {"id": i, "tipo": tipo, "gravidade": grav, "situacao": sit, "descricao": desc}


# ---------------------------------------------------------------- inventariar
def test_inventariar_bate_com_a_medida_do_produto(tmp_path, script):
    from koine import peso
    h, pasta = cd.cria_casa(tmp_path, contexto=cd.contexto_pesado(70), usuario_kb=30)
    rc, out, err = kd(script, h, "inventariar", pasta, "--json", tmp_path / "inv.json")
    assert rc == 0, err
    inv = {c["camada"]: c for c in json.loads((tmp_path / "inv.json").read_text())}
    cfg, dados = h / ".config/koine", h / ".local/share/koine"
    esperado = {c.nome: c for c in peso.medir(
        usuario=str(cfg / "usuario.md"), koine=str(dados / "KOINE.md"), ambiente=str(cfg / "ambiente/ambiente.md"),
        agente=str(cfg / "agentes/agente-exemplo.md"), escopo=str(cfg / "escopos/exemplo.md"),
        indice_paths=[str(h / "refs/kn-indice-dominio-exemplo.md")], contexto=str(pasta / "CONTEXTO.md"))}
    assert set(inv) == set(esperado)
    for nome, c in esperado.items():
        assert inv[nome]["bytes"] == c.bytes, nome
        assert (inv[nome]["limite_kb"] is None) == (c.limite is None), nome


def test_limites_do_script_sao_os_do_produto(script):
    from koine import peso
    m = modulo(script)
    assert m.LIMITES_KB == peso.LIMITES_KB
    assert tuple(m.NAO_MEDIDAS) == tuple(peso.NAO_MEDIDAS)


def test_inventariar_marca_so_o_que_passou_da_referencia(tmp_path, script):
    h, pasta = cd.cria_casa(tmp_path, contexto=cd.contexto_pesado(70), usuario_kb=5)
    rc, out, _ = kd(script, h, "inventariar", pasta)
    assert rc == 0
    linhas = {l.split()[0] + (" " + l.split()[1] if l.startswith("Contexto") else ""): l for l in out.splitlines()}
    assert "acima da referência" in linhas["Contexto da"] and "destila como 'contexto'" in linhas["Contexto da"]
    assert "acima da referência" not in linhas["Usuário"]


def test_inventariar_no_limite_exato_nao_alerta_e_um_byte_a_mais_alerta(tmp_path, script):
    h, pasta = cd.cria_casa(tmp_path, contexto=cd.contexto_com_corpo_de(64 * 1024))
    _, out, _ = kd(script, h, "inventariar", pasta)
    assert "acima da referência" not in out
    h2, pasta2 = cd.cria_casa(tmp_path / "b", contexto=cd.contexto_com_corpo_de(64 * 1024 + 1))
    _, out2, _ = kd(script, h2, "inventariar", pasta2)
    assert "acima da referência" in out2


def test_inventariar_referencias_com_dominio_repetido_bate_com_a_medida_do_produto(tmp_path, script):
    from koine import peso
    h, pasta = cd.cria_casa(tmp_path)
    refs = h / "refs"
    (refs / "kn-indice-outro.md").write_text((refs / "kn-indice-dominio-exemplo.md").read_text().replace("dominio-exemplo", "outro"), encoding="utf-8")
    (pasta / "CONTEXTO.md").write_text(cd.ORIGINAL_CONTEXTO.replace("[dominio-exemplo]", "[dominio-exemplo, outro]"), encoding="utf-8")
    rc, _, err = kd(script, h, "inventariar", pasta, "--json", tmp_path / "i.json")
    assert rc == 0, err
    inv = {c["camada"]: c for c in json.loads((tmp_path / "i.json").read_text())}
    esperado = {c.nome: c for c in peso.medir(indice_paths=[str(refs / "kn-indice-dominio-exemplo.md"), str(refs / "kn-indice-outro.md")])}
    assert inv["Referências"]["bytes"] == esperado["Referências"].bytes


def test_inventariar_koine_e_hermes_nao_alertam_e_dizem_que_e_so_leitura(tmp_path, script):
    h, pasta = cd.cria_casa(tmp_path)
    (pasta / "CONTEXTO.md").write_text("---\nbootstrap: true\nescopo: exemplo\n---\nbootstrap\n", encoding="utf-8")
    rc, out, _ = kd(script, h, "inventariar", pasta)
    assert rc == 0
    assert "não alerta (vault, somente leitura)" in out
    assert "acima da referência" not in out
    assert "Escopo" not in out and "Referências" not in out     # bootstrap não leva escopo nem índices


def test_inventariar_ambiente_do_usuario_e_declarado_nao_medido(tmp_path, script):
    h, pasta = cd.cria_casa(tmp_path)
    (h / ".config/koine/ambiente/ambiente.md").write_text("fato\n" * 8000, encoding="utf-8")
    rc, out, _ = kd(script, h, "inventariar", pasta)
    assert rc == 0 and "referência provisória, camada não medida" in out


def test_inventariar_sem_contexto_sai_2(tmp_path, script):
    h, pasta = cd.cria_casa(tmp_path)
    (pasta / "CONTEXTO.md").unlink()
    rc, _, err = kd(script, h, "inventariar", pasta)
    assert rc == 2 and "CONTEXTO.md" in err


def test_inventariar_nao_imprime_conteudo(tmp_path, script):
    h, pasta = cd.cria_casa(tmp_path)
    rc, out, err = kd(script, h, "inventariar", pasta)
    assert rc == 0
    assert "Marta" not in out + err and "R$" not in out + err


# ---------------------------------------------------------------- brief
def test_brief_traz_o_marcador_e_nao_o_caminho_do_arquivo_vivo(tmp_path, script):
    h, pasta = cd.cria_casa(tmp_path)
    aud, marcador = auditoria(tmp_path, h, pasta)
    rc, out, err = kd(script, h, "brief", aud)
    assert rc == 0, err
    brief = (aud / "brief.md").read_text(encoding="utf-8")
    assert brief.count(marcador) == 2          # no alto e no exemplo do relatório
    assert str(pasta) not in brief and "CONTEXTO.md" not in brief
    assert "original.md" in brief and "destilado.md" in brief and "relatorio.json" in brief


def test_brief_lista_as_armadilhas(tmp_path, script):
    h, pasta = cd.cria_casa(tmp_path)
    aud, _ = auditoria(tmp_path, h, pasta)
    kd(script, h, "brief", aud)
    brief = (aud / "brief.md").read_text(encoding="utf-8").lower()
    for chave in ("item antigo", "perde quem faz", "arredondado", "sobrepostas", "aguardando ok", "reconferido em", "sem base"):
        assert chave in brief, chave


def test_brief_nao_sobrescreve_e_exige_o_manifesto(tmp_path, script):
    h, pasta = cd.cria_casa(tmp_path)
    aud, _ = auditoria(tmp_path, h, pasta)
    assert kd(script, h, "brief", aud)[0] == 0
    rc, _, err = kd(script, h, "brief", aud)
    assert rc == 2 and "já existe" in err
    vazia = tmp_path / "vazia"
    vazia.mkdir()
    assert kd(script, h, "brief", vazia)[0] == 2


def test_manifesto_de_outro_programa_e_recusado(tmp_path, script):
    h, pasta = cd.cria_casa(tmp_path)
    aud, _ = auditoria(tmp_path, h, pasta)
    man = json.loads((aud / "MANIFESTO.json").read_text())
    man["programa"] = "outro-programa"
    (aud / "MANIFESTO.json").write_text(json.dumps(man), encoding="utf-8")
    assert kd(script, h, "brief", aud)[0] == 2


# ---------------------------------------------------------------- auditar (o cliente cru)
def _cliente_falso(tmp_path, grava=True, rc=0):
    """Um 'cliente de IA' que só registra como foi chamado (pasta, argumentos, ambiente, ordem recebida)."""
    s = tmp_path / "cliente-falso.sh"
    s.write_text("#!/bin/sh\ncase \"$PWD\" in *auditoria*) ;; *) exit 41 ;; esac\npwd > fake-pwd.txt\necho \"$@\" > fake-args.txt\n"
                 "echo \"${CLAUDE_CODE_ADDITIONAL_DIRECTORIES_CLAUDE_MD:-vazia}\" > fake-env.txt\ncat > fake-stdin.txt\n"
                 + ('cp "$FAKE_RELATORIO" relatorio.json\n' if grava else "") + f"exit {rc}\n")
    s.chmod(0o755)
    return s


def _pronta_para_auditar(tmp_path, script):
    h, pasta = cd.cria_casa(tmp_path)
    aud, m = auditoria(tmp_path, h, pasta)
    assert kd(script, h, "brief", aud)[0] == 0
    modelo = tmp_path / "relatorio-modelo.json"
    modelo.write_text(json.dumps({"formato": 1, "marcador": m, "itens": []}), encoding="utf-8")
    return h, aud, modelo


def test_auditar_lanca_o_cliente_cru_na_pasta_de_auditoria_sem_o_contexto_do_koine(tmp_path, script):
    h, aud, modelo = _pronta_para_auditar(tmp_path, script)
    falso = _cliente_falso(tmp_path)
    rc, out, err = kd(script, h, "auditar", aud, "--cliente", "claude", env_extra={
        "KOINE_DEST_CLIENTE_CMD": str(falso), "FAKE_RELATORIO": str(modelo), "CLAUDE_CODE_ADDITIONAL_DIRECTORIES_CLAUDE_MD": "1"})
    assert rc == 0, err
    assert Path((aud / "fake-pwd.txt").read_text().strip()).resolve() == aud.resolve()
    args = (aud / "fake-args.txt").read_text()
    assert "-p" in args and "--setting-sources project" in args and "koine" not in args
    assert (aud / "fake-env.txt").read_text().strip() == "vazia"          # o contexto do Koine não passa
    assert "brief.md" in (aud / "fake-stdin.txt").read_text()
    assert (aud / "ordem.txt").is_file() and "Não leia nada fora desta pasta" in (aud / "ordem.txt").read_text()


def test_auditar_opencode_leva_a_ordem_como_argumento(tmp_path, script):
    h, aud, modelo = _pronta_para_auditar(tmp_path, script)
    falso = _cliente_falso(tmp_path)
    rc, _, err = kd(script, h, "auditar", aud, "--cliente", "opencode", env_extra={
        "KOINE_DEST_CLIENTE_CMD": str(falso), "FAKE_RELATORIO": str(modelo)})
    assert rc == 0, err
    args = (aud / "fake-args.txt").read_text()
    assert args.startswith("run ") and "brief.md" in args
    assert (aud / "fake-stdin.txt").read_text() == ""


def test_auditar_sem_brief_sai_2(tmp_path, script):
    h, pasta = cd.cria_casa(tmp_path)
    aud, _ = auditoria(tmp_path, h, pasta)
    assert kd(script, h, "auditar", aud, "--cliente", "claude")[0] == 2


def test_auditar_cliente_sem_lancador_ou_nao_instalado_sai_27_e_diz_o_caminho_manual(tmp_path, script):
    h, aud, _ = _pronta_para_auditar(tmp_path, script)
    rc, _, err = kd(script, h, "auditar", aud, "--cliente", "outro")
    assert rc == 27 and "FORA do Koine" in err
    vazio = tmp_path / "vazio"
    vazio.mkdir()
    rc, _, err = kd(script, h, "auditar", aud, "--cliente", "claude", env_extra={"PATH": str(vazio)})
    assert rc == 27 and "FORA do Koine" in err


def test_reauditoria_guarda_o_relatorio_anterior_e_nao_aceita_o_velho_como_novo(tmp_path, script):
    h, aud, modelo = _pronta_para_auditar(tmp_path, script)
    (aud / "relatorio.json").write_text('{"relatorio": "da rodada anterior"}', encoding="utf-8")
    sem = _cliente_falso(tmp_path, grava=False)
    rc, _, _ = kd(script, h, "auditar", aud, "--cliente", "claude", env_extra={"KOINE_DEST_CLIENTE_CMD": str(sem)})
    assert rc == 28                                          # o auditor não gravou o novo: o velho não serve
    assert (aud / "relatorio-anterior-1.json").read_text() == '{"relatorio": "da rodada anterior"}'
    assert not (aud / "relatorio.json").exists()
    (aud / "relatorio.json").write_text("segunda rodada", encoding="utf-8")
    assert kd(script, h, "auditar", aud, "--cliente", "claude", env_extra={"KOINE_DEST_CLIENTE_CMD": str(sem)})[0] == 28
    assert (aud / "relatorio-anterior-2.json").read_text() == "segunda rodada"


def test_auditar_sem_relatorio_sai_28_e_cliente_com_erro_sai_29(tmp_path, script):
    h, aud, modelo = _pronta_para_auditar(tmp_path, script)
    sem = _cliente_falso(tmp_path, grava=False)
    assert kd(script, h, "auditar", aud, "--cliente", "claude", env_extra={"KOINE_DEST_CLIENTE_CMD": str(sem)})[0] == 28
    erro_ = tmp_path / "erro"
    erro_.mkdir()
    falho = _cliente_falso(erro_, grava=False, rc=3)
    rc, _, err = kd(script, h, "auditar", aud, "--cliente", "claude", env_extra={"KOINE_DEST_CLIENTE_CMD": str(falho)})
    assert rc == 29 and "código 3" in err


# ---------------------------------------------------------------- selar
def test_selar_grava_o_hash_do_destilado(tmp_path, script):
    h, pasta = cd.cria_casa(tmp_path)
    aud, m = auditoria(tmp_path, h, pasta)
    relatorio(aud, m, [item(1, grav="baixa")])
    rc, out, err = kd(script, h, "selar", aud)
    assert rc == 0, err
    rel = json.loads((aud / "relatorio.json").read_text())
    import hashlib
    assert rel["sha256_destilado"] == hashlib.sha256((aud / "destilado.md").read_bytes()).hexdigest()
    assert "gate livre" in out


def test_selar_marcador_de_outra_pasta_sai_22(tmp_path, script):
    h, pasta = cd.cria_casa(tmp_path)
    aud, m = auditoria(tmp_path, h, pasta)
    relatorio(aud, "0000000000000000", [])
    rc, _, err = kd(script, h, "selar", aud)
    assert rc == 22 and "marcador" in err


@pytest.mark.parametrize("ruim", [
    {"id": 1, "tipo": "omitido", "gravidade": "alta", "situacao": "aberto", "descricao": "x"},
    {"id": 1, "tipo": "erro", "gravidade": "grave", "situacao": "aberto", "descricao": "x"},
    {"id": 1, "tipo": "erro", "gravidade": "alta", "situacao": "pendente", "descricao": "x"},
    {"id": 1, "tipo": "erro", "gravidade": "alta", "situacao": "aberto", "descricao": "  "},
    {"tipo": "erro", "gravidade": "alta", "situacao": "aberto", "descricao": "x"},
])
def test_selar_item_invalido_sai_22(tmp_path, script, ruim):
    h, pasta = cd.cria_casa(tmp_path)
    aud, m = auditoria(tmp_path, h, pasta)
    relatorio(aud, m, [ruim])
    assert kd(script, h, "selar", aud)[0] == 22


def test_selar_id_repetido_sai_22(tmp_path, script):
    h, pasta = cd.cria_casa(tmp_path)
    aud, m = auditoria(tmp_path, h, pasta)
    relatorio(aud, m, [item(1), item(1)])
    assert kd(script, h, "selar", aud)[0] == 22


def test_selar_destilado_mais_novo_que_o_relatorio_sai_23(tmp_path, script):
    h, pasta = cd.cria_casa(tmp_path)
    aud, m = auditoria(tmp_path, h, pasta)
    relatorio(aud, m, [], depois_do_destilado=True)
    time.sleep(0.05)
    (aud / "destilado.md").write_text(cd.DESTILADO_CONTEXTO_BOM + "\n- acrescentado depois da auditoria\n", encoding="utf-8")
    rc, _, err = kd(script, h, "selar", aud)
    assert rc == 23 and "audite de novo" in err


@pytest.mark.parametrize("itens", [
    [item(1, "erro", "baixa")], [item(1, "invencao", "baixa")],
    [item(1, "omissao", "alta")], [item(1, "omissao", "media")]])
def test_selar_com_item_em_aberto_sai_24(tmp_path, script, itens):
    h, pasta = cd.cria_casa(tmp_path)
    aud, m = auditoria(tmp_path, h, pasta)
    relatorio(aud, m, itens)
    rc, _, err = kd(script, h, "selar", aud)
    assert rc == 24 and "em aberto" in err


def test_selar_omissao_baixa_nao_bloqueia(tmp_path, script):
    h, pasta = cd.cria_casa(tmp_path)
    aud, m = auditoria(tmp_path, h, pasta)
    relatorio(aud, m, [item(1, "omissao", "baixa")])
    assert kd(script, h, "selar", aud)[0] == 0


def test_o_gate_do_script_e_o_do_comando(script):
    from koine import troca
    m = modulo(script)
    tipos, gravs, sits = ("erro", "invencao", "omissao"), ("alta", "media", "baixa"), ("aberto", "resolvido", "cortado-de-proposito")
    tabela = [item(f"{t}{g}{s}", t, g, s) for t in tipos for g in gravs for s in sits]
    assert [i["id"] for i in m.abertos(tabela)] == [i["id"] for i in troca._itens_abertos(tabela)]


# ---------------------------------------------------------------- decidir
def _selado(tmp_path, script, itens):
    h, pasta = cd.cria_casa(tmp_path)
    aud, m = auditoria(tmp_path, h, pasta)
    relatorio(aud, m, itens)
    kd(script, h, "selar", aud)
    return h, pasta, aud


def test_decidir_corte_de_omissao_media_libera_a_troca(tmp_path, script):
    h, pasta, aud = _selado(tmp_path, script, [item(1, "omissao", "media")])
    assert kd(script, h, "selar", aud)[0] == 24
    rc, _, err = kd(script, h, "decidir", aud, 1, "--motivo", "o dono decidiu que o detalhe não é durável")
    assert rc == 0, err
    rel = json.loads((aud / "relatorio.json").read_text())
    assert rel["itens"][0]["situacao"] == "cortado-de-proposito" and "durável" in rel["itens"][0]["decisao"]["motivo"]
    rc, out, err = koine(h, "trocar", "aplicar", aud)
    assert rc == 0, err


@pytest.mark.parametrize("it", [item(1, "omissao", "alta"), item(1, "erro", "media"), item(1, "invencao", "baixa")])
def test_decidir_recusa_o_que_nao_e_do_dono(tmp_path, script, it):
    h, pasta, aud = _selado(tmp_path, script, [it])
    rc, _, err = kd(script, h, "decidir", aud, 1, "--motivo", "quero cortar")
    assert rc == 25 and "voltam ao destilado" in err


def test_decidir_exige_selo_motivo_e_item_existente(tmp_path, script):
    h, pasta, aud = _selado(tmp_path, script, [item(1, "omissao", "media")])
    assert kd(script, h, "decidir", aud, 9, "--motivo", "x")[0] == 2
    assert kd(script, h, "decidir", aud, 1, "--motivo", "  ")[0] == 2
    h2, pasta2 = cd.cria_casa(tmp_path / "outra")
    aud2, m2 = auditoria(tmp_path / "outra", h2, pasta2)
    relatorio(aud2, m2, [item(1, "omissao", "media")])
    assert kd(script, h2, "decidir", aud2, 1, "--motivo", "x")[0] == 2   # não selado


# ---------------------------------------------------------------- números
def _par(tmp_path, original, destilado):
    (tmp_path / "o.md").write_text(original, encoding="utf-8")
    (tmp_path / "d.md").write_text(destilado, encoding="utf-8")
    return tmp_path / "o.md", tmp_path / "d.md"


def test_numeros_iguais_passam(tmp_path, script):
    o, d = _par(tmp_path, cd.ORIGINAL_CONTEXTO, cd.ORIGINAL_CONTEXTO)
    rc, out, _ = kd(script, tmp_path, "conferir-numeros", o, d)
    assert rc == 0 and "sem divergência" in out


def test_numero_arredondado_ou_inventado_no_destilado_sai_20(tmp_path, script):
    o, d = _par(tmp_path, cd.ORIGINAL_CONTEXTO, cd.DESTILADO_CONTEXTO_DEFEITUOSO)
    rc, out, _ = kd(script, tmp_path, "conferir-numeros", o, d)
    assert rc == 20
    assert "1.200" in out and "13" in out


def test_numero_do_agente_arredondado_sai_20(tmp_path, script):
    o, d = _par(tmp_path, cd.ORIGINAL_AGENTE, cd.DESTILADO_AGENTE_DEFEITUOSO)
    rc, out, _ = kd(script, tmp_path, "conferir-numeros", o, d)
    assert rc == 20 and "24" in out


def test_corte_sem_justificativa_sai_21_e_com_justificativa_passa(tmp_path, script):
    o, d = _par(tmp_path, cd.ORIGINAL_CONTEXTO, cd.DESTILADO_CONTEXTO_BOM)
    rc, out, _ = kd(script, tmp_path, "conferir-numeros", o, d)
    assert rc == 21 and "24/11/2026" in out and "14/12/2026" in out
    j = tmp_path / "j.json"
    j.write_text(json.dumps(cd.JUSTIFICATIVAS_CONTEXTO_BOM), encoding="utf-8")
    rc, out, _ = kd(script, tmp_path, "conferir-numeros", o, d, "--justificativas", j)
    assert rc == 0, out


def test_numero_novo_justificado_passa(tmp_path, script):
    o, d = _par(tmp_path, "- 17/12/2026: pedido PED-1234\n", "- 17/12/2026: pedido PED-1234\n- atualizado em 20/12/2026\n")
    assert kd(script, tmp_path, "conferir-numeros", o, d)[0] == 20
    j = tmp_path / "j.json"
    j.write_text(json.dumps({"novos": {"20/12/2026": "data da destilação"}}), encoding="utf-8")
    assert kd(script, tmp_path, "conferir-numeros", o, d, "--justificativas", j)[0] == 0


def test_justificativa_por_expressao_cobre_um_log_inteiro(tmp_path, script):
    log = "".join(f"- {d:02d}/11/2026: entrada do log\n" for d in range(10, 28))
    o, d = _par(tmp_path, "- regra estável de 02/12/2026\n" + log, "- regra estável de 02/12/2026\n")
    assert kd(script, tmp_path, "conferir-numeros", o, d)[0] == 21
    j = tmp_path / "j.json"
    j.write_text(json.dumps({"cortados": {r"re:\d{2}/11/2026": "log de novembro sem valor durável"}}), encoding="utf-8")
    rc, out, _ = kd(script, tmp_path, "conferir-numeros", o, d, "--justificativas", j)
    assert rc == 0, out
    j.write_text(json.dumps({"cortados": {r"re:\d{2}/12/2026": "outro mês: não cobre"}}), encoding="utf-8")
    assert kd(script, tmp_path, "conferir-numeros", o, d, "--justificativas", j)[0] == 21
    j.write_text(json.dumps({"cortados": {r"re:\d{2}/11": "só um pedaço do token: a expressão casa por inteiro"}}), encoding="utf-8")
    assert kd(script, tmp_path, "conferir-numeros", o, d, "--justificativas", j)[0] == 21
    j.write_text(json.dumps({"cortados": {"re:(aberta": "expressão quebrada"}}), encoding="utf-8")
    assert kd(script, tmp_path, "conferir-numeros", o, d, "--justificativas", j)[0] == 2


def test_justificativa_por_linha_cobre_o_log_sem_liberar_o_mesmo_numero_em_outra_linha(tmp_path, script):
    log = "".join(f"- {d:02d}/11/2026: passo {d + 100} do log de teste\n" for d in range(10, 28))
    orig = "- regra: o lote 117 é o de teste\n" + log
    o, d = _par(tmp_path, orig, "- regra: o lote 117 é o de teste\n")
    j = tmp_path / "j.json"
    j.write_text(json.dumps({"cortados": {r"linha:passo \d+ do log de teste": "log de teste sem valor durável"}}), encoding="utf-8")
    rc, out, _ = kd(script, tmp_path, "conferir-numeros", o, d, "--justificativas", j)
    assert rc == 0, out
    # o 117 também está numa linha de regra: se a regra fosse cortada, a justificativa do log não a cobre
    o2, d2 = _par(tmp_path, orig, "- sobrou nada\n")
    rc, out, _ = kd(script, tmp_path, "conferir-numeros", o2, d2, "--justificativas", j)
    assert rc == 20 or rc == 21
    assert "117" in out or "sobrou" in out
    j.write_text(json.dumps({"cortados": {"linha:(aberta": "expressão quebrada"}}), encoding="utf-8")
    assert kd(script, tmp_path, "conferir-numeros", o, d, "--justificativas", j)[0] == 2


def test_saida_longa_e_resumida_e_tudo_lista_todos(tmp_path, script):
    log = "".join(f"- {d:02d}/11/2026: passo\n" for d in range(1, 29)) + "".join(f"- {d:02d}/12/2026: passo\n" for d in range(1, 29))
    o, d = _par(tmp_path, log, "- nada\n")
    rc, out, _ = kd(script, tmp_path, "conferir-numeros", o, d)
    assert rc == 21 and "e mais 36" in out and "Total: 56" in out and len(out.splitlines()) < 30
    rc, out, _ = kd(script, tmp_path, "conferir-numeros", o, d, "--tudo")
    assert len([l for l in out.splitlines() if l.startswith("no original")]) == 56


def test_justificativa_sem_motivo_nao_vale(tmp_path, script):
    o, d = _par(tmp_path, cd.ORIGINAL_CONTEXTO, cd.DESTILADO_CONTEXTO_BOM)
    j = tmp_path / "j.json"
    j.write_text(json.dumps({"cortados": {"24/11/2026": "", "14/12/2026": "x"}}), encoding="utf-8")
    assert kd(script, tmp_path, "conferir-numeros", o, d, "--justificativas", j)[0] == 21


def test_destilado_bom_do_agente_passa_sem_justificativa(tmp_path, script):
    o, d = _par(tmp_path, cd.ORIGINAL_AGENTE, cd.DESTILADO_AGENTE_BOM)
    assert kd(script, tmp_path, "conferir-numeros", o, d)[0] == 0


def test_data_em_outro_formato_e_identificador_trocado_sao_apontados(tmp_path, script):
    o, d = _par(tmp_path, "- 17/12/2026: ver #1385 e PED-20261209-07\n", "- 2026-12-17: ver #1386 e PED-20261209-08\n")
    rc, out, _ = kd(script, tmp_path, "conferir-numeros", o, d)
    assert rc == 20
    for t in ("2026-12-17", "#1386", "20261209-08"):
        assert t in out


def test_algarismo_solto_nao_e_ruido_apontado(tmp_path, script):
    o, d = _par(tmp_path, "1. um item de 3 dias\n", "2. um item de 5 dias\n")
    assert kd(script, tmp_path, "conferir-numeros", o, d)[0] == 0


def test_numeros_nao_imprimem_o_texto_das_linhas(tmp_path, script):
    o, d = _par(tmp_path, cd.ORIGINAL_CONTEXTO, cd.DESTILADO_CONTEXTO_DEFEITUOSO)
    _, out, err = kd(script, tmp_path, "conferir-numeros", o, d)
    assert "Marta" not in out + err and "Sistema Alfa" not in out + err
    for linha in cd.DESTILADO_CONTEXTO_DEFEITUOSO.splitlines():
        assert len(linha) < 20 or linha.strip() not in out + err


def test_a_ficha_do_destilado_bom_e_a_do_original():
    from koine import frontmatter
    for nome, (orig, bom, ruim, _, _) in cd.PARES.items():
        assert frontmatter.ler(orig)[0] == frontmatter.ler(bom)[0] == frontmatter.ler(ruim)[0], nome


# ---------------------------------------------------------------- teste de efeito
def _perguntas(n=18, armadilha=True):
    qs = [{"id": i, "pergunta": f"pergunta {i}", "chave": f"resposta{i}\\b", "fonte": f"linha {i}"} for i in range(1, n + 1)]
    if armadilha:
        qs[-1] = {"id": n, "pergunta": "isto consta?", "chave": "não consta", "fonte": "nenhuma", "armadilha": True}
    return qs


def _respostas(n, certas):
    return {str(i): (f"resposta{i}" if i in certas and i != n else "não consta" if i == n and i in certas else "não sei") for i in range(1, n + 1)}


def _placar(tmp_path, script, qs, certas_o, certas_d, n=18):
    (tmp_path / "q.json").write_text(json.dumps(qs), encoding="utf-8")
    (tmp_path / "ro.json").write_text(json.dumps(_respostas(n, certas_o)), encoding="utf-8")
    (tmp_path / "rd.json").write_text(json.dumps(_respostas(n, certas_d)), encoding="utf-8")
    return kd(script, tmp_path, "placar", tmp_path / "q.json", tmp_path / "ro.json", tmp_path / "rd.json")


def test_placar_igual_ao_original_passa(tmp_path, script):
    rc, out, _ = _placar(tmp_path, script, _perguntas(), set(range(1, 19)), set(range(1, 19)))
    assert rc == 0 and "razão 1.00" in out


def test_placar_17_de_18_contra_18_reprova_e_17_contra_17_passa(tmp_path, script):
    rc, out, err = _placar(tmp_path, script, _perguntas(), set(range(1, 19)), set(range(1, 18)))
    assert rc == 26 and "pergunta 18" in out and "perdeu informação" in err
    assert _placar(tmp_path, script, _perguntas(), set(range(1, 18)), set(range(1, 18)))[0] == 0


def test_placar_o_limiar_e_95_por_cento(tmp_path, script):
    # 20 perguntas: o original acerta 20 e o destilado 19 = 0,95 (passa); 18 = 0,90 (reprova)
    assert _placar(tmp_path, script, _perguntas(20), set(range(1, 21)), set(range(1, 20)), n=20)[0] == 0
    assert _placar(tmp_path, script, _perguntas(20), set(range(1, 21)), set(range(1, 19)), n=20)[0] == 26


def test_placar_pede_18_perguntas_a_armadilha_e_gabarito_valido(tmp_path, script):
    assert _placar(tmp_path, script, _perguntas(17), set(range(1, 18)), set(range(1, 18)), n=17)[0] == 2
    assert _placar(tmp_path, script, _perguntas(18, armadilha=False), set(range(1, 19)), set(range(1, 19)))[0] == 2
    ruim = _perguntas()
    ruim[0]["chave"] = "(aberto"
    assert _placar(tmp_path, script, ruim, set(range(1, 19)), set(range(1, 19)))[0] == 2
    sem_fonte = _perguntas()
    sem_fonte[0]["fonte"] = ""
    assert _placar(tmp_path, script, sem_fonte, set(range(1, 19)), set(range(1, 19)))[0] == 2


def test_placar_original_que_nao_acerta_nada_e_entrada_invalida(tmp_path, script):
    assert _placar(tmp_path, script, _perguntas(), set(), set(range(1, 19)))[0] == 2


def test_placar_a_armadilha_so_acerta_com_nao_consta(tmp_path, script):
    qs = _perguntas()
    (tmp_path / "q.json").write_text(json.dumps(qs), encoding="utf-8")
    ro = _respostas(18, set(range(1, 19)))
    rd = dict(ro)
    rd["18"] = "sim, consta e é 42"
    (tmp_path / "ro.json").write_text(json.dumps(ro), encoding="utf-8")
    (tmp_path / "rd.json").write_text(json.dumps(rd), encoding="utf-8")
    rc, _, _ = kd(script, tmp_path, "placar", tmp_path / "q.json", tmp_path / "ro.json", tmp_path / "rd.json")
    assert rc == 26


# ---------------------------------------------------------------- do comando de ponta a ponta
def test_fluxo_completo_ate_a_troca_com_backup(tmp_path, script):
    h, pasta = cd.cria_casa(tmp_path)
    aud, m = auditoria(tmp_path, h, pasta)
    assert kd(script, h, "brief", aud)[0] == 0
    j = tmp_path / "j.json"
    j.write_text(json.dumps(cd.JUSTIFICATIVAS_CONTEXTO_BOM), encoding="utf-8")
    assert kd(script, h, "conferir-numeros", aud / "original.md", aud / "destilado.md", "--justificativas", j)[0] == 0
    relatorio(aud, m, [item(1, "omissao", "baixa")])
    assert kd(script, h, "selar", aud)[0] == 0
    rc, out, err = koine(h, "trocar", "aplicar", aud)
    assert rc == 0, err
    assert (pasta / "CONTEXTO.md").read_text(encoding="utf-8") == cd.DESTILADO_CONTEXTO_BOM
    assert (pasta / "CONTEXTO.md.bak").read_text(encoding="utf-8") == cd.ORIGINAL_CONTEXTO


def test_alta_em_aberto_nao_troca_e_o_arquivo_fica_como_estava(tmp_path, script):
    h, pasta = cd.cria_casa(tmp_path)
    aud, m = auditoria(tmp_path, h, pasta, destilado=cd.DESTILADO_CONTEXTO_DEFEITUOSO)
    relatorio(aud, m, [item(1, "erro", "alta", desc="prazo de 5 dias onde o original diz 3")])
    assert kd(script, h, "selar", aud)[0] == 24
    rc, _, err = koine(h, "trocar", "aplicar", aud)
    assert rc == 16 and "em aberto" in err
    assert (pasta / "CONTEXTO.md").read_text(encoding="utf-8") == cd.ORIGINAL_CONTEXTO
    assert not (pasta / "CONTEXTO.md.bak").exists()


def test_destilado_mudado_depois_do_selo_e_recusado_pelo_comando(tmp_path, script):
    h, pasta = cd.cria_casa(tmp_path)
    aud, m = auditoria(tmp_path, h, pasta)
    relatorio(aud, m, [])
    assert kd(script, h, "selar", aud)[0] == 0
    (aud / "destilado.md").write_text(cd.DESTILADO_CONTEXTO_BOM + "\n- depois do selo\n", encoding="utf-8")
    rc, _, err = koine(h, "trocar", "aplicar", aud)
    assert rc == 15
    assert (pasta / "CONTEXTO.md").read_text(encoding="utf-8") == cd.ORIGINAL_CONTEXTO


def test_a_sessao_que_destila_grava_no_arquivo_e_a_troca_recusa(tmp_path, script):
    h, pasta = cd.cria_casa(tmp_path)
    aud, m = auditoria(tmp_path, h, pasta)
    relatorio(aud, m, [])
    assert kd(script, h, "selar", aud)[0] == 0
    (pasta / "CONTEXTO.md").write_text(cd.ORIGINAL_CONTEXTO + "- gravado pela sessão durante a destilação\n", encoding="utf-8")
    rc, _, err = koine(h, "trocar", "aplicar", aud)
    assert rc == 13 and "prepare de novo" in err


def test_destilar_o_agente_pelo_mesmo_caminho(tmp_path, script):
    h, pasta = cd.cria_casa(tmp_path)
    alvo = h / ".config/koine/agentes/agente-exemplo.md"
    aud = tmp_path / "aud-agente"
    assert koine(h, "trocar", "preparar", alvo, aud, "--tipo", "agente")[0] == 0
    (aud / "destilado.md").write_text(cd.DESTILADO_AGENTE_BOM, encoding="utf-8")
    m = json.loads((aud / "MANIFESTO.json").read_text())["marcador"]
    relatorio(aud, m, [])
    assert kd(script, h, "selar", aud)[0] == 0
    assert koine(h, "trocar", "aplicar", aud)[0] == 0
    assert alvo.read_text(encoding="utf-8") == cd.DESTILADO_AGENTE_BOM


def test_a_pasta_de_auditoria_dentro_da_configuracao_e_recusada(tmp_path, script):
    h, pasta = cd.cria_casa(tmp_path)
    rc, _, err = koine(h, "trocar", "preparar", pasta / "CONTEXTO.md", h / ".config/koine/auditoria", "--tipo", "contexto")
    assert rc == 12
    assert not (h / ".config/koine/auditoria").exists()


# ---------------------------------------------------------------- a skill
def test_a_skill_tem_ficha_valida_e_o_script_ao_lado():
    texto = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n", texto, re.S)
    assert m
    campos = dict(re.findall(r"^([\w-]+):\s*(.*)$", m.group(1), re.M))
    assert campos["name"] == "kn-07-destila-contexto" == SKILL.name
    assert 0 < len(campos["description"]) <= 1024
    assert (SKILL / "koine_destilacao.py").is_file()


def test_a_skill_cita_o_que_o_script_e_o_produto_oferecem():
    texto = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    for cmd in ("inventariar", "brief", "registrar", "auditar", "efeito", "koine validar", "selar", "decidir", "conferir-numeros", "placar", "koine trocar preparar", "koine trocar aplicar",
                "kn-06-transfere-conhecimento", "kn-12-prepara-contexto"):
        assert cmd in texto, cmd
    assert "/home/" not in texto and "/Users/" not in texto


# --- emendas do dev-10 (18/12/2026) --------------------------------------------
# ---------------------------------------------------------------- a trava do laço de reauditoria (bloqueio 1)
def test_registrar_grava_o_hash_do_destilado_antes_da_auditoria(tmp_path, script):
    h, pasta = cd.cria_casa(tmp_path)
    aud, m = auditoria(tmp_path, h, pasta)
    rc, out, err = kd(script, h, "registrar", aud)
    assert rc == 0, err
    reg = json.loads((aud / "auditoria.json").read_text())
    assert reg["sha256_destilado"] == _sha(aud / "destilado.md") and reg["estado"] == "aguardando"


def test_registrar_move_o_relatorio_da_rodada_anterior(tmp_path, script):
    h, pasta = cd.cria_casa(tmp_path)
    aud, m = auditoria(tmp_path, h, pasta)
    (aud / "relatorio.json").write_text('{"velho": true}', encoding="utf-8")
    assert kd(script, h, "registrar", aud)[0] == 0
    assert (aud / "relatorio-anterior-1.json").read_text() == '{"velho": true}' and not (aud / "relatorio.json").exists()


def test_selar_sem_registro_da_auditoria_sai_23(tmp_path, script):
    """Sem o hash gravado ANTES da auditoria, o selo só provaria que o destilado não mudou desde o selo."""
    h, pasta = cd.cria_casa(tmp_path)
    aud, m = auditoria(tmp_path, h, pasta)
    relatorio(aud, m, [], registrar=False)
    rc, _, err = kd(script, h, "selar", aud)
    assert rc == 23 and "registrar" in err


def test_destilado_trocado_depois_da_auditoria_nao_passa_pelo_selo_nem_pelo_laço_dos_comandos(tmp_path, script):
    """O caso medido pelo dev-10: com os comandos legítimos, um destilado com prazo e executor trocados depois da
    auditoria era selado e trocado."""
    h, pasta = cd.cria_casa(tmp_path)
    aud, m = auditoria(tmp_path, h, pasta)
    assert kd(script, h, "registrar", aud)[0] == 0
    relatorio(aud, m, [item(1, "omissao", "media")])
    assert kd(script, h, "selar", aud)[0] == 24
    (aud / "destilado.md").write_text(cd.DESTILADO_CONTEXTO_BOM + "\nPrazo: 31/12. Quem executa: o agente.\n", encoding="utf-8")
    assert kd(script, h, "decidir", aud, 1, "--motivo", "o dono aceita")[0] == 0
    rc, _, err = kd(script, h, "selar", aud)
    assert rc == 23, err
    assert koine(h, "trocar", "aplicar", aud)[0] != 0
    assert (pasta / "CONTEXTO.md").read_text(encoding="utf-8") == cd.ORIGINAL_CONTEXTO


@pytest.mark.parametrize("edita", ["resolver", "remover-item", "mudar-gravidade", "item-novo"])
def test_relatorio_editado_a_mao_depois_do_auditor_sai_22(tmp_path, script, edita):
    h, pasta = cd.cria_casa(tmp_path)
    aud, m = auditoria(tmp_path, h, pasta)
    relatorio(aud, m, [item(1, "erro", "alta"), item(2, "omissao", "baixa")])
    assert kd(script, h, "selar", aud)[0] == 24                    # o auditor achou um erro alto
    rel = json.loads((aud / "relatorio.json").read_text())
    if edita == "resolver":
        rel["itens"][0]["situacao"] = "resolvido"
    elif edita == "remover-item":
        rel["itens"] = rel["itens"][1:]
    elif edita == "mudar-gravidade":
        rel["itens"][0]["gravidade"] = "baixa"
    else:
        rel["itens"].append(item(3, "omissao", "baixa"))
    (aud / "relatorio.json").write_text(json.dumps(rel), encoding="utf-8")
    rc, _, err = kd(script, h, "selar", aud)
    assert rc == 22 and "depois do auditor" in err


def test_cortar_sem_registrar_a_decisao_do_dono_sai_22(tmp_path, script):
    h, pasta = cd.cria_casa(tmp_path)
    aud, m = auditoria(tmp_path, h, pasta)
    relatorio(aud, m, [item(1, "omissao", "media")])
    assert kd(script, h, "selar", aud)[0] == 24
    rel = json.loads((aud / "relatorio.json").read_text())
    rel["itens"][0]["situacao"] = "cortado-de-proposito"            # à mão, sem `decidir`
    (aud / "relatorio.json").write_text(json.dumps(rel), encoding="utf-8")
    assert kd(script, h, "selar", aud)[0] == 22


def test_hash_do_destilado_escrito_pelo_auditor_que_nao_bate_sai_22(tmp_path, script):
    h, pasta = cd.cria_casa(tmp_path)
    aud, m = auditoria(tmp_path, h, pasta)
    relatorio(aud, m, [])
    rel = json.loads((aud / "relatorio.json").read_text())
    rel["sha256_destilado"] = "0" * 64
    (aud / "relatorio.json").write_text(json.dumps(rel), encoding="utf-8")
    assert kd(script, h, "selar", aud)[0] == 22


def test_selar_duas_vezes_depois_de_decidir_continua_valendo(tmp_path, script):
    h, pasta = cd.cria_casa(tmp_path)
    aud, m = auditoria(tmp_path, h, pasta)
    relatorio(aud, m, [item(1, "omissao", "media")])
    assert kd(script, h, "selar", aud)[0] == 24
    assert kd(script, h, "decidir", aud, 1, "--motivo", "não é durável")[0] == 0
    assert kd(script, h, "selar", aud)[0] == 0
    assert koine(h, "trocar", "aplicar", aud)[0] == 0


def test_auditar_registra_antes_de_lancar_o_cliente(tmp_path, script):
    h, aud, modelo = _pronta_para_auditar(tmp_path, script)
    falso = _cliente_falso(tmp_path)
    # o cliente falso, ao rodar, lê o registro: ele já tem de existir (hash gravado ANTES)
    falso.write_text(falso.read_text().replace("exit 0", "cp auditoria.json fake-registro.json\nexit 0"), encoding="utf-8")
    rc, _, err = kd(script, h, "auditar", aud, "--cliente", "claude",
                    env_extra={"KOINE_DEST_CLIENTE_CMD": str(falso), "FAKE_RELATORIO": str(modelo)})
    assert rc == 0, err
    antes = json.loads((aud / "fake-registro.json").read_text())
    assert antes["sha256_destilado"] == _sha(aud / "destilado.md")
    depois = json.loads((aud / "auditoria.json").read_text())
    assert depois["estado"] == "auditado" and (aud / "relatorio-do-auditor.json").is_file()


# ---------------------------------------------------------------- o ambiente do filho (bloqueio 4)
def test_o_filtro_do_ambiente_cobre_toda_variavel_de_entrega_de_contexto_do_registry(tmp_path, script, monkeypatch):
    from koine import adapters
    from koine.contexto import ContextoMontado
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    pasta = tmp_path / "trab"
    pasta.mkdir()
    for nome in ("u.md", "k.md", "a.md", "c.md"):
        (tmp_path / nome).write_text("# x", encoding="utf-8")
    cm = ContextoMontado(usuario_path=str(tmp_path / "u.md"), koine_path=str(tmp_path / "k.md"),
                         agente_path=str(tmp_path / "a.md"), contexto_path=str(tmp_path / "c.md"), pasta_abs=str(pasta))
    chaves = set()
    for nome in adapters.REGISTRY:
        chaves |= set(adapters.get(nome).renderizar(cm).env_vars)
    assert chaves, "o REGISTRY não declarou nenhuma variável: o teste não mede nada"
    faltando = chaves - set(modulo(script).VARIAVEIS_DE_CONTEXTO)
    assert not faltando, f"o auditor herdaria o contexto do Koine por {sorted(faltando)}"


def test_auditar_tira_do_filho_as_variaveis_do_opencode_e_do_copilot(tmp_path, script):
    h, aud, modelo = _pronta_para_auditar(tmp_path, script)
    falso = _cliente_falso(tmp_path)
    falso.write_text(falso.read_text().replace("exit 0", 'echo "${OPENCODE_CONFIG:-vazia}|${COPILOT_CUSTOM_INSTRUCTIONS_DIRS:-vazia}" > fake-env2.txt\nexit 0'), encoding="utf-8")
    rc, _, err = kd(script, h, "auditar", aud, "--cliente", "opencode", env_extra={
        "KOINE_DEST_CLIENTE_CMD": str(falso), "FAKE_RELATORIO": str(modelo),
        "OPENCODE_CONFIG": "/x/bundle.json", "COPILOT_CUSTOM_INSTRUCTIONS_DIRS": "/x/bundle"})
    assert rc == 0, err
    assert (aud / "fake-env2.txt").read_text().strip() == "vazia|vazia"


def test_cliente_que_estoura_o_tempo_sai_29(tmp_path, script):
    h, aud, modelo = _pronta_para_auditar(tmp_path, script)
    lento = tmp_path / "lento.sh"
    lento.write_text("#!/bin/sh\nexec sleep 5\n", encoding="utf-8")
    lento.chmod(0o755)
    rc, _, err = kd(script, h, "auditar", aud, "--cliente", "claude",
                    env_extra={"KOINE_DEST_CLIENTE_CMD": str(lento), "KOINE_DEST_TIMEOUT": "1"})
    assert rc == 29 and "não rodou" in err


# ---------------------------------------------------------------- o gate do script é o do comando (com a regra nova)
def test_o_gate_do_script_continua_o_do_comando_com_a_regra_estrita(script):
    from koine import troca
    m = modulo(script)
    tipos, gravs, sits = ("erro", "invencao", "omissao"), ("alta", "media", "baixa"), ("aberto", "resolvido", "cortado-de-proposito")
    tabela = [item(f"{t}{g}{s}", t, g, s) for t in tipos for g in gravs for s in sits]
    assert [i["id"] for i in m.abertos(tabela)] == [i["id"] for i in troca._itens_abertos(tabela)]
    assert m.abertos([item("x", "erro", "alta", "cortado-de-proposito")])        # erro cortado continua em aberto


# ---------------------------------------------------------------- teste de efeito executável (bloqueio 3)
def _cliente_de_efeito(tmp_path, perguntas, certas_original, certas_destilado, n=18):
    """Cliente falso do teste de efeito: no `cego/` grava as perguntas; fora dele responde (JSON) conforme o material que
    recebeu por stdin (o original traz a marca ORIGINAL-DE-TESTE)."""
    (tmp_path / "q.json").write_text(json.dumps(perguntas), encoding="utf-8")
    (tmp_path / "ro.json").write_text(json.dumps(_respostas(n, certas_original)), encoding="utf-8")
    (tmp_path / "rd.json").write_text(json.dumps(_respostas(n, certas_destilado)), encoding="utf-8")
    s = tmp_path / "cliente-efeito.sh"
    s.write_text("#!/bin/sh\ncat > stdin.txt\ncase \"$PWD\" in\n"
                 f"  *cego) cp {tmp_path}/q.json perguntas.json; echo ok ;;\n"
                 f"  *) if grep -q 'ORIGINAL-DE-TESTE' stdin.txt; then cat {tmp_path}/ro.json; else cat {tmp_path}/rd.json; fi ;;\n"
                 "esac\n"
                 "echo \"$@\" >> args.txt\n", encoding="utf-8")
    s.chmod(0o755)
    return s


def _aud_para_efeito(tmp_path, script):
    h, pasta = cd.cria_casa(tmp_path)
    aud, m = auditoria(tmp_path, h, pasta, original=cd.ORIGINAL_CONTEXTO + "\nORIGINAL-DE-TESTE\n")
    return h, aud


def test_efeito_roda_o_teste_com_cliente_cru_sem_ferramentas_e_da_o_placar(tmp_path, script):
    h, aud = _aud_para_efeito(tmp_path, script)
    cli_ = _cliente_de_efeito(tmp_path, _perguntas(), set(range(1, 19)), set(range(1, 19)))
    rc, out, err = kd(script, h, "efeito", aud, "--cliente", "claude", env_extra={"KOINE_DEST_CLIENTE_CMD": str(cli_)})
    assert rc == 0, err + out
    assert "razão 1.00" in out
    ef = aud / "efeito"
    assert (ef / "perguntas.json").is_file() and (ef / "respostas-original.json").is_file() and (ef / "respostas-destilado.json").is_file()
    args = (ef / "args.txt").read_text() if (ef / "args.txt").exists() else (ef / "cego" / "args.txt").read_text()
    # o agente CEGO só tem o original (não o destilado) e quem responde não tem ferramentas
    assert not (ef / "cego" / "destilado.md").exists()
    assert "--tools" in (ef / "args.txt").read_text()
    # quem responde recebe as perguntas, nunca o gabarito nem a fonte
    entrada = (ef / "stdin.txt").read_text()
    assert "pergunta 1" in entrada and "resposta1" not in entrada and "linha 1" not in entrada


def test_efeito_destilado_que_perde_informacao_sai_26(tmp_path, script):
    h, aud = _aud_para_efeito(tmp_path, script)
    cli_ = _cliente_de_efeito(tmp_path, _perguntas(), set(range(1, 19)), set(range(1, 13)))
    rc, out, err = kd(script, h, "efeito", aud, "--cliente", "claude", env_extra={"KOINE_DEST_CLIENTE_CMD": str(cli_)})
    assert rc == 26


def test_efeito_sem_lancador_diz_o_caminho_manual(tmp_path, script):
    h, aud = _aud_para_efeito(tmp_path, script)
    rc, _, err = kd(script, h, "efeito", aud, "--cliente", "outro")
    assert rc == 27 and "FORA do Koine" in err and "sem ferramentas" in err
