"""#1703 — `koine trocar`: a troca do arquivo destilado, com cópia do original e
sem nunca deixar o arquivo faltar. Casas sintéticas; nada de dado real."""
import hashlib
import json
import os
import sys

import pytest

from koine import cli, troca

ORIGINAL = "---\ntype: contexto\nescopo: x\ndominios: [tecnologia]\n---\n\n# Pasta\n\nlinha 1\nlinha 2\n"
DESTILADO = "---\ntype: contexto\nescopo: x\ndominios: [tecnologia]\n---\n\n# Pasta\n\nlinha 1\n"


def sha(b):
    return hashlib.sha256(b).hexdigest()


@pytest.fixture
def casa(tmp_path, monkeypatch):
    home = tmp_path / "home"
    (home / ".config" / "koine").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))
    pasta = tmp_path / "trab"
    pasta.mkdir()
    alvo = pasta / "CONTEXTO.md"
    alvo.write_text(ORIGINAL, encoding="utf-8")
    aud = tmp_path / "auditoria"
    return {"home": home, "alvo": alvo, "aud": aud, "tmp": tmp_path}


def _relatorio(aud, itens=(), **extra):
    man = json.loads((aud / "MANIFESTO.json").read_text(encoding="utf-8"))
    rel = {"formato": 1, "marcador": man["marcador"],
           "sha256_destilado": sha((aud / "destilado.md").read_bytes()), "itens": list(itens)}
    rel.update(extra)
    (aud / "relatorio.json").write_text(json.dumps(rel), encoding="utf-8")
    return rel


def _prepara(casa, destilado=DESTILADO):
    assert troca.preparar(str(casa["alvo"]), str(casa["aud"]), "contexto") == 0
    (casa["aud"] / "destilado.md").write_text(destilado, encoding="utf-8")


def test_preparar_copia_o_original_e_grava_o_manifesto(casa):
    _prepara(casa)
    man = json.loads((casa["aud"] / "MANIFESTO.json").read_text(encoding="utf-8"))
    assert man["formato"] == 1 and man["tipo"] == "contexto"
    assert man["sha256_original"] == sha(casa["alvo"].read_bytes())
    assert man["alvo"] == str(casa["alvo"]) and len(man["marcador"]) == 16
    assert (casa["aud"] / "original.md").read_bytes() == casa["alvo"].read_bytes()


def test_caminho_feliz_troca_guarda_bak_e_nao_toca_o_resto(casa):
    _prepara(casa)
    _relatorio(casa["aud"])
    assert troca.aplicar(str(casa["aud"])) == 0
    assert casa["alvo"].read_text(encoding="utf-8") == DESTILADO
    bak = casa["alvo"].parent / "CONTEXTO.md.bak"
    assert bak.read_text(encoding="utf-8") == ORIGINAL
    assert sorted(os.listdir(casa["alvo"].parent)) == ["CONTEXTO.md", "CONTEXTO.md.bak"]


def test_nao_sobrescreve_bak_anterior(casa):
    antigo = casa["alvo"].parent / "CONTEXTO.md.bak"
    antigo.write_text("de antes", encoding="utf-8")
    _prepara(casa)
    _relatorio(casa["aud"])
    assert troca.aplicar(str(casa["aud"])) == 0
    assert antigo.read_text(encoding="utf-8") == "de antes"
    assert (casa["alvo"].parent / "CONTEXTO.md.bak.1").read_text(encoding="utf-8") == ORIGINAL


def test_preserva_o_fim_de_linha_crlf_do_original(casa):
    casa["alvo"].write_bytes(ORIGINAL.replace("\n", "\r\n").encode())
    _prepara(casa)
    _relatorio(casa["aud"])
    assert troca.aplicar(str(casa["aud"])) == 0
    novo = casa["alvo"].read_bytes()
    assert b"\r\n" in novo and b"\n" not in novo.replace(b"\r\n", b"")


def test_recusa_se_o_arquivo_vivo_mudou_depois_da_preparacao(casa):
    _prepara(casa)
    _relatorio(casa["aud"])
    casa["alvo"].write_text(ORIGINAL + "gravado pela sessão\n", encoding="utf-8")
    assert troca.aplicar(str(casa["aud"])) == troca.ORIGINAL_MUDOU
    assert "gravado pela sessão" in casa["alvo"].read_text(encoding="utf-8")


def test_recusa_a_copia_do_original_adulterada(casa):
    _prepara(casa)
    _relatorio(casa["aud"])
    (casa["aud"] / "original.md").write_text("outra coisa", encoding="utf-8")
    assert troca.aplicar(str(casa["aud"])) == troca.ORIGINAL_MUDOU


@pytest.mark.skipif(sys.platform == "win32", reason="link simbólico pede privilégio no Windows")
def test_recusa_alvo_que_e_link_simbolico(casa):
    real = casa["tmp"] / "real.md"
    real.write_text(ORIGINAL, encoding="utf-8")
    casa["alvo"].unlink()
    os.symlink(real, casa["alvo"])
    assert troca.preparar(str(casa["alvo"]), str(casa["aud"]), "contexto") == troca.ALVO_PROIBIDO
    assert real.read_text(encoding="utf-8") == ORIGINAL


def test_recusa_alvo_dentro_do_vault_instalado(casa):
    vault = casa["home"] / ".local" / "share" / "koine"
    vault.mkdir(parents=True)
    f = vault / "KOINE.md"
    f.write_text(ORIGINAL, encoding="utf-8")
    assert troca.preparar(str(f), str(casa["aud"]), "contexto") == troca.ALVO_PROIBIDO


def test_recusa_pasta_de_auditoria_dentro_da_configuracao(casa):
    dentro = casa["home"] / ".config" / "koine" / "auditoria"
    assert troca.preparar(str(casa["alvo"]), str(dentro), "contexto") == troca.ALVO_PROIBIDO
    assert not dentro.exists()


def test_recusa_pasta_de_auditoria_dentro_de_pasta_referencias(casa):
    refs = casa["tmp"] / "refs"
    refs.mkdir()
    esc = casa["home"] / ".config" / "koine" / "escopos"
    esc.mkdir()
    (esc / "e.md").write_text(f"---\npasta-referencias: abs:{refs}\n---\n", encoding="utf-8")
    assert troca.preparar(str(casa["alvo"]), str(refs / "sub" / "aud"), "contexto") == troca.ALVO_PROIBIDO


def test_recusa_destilado_sem_a_ficha_do_original(casa):
    _prepara(casa, destilado="# Pasta\n\nlinha 1\n")
    _relatorio(casa["aud"])
    assert troca.aplicar(str(casa["aud"])) == troca.FICHA_ALTERADA
    assert casa["alvo"].read_text(encoding="utf-8") == ORIGINAL


def test_recusa_destilado_com_a_ficha_alterada(casa):
    _prepara(casa, destilado=DESTILADO.replace("escopo: x", "escopo: y"))
    _relatorio(casa["aud"])
    assert troca.aplicar(str(casa["aud"])) == troca.FICHA_ALTERADA


def test_recusa_relatorio_de_outra_pasta_de_auditoria(casa):
    _prepara(casa)
    _relatorio(casa["aud"])
    rel = json.loads((casa["aud"] / "relatorio.json").read_text(encoding="utf-8"))
    rel["marcador"] = "0000000000000000"
    (casa["aud"] / "relatorio.json").write_text(json.dumps(rel), encoding="utf-8")
    assert troca.aplicar(str(casa["aud"])) == troca.RELATORIO_VELHO


def test_recusa_relatorio_de_destilado_que_mudou_depois_da_auditoria(casa):
    _prepara(casa)
    _relatorio(casa["aud"])
    (casa["aud"] / "destilado.md").write_text(DESTILADO + "novo fato\n", encoding="utf-8")
    assert troca.aplicar(str(casa["aud"])) == troca.RELATORIO_VELHO


def _item(tipo, gravidade, situacao="aberto"):
    return {"id": "1", "tipo": tipo, "gravidade": gravidade, "situacao": situacao, "descricao": "d"}


@pytest.mark.parametrize("item", [_item("erro", "alta"), _item("erro", "baixa"), _item("invencao", "media"),
                                  _item("omissao", "alta"), _item("omissao", "media")])
def test_gate_recusa_o_que_esta_aberto(casa, item):
    _prepara(casa)
    _relatorio(casa["aud"], itens=[item])
    assert troca.aplicar(str(casa["aud"])) == troca.GATE_ABERTO
    assert casa["alvo"].read_text(encoding="utf-8") == ORIGINAL


@pytest.mark.parametrize("item", [_item("omissao", "media", "cortado-de-proposito"),
                                  _item("omissao", "media", "resolvido"),
                                  _item("omissao", "baixa"), _item("erro", "alta", "resolvido")])
def test_gate_aceita_decidido_e_baixa(casa, item):
    _prepara(casa)
    _relatorio(casa["aud"], itens=[item])
    assert troca.aplicar(str(casa["aud"])) == 0


def test_relatorio_ilegivel_ou_sem_formato_e_entrada_invalida(casa):
    _prepara(casa)
    (casa["aud"] / "relatorio.json").write_text("{nao é json", encoding="utf-8")
    assert troca.aplicar(str(casa["aud"])) == troca.ENTRADA_INVALIDA
    (casa["aud"] / "relatorio.json").write_text("[]", encoding="utf-8")
    assert troca.aplicar(str(casa["aud"])) == troca.ENTRADA_INVALIDA


def test_pasta_de_auditoria_sem_manifesto_e_entrada_invalida(casa):
    casa["aud"].mkdir()
    assert troca.aplicar(str(casa["aud"])) == troca.ENTRADA_INVALIDA


def test_o_arquivo_nunca_deixa_de_existir_durante_a_troca(casa, monkeypatch):
    _prepara(casa)
    _relatorio(casa["aud"])
    visto = []
    real = os.replace

    def espia(a, b):
        visto.append(os.path.exists(casa["alvo"]))      # no instante da troca o alvo ainda existe
        return real(a, b)
    monkeypatch.setattr(troca.os, "replace", espia)
    assert troca.aplicar(str(casa["aud"])) == 0
    assert visto == [True]


def test_sem_residuo_de_temporario_quando_a_escrita_falha(casa, monkeypatch):
    _prepara(casa)
    _relatorio(casa["aud"])
    monkeypatch.setattr(troca.os, "replace", lambda a, b: (_ for _ in ()).throw(OSError("disco cheio")))
    assert troca.aplicar(str(casa["aud"])) == troca.FALHA_DE_ESCRITA
    assert casa["alvo"].read_text(encoding="utf-8") == ORIGINAL
    assert not [n for n in os.listdir(casa["alvo"].parent) if n.endswith(".koine-tmp")]


def test_subcomando_koine_trocar_funciona_pelo_cli(casa, capsys):
    assert cli.main(["trocar", "preparar", str(casa["alvo"]), str(casa["aud"]), "--tipo", "contexto"]) == 0
    (casa["aud"] / "destilado.md").write_text(DESTILADO, encoding="utf-8")
    _relatorio(casa["aud"])
    assert cli.main(["trocar", "aplicar", str(casa["aud"])]) == 0
    assert casa["alvo"].read_text(encoding="utf-8") == DESTILADO
    assert cli.main(["trocar"]) == 2


def test_sessao_abre_igual_com_original_e_destilado_na_pasta_de_auditoria(koine_home, monkeypatch, tmp_path):
    """Critério 13: o destilado fica FORA da configuração e de pasta-referências, e
    por isso lançar a sessão não muda em nada."""
    monkeypatch.setenv("HOME", koine_home["home"])
    monkeypatch.setattr("koine.launch.lancar", lambda *a, **k: None)
    capturado = {}
    monkeypatch.setattr("koine.cli._materializar", lambda lanc, pasta: capturado.update(lanc=lanc))
    assert cli.main(["claude", "hermes", koine_home["trab"]]) == 0
    antes = dict(capturado["lanc"].arquivos_externos)
    aud = tmp_path / "auditoria"
    assert troca.preparar(os.path.join(koine_home["trab"], "CONTEXTO.md"), str(aud), "contexto") == 0
    (aud / "destilado.md").write_text("# destilado\n", encoding="utf-8")
    assert cli.main(["claude", "hermes", koine_home["trab"]]) == 0
    assert dict(capturado["lanc"].arquivos_externos) == antes


def test_preparar_recusa_pasta_de_auditoria_que_ja_tem_coisa(casa):
    _prepara(casa)
    antes = (casa["aud"] / "MANIFESTO.json").read_bytes()
    assert troca.preparar(str(casa["alvo"]), str(casa["aud"]), "contexto") == troca.ENTRADA_INVALIDA
    assert (casa["aud"] / "MANIFESTO.json").read_bytes() == antes     # o marcador antigo não é trocado por baixo


def test_preparar_recusa_tipo_desconhecido(casa):
    assert troca.preparar(str(casa["alvo"]), str(casa["aud"]), "indice") == troca.ENTRADA_INVALIDA
    assert not casa["aud"].exists()


# --- emendas do dev-10 (18/12/2026) --------------------------------------------

def _it(**kw):
    base = {"id": "1", "tipo": "erro", "gravidade": "alta", "situacao": "aberto", "descricao": "d"}
    base.update(kw)
    return {k: v for k, v in base.items() if v is not None}


@pytest.mark.parametrize("item", [
    _it(situacao="open"),                 # grafia que o código não reconhece
    _it(situacao=None),                   # situação ausente
    _it(tipo="invenção"),                 # com acento: a forma natural em português
    _it(gravidade="critica"),
    _it(tipo="omissão"),
    _it(id=None),                         # item sem identificador
    "texto solto",                        # item que nem é objeto
])
def test_gate_recusa_valor_que_nao_reconhece_em_vez_de_deixar_passar(casa, item):
    """O gate é a garantia central do tema: valor desconhecido não pode virar 'não aberto'."""
    _prepara(casa)
    _relatorio(casa["aud"], itens=[item])
    assert troca.aplicar(str(casa["aud"])) == troca.ENTRADA_INVALIDA
    assert casa["alvo"].read_text(encoding="utf-8") == ORIGINAL


@pytest.mark.parametrize("item", [
    _it(tipo="erro", gravidade="alta", situacao="cortado-de-proposito"),
    _it(tipo="erro", gravidade="baixa", situacao="cortado-de-proposito"),
    _it(tipo="invencao", gravidade="media", situacao="cortado-de-proposito"),
    _it(tipo="omissao", gravidade="alta", situacao="cortado-de-proposito"),
])
def test_cortado_de_proposito_so_vale_para_omissao_media_ou_baixa(casa, item):
    """Só omissão média ou baixa pode ser cortada pelo dono; erro, invenção e omissão
    alta voltam ao destilado (critério 10 da spec)."""
    _prepara(casa)
    _relatorio(casa["aud"], itens=[item])
    assert troca.aplicar(str(casa["aud"])) == troca.GATE_ABERTO
    assert casa["alvo"].read_text(encoding="utf-8") == ORIGINAL


def test_a_copia_do_original_ja_esta_no_bak_no_instante_da_troca(casa, monkeypatch):
    """A ordem 'cópia antes, troca depois' é a garantia de recuperação: se o `.bak`
    fosse gravado depois do `os.replace`, uma falha ali perderia o original."""
    _prepara(casa)
    _relatorio(casa["aud"])
    bak = casa["alvo"].parent / "CONTEXTO.md.bak"
    visto = []
    real = os.replace

    def espia(a, b):
        visto.append(bak.read_text(encoding="utf-8") if bak.exists() else None)
        return real(a, b)
    monkeypatch.setattr(troca.os, "replace", espia)
    assert troca.aplicar(str(casa["aud"])) == 0
    assert visto == [ORIGINAL]


def test_pasta_irma_da_configuracao_com_o_mesmo_prefixo_e_aceita(casa):
    """`koine-auditoria` ao lado de `koine` não está DENTRO da configuração."""
    irma = casa["home"] / ".config" / "koine-auditoria"
    assert troca.preparar(str(casa["alvo"]), str(irma), "contexto") == 0
