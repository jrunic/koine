# src/koine/memoria_ferramenta.py
"""Memória da ferramenta: onde o Claude Code a guarda, se ela existe, e o que o
Koine faz a respeito.

A memória é do PROJETO, não da pasta de trabalho: dentro de um repositório git,
todas as subpastas e worktrees dividem um diretório; fora de git, vale a raiz
da própria pasta. Quem deriva o diretório da pasta de trabalho erra em toda
pasta dentro de repositório e devolve "sem memória" — que é o caso que a trava
nunca pode confundir.

Este módulo não importa `cli`, `adapters` nem `validar`: os três o consultam.
"""
import json
import os
import re
from dataclasses import dataclass
from functools import lru_cache

from koine import frontmatter

VARIAVEL_DE_TRAVA = "CLAUDE_CODE_DISABLE_AUTO_MEMORY"
CAMPO = "memoria-da-ferramenta"
LIVRE = "livre"
INDICE = "MEMORY.md"


def chave_do_projeto(caminho: str) -> str:
    """Nome do diretório do projeto sob `projects/`: todo caractere fora de
    [A-Za-z0-9] vira hífen (medido em 16/12/2026, Claude Code 2.1.322)."""
    return re.sub(r"[^A-Za-z0-9]", "-", caminho)


def raiz_do_projeto(pasta: str) -> str:
    """Raiz do repositório git que contém `pasta`; sem git, a própria pasta.
    `.git` pode ser diretório ou arquivo (worktree). Parte do caminho RESOLVIDO
    (symlinks seguidos): o cliente enxerga o diretório corrente assim."""
    pasta = os.path.realpath(pasta)
    atual = pasta
    while True:
        if os.path.exists(os.path.join(atual, ".git")):
            return atual
        pai = os.path.dirname(atual)
        if pai == atual:
            return pasta
        atual = pai


def _base_do_cliente() -> str:
    return os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(
        os.path.expanduser("~"), ".claude")


def _diretorio_configurado(base: str) -> str:
    """`autoMemoryDirectory` do settings de USUÁRIO do cliente, ou vazio.

    Só este escopo é lido: o cliente lê o campo de qualquer escopo de settings
    (projeto, local, política, `--settings`), mas ler configuração de terceiro
    por escopo é território que o Koine não assume. Limite declarado no ADR.
    Substitui o diretório inteiro (medido em 16/12/2026). Só vale caminho
    absoluto ou iniciado em `~/`; o resto é ignorado."""
    try:
        with open(os.path.join(base, "settings.json"), encoding="utf-8") as f:
            valor = json.load(f).get("autoMemoryDirectory")
    except (OSError, ValueError, AttributeError):
        return ""
    if not isinstance(valor, str) or not valor:
        return ""
    if valor.startswith("~/"):
        valor = os.path.join(os.path.expanduser("~"), valor[2:])
    return valor if os.path.isabs(valor) else ""


def diretorio_da_memoria(pasta: str) -> str:
    """Onde o Claude Code guarda a memória do projeto a que `pasta` pertence."""
    base = _base_do_cliente()
    configurado = _diretorio_configurado(base)
    if configurado:
        return configurado
    nome = os.environ.get("CLAUDE_CODE_PROJECT_DIR_NAME") or chave_do_projeto(
        raiz_do_projeto(pasta))
    return os.path.join(base, "projects", nome, "memory")
