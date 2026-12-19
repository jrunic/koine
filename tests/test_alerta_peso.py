"""#1702 — o alerta de peso chega ao agente nos CINCO clientes, nas duas operações
(`renderizar` do launch e `renderizar_para_pasta` do `koine gerar`), e nunca fica
carregado depois de a camada voltar a caber. Guarda no formato da #706: a correção
que vale só onde se olhou é o defeito."""
import os

import pytest

from koine import adapters, cli, peso
from koine.contexto import ContextoMontado

TITULO = "## Peso do contexto"


def _cm(tmp_path, usuario_kb):
    pasta = tmp_path / "trab"
    pasta.mkdir(exist_ok=True)
    arqs = {"usuario.md": "u" * (usuario_kb * 1024), "KOINE.md": "# Koine", "hermes.md": "# Hermes",
            "escopo.md": "# Escopo", "CONTEXTO.md": "# Contexto"}
    for nome, corpo in arqs.items():
        (tmp_path / nome).write_text(corpo, encoding="utf-8")
    return ContextoMontado(
        usuario_path=str(tmp_path / "usuario.md"), koine_path=str(tmp_path / "KOINE.md"),
        agente_path=str(tmp_path / "hermes.md"), escopo_path=str(tmp_path / "escopo.md"),
        contexto_path=str(tmp_path / "CONTEXTO.md"), pasta_abs=str(pasta))


@pytest.fixture(autouse=True)
def _home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))


def _tudo(lanc):
    return "\n".join(list(lanc.arquivos_externos.values()) + list(lanc.arquivos_working_dir.values()))


@pytest.mark.parametrize("cliente", sorted(adapters.REGISTRY))
def test_launch_entrega_o_alerta_uma_vez_quando_excede(cliente, tmp_path):
    cm = _cm(tmp_path, peso.LIMITES_KB["Usuário"] + 1)
    texto = _tudo(adapters.get(cliente).renderizar(cm))
    assert texto.count(TITULO) == 1, cliente
    assert "Usuário:" in texto and "referência" in texto


@pytest.mark.parametrize("cliente", sorted(adapters.REGISTRY))
def test_gerar_para_pasta_entrega_o_alerta_uma_vez(cliente, tmp_path):
    cm = _cm(tmp_path, peso.LIMITES_KB["Usuário"] + 1)
    _, conteudo = adapters.get(cliente).renderizar_para_pasta(cm)
    assert conteudo.count(TITULO) == 1, cliente


@pytest.mark.parametrize("cliente", sorted(adapters.REGISTRY))
def test_sem_excesso_nao_ha_alerta(cliente, tmp_path):
    cm = _cm(tmp_path, 1)
    assert TITULO not in _tudo(adapters.get(cliente).renderizar(cm))
    assert TITULO not in adapters.get(cliente).renderizar_para_pasta(cm)[1]


@pytest.mark.parametrize("cliente", sorted(adapters.REGISTRY))
def test_acima_numa_sessao_abaixo_na_seguinte_no_mesmo_slot(cliente, tmp_path):
    """O arquivo do alerta velho NÃO pode continuar carregado: o copilot carrega
    todo `*.instructions.md` do diretório, e o slot nunca é limpo."""
    cm = _cm(tmp_path, peso.LIMITES_KB["Usuário"] + 1)
    pasta = cm.pasta_abs
    primeira = adapters.get(cliente).renderizar(cm)
    cli._materializar(primeira, pasta)
    assert TITULO in _tudo(primeira)

    cm2 = _cm(tmp_path, 1)           # mesmo slot: mesma pasta e mesmo agente
    segunda = adapters.get(cliente).renderizar(cm2)
    cli._materializar(segunda, pasta)

    carregado = ""
    for p in list(primeira.arquivos_externos) + list(segunda.arquivos_externos):
        if os.path.isfile(p):
            carregado += open(p, encoding="utf-8").read()
    assert TITULO not in carregado, f"{cliente} deixou o alerta velho carregado"


@pytest.mark.parametrize("onde", ["medir", "linha_de_alerta"])
@pytest.mark.parametrize("cliente", sorted(adapters.REGISTRY))
def test_medida_que_levanta_nao_derruba_a_montagem(cliente, onde, tmp_path, monkeypatch):
    """O `_render` do codex abre as camadas sem `try`: uma exceção da medida, em
    qualquer canal e com ou sem TTY, derrubaria a sessão. Degrada para sem alerta
    (a `medir` é coberta por `de_cm`; a `linha_de_alerta` só pelo render)."""
    def boom(*a, **k):
        raise RuntimeError("medida quebrada")
    monkeypatch.setattr(peso, onde, boom)
    cm = _cm(tmp_path, peso.LIMITES_KB["Usuário"] + 1)
    texto = _tudo(adapters.get(cliente).renderizar(cm))
    assert texto and TITULO not in texto
    assert TITULO not in adapters.get(cliente).renderizar_para_pasta(cm)[1]


def test_o_texto_manda_avisar_uma_vez_e_registrar_em_rotina_sem_humano(tmp_path):
    cm = _cm(tmp_path, peso.LIMITES_KB["Usuário"] + 1)
    bloco = peso.linha_de_alerta(peso.de_cm(cm))
    assert "**uma vez**" in bloco
    assert "rotina" in bloco and "registre" in bloco
    assert "koine gerar" in bloco


def test_ambiente_provisorio_e_dito_no_alerta(tmp_path):
    cm = _cm(tmp_path, 1)
    (tmp_path / "ambiente.md").write_text("a" * ((peso.LIMITES_KB["Ambiente do usuário"] + 1) * 1024), encoding="utf-8")
    cm.ambiente_path = str(tmp_path / "ambiente.md")
    assert "provisória" in peso.linha_de_alerta(peso.de_cm(cm))


def test_a_regra_de_rotina_sem_humano_esta_no_koine_md_e_na_skill_de_agendamento():
    raiz = os.path.dirname(os.path.dirname(__file__))
    koine = open(os.path.join(raiz, "vault", "KOINE.md"), encoding="utf-8").read()
    agenda = open(os.path.join(raiz, "vault", "habilidades", "kn-16-agenda-trabalho", "SKILL.md"),
                  encoding="utf-8").read()
    assert "«Peso do contexto»" in koine and "rotina agendada, sem humano" in koine
    assert "«Peso do contexto»" in agenda and "onde a rotina registra" in agenda


# --- #1724: o limite é referência, não máximo rígido --------------------------

@pytest.mark.parametrize("cliente", sorted(adapters.REGISTRY))
def test_alerta_nao_fala_em_maximo_nem_manda_cortar(cliente, tmp_path):
    cm = _cm(tmp_path, peso.LIMITES_KB["Usuário"] + 1)
    texto = _tudo(adapters.get(cliente).renderizar(cm))
    bloco = texto[texto.index(TITULO):]
    assert "máximo" not in bloco.lower() and "necessária" not in bloco, cliente
    assert "não é limite nem erro" in bloco and "não perder conhecimento" in bloco, cliente


def test_passar_da_referencia_nao_muda_o_lancamento_nem_o_codigo_de_saida(tmp_path, monkeypatch, capsys):
    """Peso é informação: o lançamento monta o mesmo e o `validar` sai igual com e
    sem excesso."""
    (tmp_path / "a").mkdir(); (tmp_path / "b").mkdir()
    cm_ok = _cm(tmp_path / "a", 1)
    cm_gordo = _cm(tmp_path / "b", peso.LIMITES_KB["Usuário"] + 50)
    for cliente in sorted(adapters.REGISTRY):
        adapters.get(cliente).renderizar(cm_ok)
        adapters.get(cliente).renderizar(cm_gordo)      # não levanta
    pasta = tmp_path / "pasta"
    pasta.mkdir()
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    (pasta / "CONTEXTO.md").write_text("---\nescopo: x\n---\n# P\n", encoding="utf-8")
    sem = cli.main(["validar", str(pasta)])
    cfg = tmp_path / "home" / ".config" / "koine"
    cfg.mkdir(parents=True, exist_ok=True)
    (cfg / "usuario.md").write_text("---\nnome: x\n---\n" + "u" * (80 * 1024), encoding="utf-8")
    com = cli.main(["validar", str(pasta)])
    capsys.readouterr()
    assert sem == com
