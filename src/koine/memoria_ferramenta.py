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
