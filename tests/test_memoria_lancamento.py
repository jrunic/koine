"""A trava e o aviso da memória da ferramenta nos três caminhos de lançamento.

Todo teste de trava é em PAR: o mesmo caminho, a mesma pasta, só a memória muda.
"Sem a variável" sozinho não prova nada — pode ser que o caminho nem chegue ao
adapter."""
import os

import pytest

from koine import cli, memoria_ferramenta
from tests.test_paseo_canal import _preparar_pasta_valida

VAR = "CLAUDE_CODE_DISABLE_AUTO_MEMORY"


@pytest.fixture
def lancamento(monkeypatch):
    """Seam obrigatória (anti-trava do launch): captura o ambiente que chegaria
    ao cliente."""
    capturado = {}
    monkeypatch.setattr(
        cli.launch, "lancar",
        lambda c, p, env=None, args=None: capturado.update(env=env or {}, cwd=p))
    return capturado


def _plantar(trab):
    # `diretorio_da_memoria` já parte do caminho resolvido; plantar por um
    # caminho só mantém o teste honesto (plantar nos dois esconderia um desvio).
    d = memoria_ferramenta.diretorio_da_memoria(str(trab))
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "fato.md"), "w", encoding="utf-8") as f:
        f.write("O codinome é ARARA-77.")
    memoria_ferramenta.detectar.cache_clear()


def _sem_contexto(trab):
    os.remove(os.path.join(str(trab), "CONTEXTO.md"))


CAMINHOS = {
    "direto": (["claude"], lambda trab: None),
    "canal": (["claude", "--canal-paseo", "--"], lambda trab: None),
    "canal-pasta-sem-contexto": (["claude", "--canal-paseo", "--"], _sem_contexto),
}


@pytest.mark.parametrize("nome", CAMINHOS)
def test_sem_memoria_todo_caminho_chega_ao_cliente_com_a_trava(nome, lancamento, tmp_path,
                                                                monkeypatch):
    argv, preparar = CAMINHOS[nome]
    trab = _preparar_pasta_valida(tmp_path, monkeypatch)
    preparar(trab)
    assert cli.main(argv) == 0
    assert lancamento["env"].get(VAR) == "1", nome


@pytest.mark.parametrize("nome", CAMINHOS)
def test_com_memoria_nenhum_caminho_aplica_a_trava(nome, lancamento, tmp_path, monkeypatch):
    argv, preparar = CAMINHOS[nome]
    trab = _preparar_pasta_valida(tmp_path, monkeypatch)
    preparar(trab)
    _plantar(trab)
    assert cli.main(argv) == 0
    assert VAR not in lancamento["env"], nome


def test_o_ambiente_entregue_e_o_mesmo_nos_tres_caminhos(lancamento, tmp_path, monkeypatch):
    """Critério 8: não basta cada caminho ter a variável; o ambiente inteiro que
    chega ao cliente é o mesmo nos três."""
    trab = _preparar_pasta_valida(tmp_path, monkeypatch)
    ambientes = []
    for argv in (["claude"], ["claude", "--canal-paseo", "--"]):
        assert cli.main(argv) == 0
        ambientes.append(dict(lancamento["env"]))
    _sem_contexto(trab)
    assert cli.main(["claude", "--canal-paseo", "--"]) == 0
    ambientes.append(dict(lancamento["env"]))
    assert ambientes[0] == ambientes[1] == ambientes[2]
    assert ambientes[0].get(VAR) == "1"


def test_com_memoria_o_lancamento_avisa_com_o_caminho(lancamento, tmp_path, monkeypatch,
                                                      capsys):
    trab = _preparar_pasta_valida(tmp_path, monkeypatch)
    _plantar(trab)
    cli.main(["claude"])
    err = capsys.readouterr().err
    assert "memória da ferramenta" in err
    assert memoria_ferramenta.diretorio_da_memoria(lancamento["cwd"]) in err
    # A memória é do projeto: o aviso diz a raiz a que ela pertence.
    assert memoria_ferramenta.raiz_do_projeto(lancamento["cwd"]) in err
    assert "corrigir-instalacao-com-memoria-da-ferramenta" in err


def test_sem_memoria_o_lancamento_nao_menciona_o_assunto(lancamento, tmp_path, monkeypatch,
                                                         capsys):
    _preparar_pasta_valida(tmp_path, monkeypatch)
    cli.main(["claude"])
    assert "memória da ferramenta" not in capsys.readouterr().err


def test_usuario_com_a_trava_desligada_nao_trava_e_nao_avisa(lancamento, tmp_path, monkeypatch,
                                                             capsys):
    trab = _preparar_pasta_valida(tmp_path, monkeypatch)
    usuario = os.path.join(os.environ["HOME"], ".config", "koine", "teste.md")
    with open(usuario, "w", encoding="utf-8") as f:
        f.write("---\ntype: usuario\nnome: Teste\nmemoria-da-ferramenta: livre\n---\n\n# Teste\n")
    _plantar(trab)
    cli.main(["claude"])
    assert VAR not in lancamento["env"]
    assert "memória da ferramenta" not in capsys.readouterr().err


def test_validar_informa_a_memoria_sem_mudar_o_codigo_de_saida(tmp_path, monkeypatch, capsys):
    trab = _preparar_pasta_valida(tmp_path, monkeypatch)
    sem_memoria = cli.main(["validar", str(trab)])
    out_sem = capsys.readouterr().out
    _plantar(trab)
    com_memoria = cli.main(["validar", str(trab)])
    out_com = capsys.readouterr().out
    assert "Memória da ferramenta" not in out_sem
    assert "Memória da ferramenta: 1 projeto(s) com memória." in out_com
    assert memoria_ferramenta.diretorio_da_memoria(str(trab)) in out_com
    # O achado é informativo: a seção de memória NÃO muda o código de saída. O
    # valor absoluto depende do resto do relatório (a pasta da fixture já tem o
    # achado de agente-default), por isso o que se afirma é a igualdade.
    assert com_memoria == sem_memoria


def test_validar_lista_cada_arquivo_com_o_seu_instante(tmp_path, monkeypatch, capsys):
    trab = _preparar_pasta_valida(tmp_path, monkeypatch)
    _plantar(trab)
    cli.main(["validar", str(trab)])
    out = capsys.readouterr().out
    assert "fato.md (" in out


def test_validar_nao_informa_quando_o_usuario_desligou_a_trava(tmp_path, monkeypatch, capsys):
    trab = _preparar_pasta_valida(tmp_path, monkeypatch)
    usuario = os.path.join(os.environ["HOME"], ".config", "koine", "teste.md")
    with open(usuario, "w", encoding="utf-8") as f:
        f.write("---\ntype: usuario\nnome: Teste\nmemoria-da-ferramenta: livre\n---\n\n# Teste\n")
    _plantar(trab)
    cli.main(["validar", str(trab)])
    assert "Memória da ferramenta" not in capsys.readouterr().out


def test_validar_deduplica_o_projeto_com_varios_alvos(tmp_path, monkeypatch, capsys):
    trab = _preparar_pasta_valida(tmp_path, monkeypatch)
    (trab / ".git").mkdir()
    sub = trab / "sub"
    sub.mkdir()
    _plantar(trab)
    cli.main(["validar", str(trab), str(sub)])
    assert "1 projeto(s) com memória" in capsys.readouterr().out


def test_validar_e_o_aviso_do_lancamento_concordam(lancamento, tmp_path, monkeypatch, capsys):
    """Quem avisa antes e quem confere na hora não podem discordar."""
    trab = _preparar_pasta_valida(tmp_path, monkeypatch)
    for plantada in (False, True):
        if plantada:
            _plantar(trab)
        cli.main(["claude"])
        avisou = "memória da ferramenta" in capsys.readouterr().err
        cli.main(["validar", str(trab)])
        informou = "Memória da ferramenta" in capsys.readouterr().out
        assert avisou == informou == plantada
