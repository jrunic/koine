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
    # Por unidade UTF-16, como o cliente (JavaScript): caractere fora do plano
    # básico (emoji) ocupa duas unidades e vira dois hífens (medido no Windows).
    return re.sub(r"[^A-Za-z0-9]",
                  lambda m: "--" if ord(m.group()) > 0xFFFF else "-", caminho)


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


@dataclass(frozen=True)
class Memoria:
    raiz_do_projeto: str
    diretorio: str
    arquivos: tuple  # ((nome, instante de modificação), ...) do que conta como memória

    @property
    def existe(self) -> bool:
        return bool(self.arquivos)


def _arquivos_que_contam(diretorio: str) -> tuple:
    """Todo `.md` do diretório conta; o índice só conta se tiver conteúdo
    (diretório ausente, vazio ou com o índice vazio é "sem memória" — é o estado
    em que o guia de correção deixa o projeto)."""
    try:
        nomes = sorted(os.listdir(diretorio))
    except OSError:
        return ()
    achados = []
    for nome in nomes:
        caminho = os.path.join(diretorio, nome)
        if not nome.endswith(".md") or not os.path.isfile(caminho):
            continue
        if nome == INDICE:
            try:
                with open(caminho, encoding="utf-8", errors="replace") as f:
                    if not f.read().strip():
                        continue
            except OSError:
                continue
        achados.append((nome, os.path.getmtime(caminho)))
    return tuple(achados)


@lru_cache(maxsize=None)
def detectar(pasta: str) -> Memoria:
    """Memória do projeto de `pasta`. Memoizada por processo (precedente: a
    sonda do `shell`): o aviso do lançamento e a trava do adapter consultam no
    mesmo lançamento e não podem divergir."""
    diretorio = diretorio_da_memoria(pasta)
    return Memoria(raiz_do_projeto(pasta), diretorio, _arquivos_que_contam(diretorio))


def livre(usuario_path: str) -> bool:
    """O usuário desligou a trava (`memoria-da-ferramenta: livre` no arquivo
    dele). Valor ausente, desconhecido ou arquivo ilegível: trava ligada — o
    padrão do Koine vale quando a configuração não diz o contrário."""
    if not usuario_path or not os.path.exists(usuario_path):
        return False
    try:
        fm, _ = frontmatter.ler_arquivo(usuario_path)
    except Exception:
        return False
    return str(fm.get(CAMPO) or "").strip().lower() == LIVRE


@dataclass(frozen=True)
class Decisao:
    travar: bool
    avisar: bool
    memoria: "Memoria | None"


def avaliar(pasta: str, usuario_path: str) -> Decisao:
    """A única pergunta que o adapter (trava), o `cli` (aviso) e o `validar`
    fazem. Três respostas: livre (nada), memória existente (avisa, não trava —
    a chave desliga também a leitura, e travar cegaria o agente ao que o
    projeto guardou) e sem memória (trava)."""
    if livre(usuario_path):
        return Decisao(False, False, None)
    if not pasta:
        return Decisao(True, False, None)
    m = detectar(pasta)
    if m.existe:
        return Decisao(False, True, m)
    return Decisao(True, False, m)
