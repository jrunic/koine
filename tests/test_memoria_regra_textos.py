"""Guarda o texto da regra da memória da ferramenta (tema 3).

O comportamento do agente não se testa na suíte: o que se guarda aqui é que a
instrução existe onde o agente a lê, curta e com os destinos que o produto tem."""
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _ler(*partes):
    with open(os.path.join(ROOT, *partes), encoding="utf-8") as f:
        return f.read()


def _secao_de_destinos():
    texto = _ler("vault", "KOINE.md")
    m = re.search(r"## Onde gravar o que você aprende\n(.*?)(?=\n## |\Z)", texto, re.S)
    assert m, "o KOINE.md perdeu a seção 'Onde gravar o que você aprende'"
    return m.group(1)


def test_o_koine_md_declara_que_o_agente_nao_usa_a_memoria_da_ferramenta():
    assert "não usa a memória da ferramenta" in _secao_de_destinos()


def test_a_tabela_de_destinos_tem_os_seis_destinos_do_produto():
    # Cada destino tem que estar numa LINHA DE TABELA, na coluna "Onde vai": a
    # frase final da seção também cita o `ambiente.md`, e procurar o texto solto
    # deixaria o teste verde com a linha apagada.
    secao = _secao_de_destinos()
    linhas = [l for l in secao.splitlines() if l.startswith("|")]
    destinos = [l.split("|")[2].strip() for l in linhas[2:]]
    assert destinos == ["arquivo do usuário", "arquivo do agente", "`ambiente.md`",
                        "`CONTEXTO.md` da pasta", "pasta-referências do escopo",
                        "diário"]


def test_a_instrucao_de_fechamento_cobre_o_fim_da_sessao_e_a_compactacao():
    secao = _secao_de_destinos()
    assert "/kn-99-encerra-sessao" in secao
    assert "antes de compactar" in secao


def test_o_ambiente_acrescenta_e_nao_contradiz_o_koine_md():
    assert "acrescenta e não contradiz este arquivo" in _secao_de_destinos()


def test_a_secao_e_curta():
    # Carregada em toda sessão: cada linha custa token em toda sessão.
    assert _secao_de_destinos().count("\n") <= 16
