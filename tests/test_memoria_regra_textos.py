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
    # Cada destino diz ONDE mora: medido na prova viva de 16/12/2026, "arquivo do
    # agente" sem caminho fez o agente gravar a calibragem no `CONTEXTO.md`.
    assert destinos == ["arquivo do usuário (`~/.config/koine/<nome>.md`)",
                        "arquivo do agente (`~/.config/koine/agentes/<nome>.md`)",
                        "`~/.config/koine/ambiente/ambiente.md`",
                        "`CONTEXTO.md` da pasta", "pasta-referências do escopo",
                        "diário"]


def test_o_ambiente_diz_onde_mora_e_nunca_na_raiz_da_configuracao():
    # Medido na prova viva de 16/12/2026: sem o caminho na tabela, o agente criou
    # o `ambiente.md` na RAIZ da pasta de configuração, ao lado do arquivo do
    # usuário, e a camada do usuário sumiu sem erro (o resolver só reconhece o
    # arquivo do usuário quando ele é o ÚNICO `.md` da raiz). O caminho tem que
    # estar escrito onde o agente lê.
    secao = _secao_de_destinos()
    assert "ambiente/ambiente.md" in secao
    assert "~/.config/koine/ambiente.md" not in secao


def test_a_instrucao_de_fechamento_cobre_o_fim_da_sessao_e_a_compactacao():
    secao = _secao_de_destinos()
    assert "/kn-99-encerra-sessao" in secao
    assert "antes de compactar" in secao


def test_o_ambiente_acrescenta_e_nao_contradiz_o_koine_md():
    assert "acrescenta e não contradiz este arquivo" in _secao_de_destinos()


def test_a_secao_e_curta():
    # Carregada em toda sessão: cada linha custa token em toda sessão.
    assert _secao_de_destinos().count("\n") <= 16


def _kn99():
    # Normaliza as quebras de linha: a prosa da skill é reflowável, e um teste
    # que depende de onde a linha quebra falha por reformatação, não por defeito.
    return " ".join(_ler("vault", "habilidades", "kn-99-encerra-sessao", "SKILL.md").split())


def test_kn99_manda_o_que_o_agente_quis_lembrar_para_a_tabela_do_koine_md():
    texto = _kn99()
    assert "Você quis lembrar algo" in texto
    assert "nunca a memória da ferramenta" in texto
    assert "Onde gravar o que você aprende" in texto


def test_kn99_tem_a_linha_na_tabela_pergunta_destino():
    assert re.search(r"\| O agente quis lembrar algo \|[^|]*nunca a memória da ferramenta",
                     _kn99())


def test_kn99_repassa_a_secao_de_memoria_do_validar_e_nao_procura_a_pasta():
    texto = _kn99()
    assert "Memória da ferramenta:" in texto
    assert "corrigir-instalacao-com-memoria-da-ferramenta" in texto
    assert "github.com/jrunic/koine/blob/main/docs/guias/" in texto
    # Sem o comando a Rodada 5 não confere memória: ler a pasta do cliente
    # exigiria raiz que os adapters não liberam, e travaria em silêncio.
    assert "não confere memória" in texto


import pytest  # noqa: E402

DOCS_DO_TEMA = {
    "docs/guias/onde-o-agente-grava-o-que-aprende.md": "guia",
    "docs/explicacoes/por-que-o-agente-nao-usa-a-memoria-da-ferramenta.md": "explicacao",
    "docs/guias/corrigir-instalacao-com-memoria-da-ferramenta.md": "guia",
    "docs/decisoes/20261216-agente-nao-usa-a-memoria-da-ferramenta.md": "decisao",
    "docs/decisoes/20261216-ambiente-md-do-usuario.md": "decisao",
}

# Repositório público: a lista literal do vocabulário interno NÃO mora aqui (levar
# o vocabulário proibido para o repo público é o vazamento que ele evitaria). Fica
# só o que é genérico: caminho absoluto de usuário. A varredura do vocabulário
# interno é a da Task 8, rodada da pasta de trabalho.
PROIBIDOS = ("/Users/", "/home/")


@pytest.mark.parametrize("caminho,tipo", DOCS_DO_TEMA.items())
def test_documento_do_tema_existe_com_frontmatter_do_repo(caminho, tipo):
    texto = _ler(*caminho.split("/"))
    assert texto.startswith("---\n")
    cab = texto.split("---\n")[1]
    assert f"tipo: {tipo}" in cab
    assert "escopo: repo:koine" in cab
    assert "projeto: koine" in cab
    # Sem `dominios:` o gerador de índice deixa o arquivo de fora (medido na
    # revisão: a ADR de 29/09 está nessa situação).
    assert "dominios: [tecnologia]" in cab


@pytest.mark.parametrize("caminho", DOCS_DO_TEMA)
def test_documento_do_tema_nao_carrega_caminho_absoluto(caminho):
    texto = _ler(*caminho.split("/"))
    for termo in PROIBIDOS:
        assert termo not in texto, f"{caminho}: contém {termo!r}"
