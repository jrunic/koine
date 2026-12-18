import os
import sys
from datetime import datetime, timezone

from koine import frontmatter, paths, schema

# Contratos OKF ignorados apenas na raiz da pasta-referências.
CONTRATOS_RAIZ = ("index.md", "log.md")

# Teto da `description` na linha do índice, em CARACTERES.
#
# A `description` é copiada verbatim da referência — contrato da `kn-11` e da
# `kn-12`, que proíbem parafrasear. O que ela não tinha era teto: medido em
# 10/09/2026 num catálogo real, a mediana da linha era de 741 a 830 bytes, e os
# dois índices de uma pasta somavam 122 KB carregados em TODA sessão.
#
# O corte é visível e a referência em disco continua inteira: o que o agente
# perde aqui ele recupera abrindo o arquivo, que é o que o método já manda fazer.
# Este é o MESMO número que o `koine validar` usa para acusar `description`
# longa (jd-task #871) — dois limites diferentes produziriam referência que passa
# na escrita e mesmo assim aparece cortada aqui.
LIMITE_DESCRICAO = 200
MARCA_DE_CORTE = "…"


def cortar_descricao(desc: str) -> str:
    """A `description` como ela entra na linha do índice."""
    if len(desc) <= LIMITE_DESCRICAO:
        return desc
    return desc[:LIMITE_DESCRICAO] + MARCA_DE_CORTE


def _norm(caminho: str) -> str:
    """Forma comparável de um caminho: resolvido (links, `..`, barra final) e, no
    Windows, sem diferença de caixa. Comparar texto cru reprovou a rc1 da 0.12.0."""
    return os.path.normcase(os.path.realpath(caminho))


def pastas_de_outros_escopos(cfg: str, refs_atual: str) -> tuple:
    """As pastas-referências declaradas pelos OUTROS escopos instalados.

    Declaração que não resolve (arquivo torto, sem `pasta-referencias`, sem
    prefixo) não esconde nada: não se adivinha. A pasta igual à atual fica de
    fora do conjunto, senão dois escopos que declaram a mesma pasta se esconderiam
    a si mesmos."""
    try:
        nomes = sorted(os.listdir(os.path.join(cfg, "escopos")))
    except OSError:
        return ()
    atual, achadas = _norm(refs_atual), set()
    for nome in nomes:
        if not nome.endswith(".md"):
            continue
        try:
            with open(os.path.join(cfg, "escopos", nome), encoding="utf-8") as f:
                fm, _, _ = frontmatter.analisar(f.read())
            tag = schema.Escopo.from_fm(fm).pasta_referencias
            if not tag:
                continue
            pasta = _norm(paths.resolver_tagged(tag))
        except (OSError, ValueError, UnicodeDecodeError, frontmatter.FrontmatterInvalido):
            continue
        if pasta != atual:
            achadas.add(pasta)
    return tuple(sorted(achadas))


def _tem_indice_proprio(pasta: str) -> bool:
    try:
        return any(f.startswith("kn-indice-") and f.endswith(".md") for f in os.listdir(pasta))
    except OSError:
        return False


def _pular(pasta: str, rel: str, outras: tuple) -> bool:
    """Sinal principal: a pasta é a pasta-referências declarada por outro escopo.
    Reserva: ela tem `kn-indice-*.md` próprio — e aí o aviso nomeia a pasta, porque
    índice de escopo já apagado esconderia a subpasta sem ninguém ver."""
    if _norm(pasta) in outras:
        return True
    if _tem_indice_proprio(pasta):
        print(f"aviso: {rel}/ ficou fora do índice: tem índice próprio "
              f"(kn-indice-*.md) e nenhum escopo instalado a declara. Se o escopo "
              f"dela foi apagado, remova os kn-indice-*.md dela.", file=sys.stderr)
        return True
    return False


def gerar(pasta_refs: str, dominios: list[str], outras_refs: tuple | None = None) -> None:
    """Materializa kn-indice-<dom>.md para cada domínio declarado.

    `outras_refs`: pastas-referências de outros escopos, para não descer nelas.
    `None` (o default) as lê da configuração instalada.

    Reproduz internal/indice/gerador.go: varre pasta_refs, agrupa refs por
    domínio declarado no frontmatter, ordena por path relativo e escreve o
    header (tipo/dominio/gerado/entradas) + sinopse + entradas catalogadas.
    """
    entradas: dict[str, list[tuple[str, str]]] = {d: [] for d in dominios}
    if outras_refs is None:
        outras_refs = pastas_de_outros_escopos(paths.config_dir(), pasta_refs)
    for raiz, subdirs, arqs in os.walk(pasta_refs):
        # não descer em diretórios ocultos (paridade com fs.SkipDir do Go) nem na
        # pasta-referências de OUTRO escopo (#1385)
        subdirs[:] = [s for s in sorted(subdirs) if not s.startswith(".")
                      and not _pular(os.path.join(raiz, s),
                                     os.path.relpath(os.path.join(raiz, s), pasta_refs)
                                     .replace(os.sep, "/"), outras_refs)]
        for a in sorted(arqs):
            if not a.endswith(".md"):
                continue
            full = os.path.join(raiz, a)
            rel = os.path.relpath(full, pasta_refs).replace(os.sep, "/")
            # contratos OKF só são ignorados na raiz
            if "/" not in rel and (a in CONTRATOS_RAIZ or a.startswith("kn-indice-")):
                continue
            try:
                fm, _ = frontmatter.ler_arquivo(full)
            except Exception as e:
                # Segunda linha de defesa: o `ler_arquivo` já repara o que dá
                # (valor com `:` sem aspas). O que sobra aqui é irreparável —
                # cataloga o resto, avisa qual arquivo corrigir.
                print(
                    f"aviso: frontmatter inválido em {rel}, referência ignorada "
                    f"no índice ({type(e).__name__}). Corrija o YAML do arquivo.",
                    file=sys.stderr,
                )
                continue
            # `dict.fromkeys` e não `set`: dedup preservando a ordem declarada.
            # Frontmatter com o mesmo domínio duas vezes duplicava a linha NO
            # MESMO índice, e o `entradas:` mentia junto (reproduzido 10/09/2026).
            for d in dict.fromkeys(fm.get("dominios", []) or []):
                if d in entradas:
                    entradas[d].append((rel, fm.get("description", "") or ""))

    cfg = paths.config_dir()
    for d in dominios:
        sinopse = _ler_sinopse(cfg, d)
        itens = sorted(entradas[d], key=lambda e: e[0])
        _escrever(os.path.join(pasta_refs, f"kn-indice-{d}.md"), d, sinopse, itens)


def _ler_sinopse(cfg: str, dom: str) -> str:
    path = os.path.join(cfg, "dominios", f"{dom}.md")
    if not os.path.exists(path):
        return (
            f"_Domínio `{dom}` não plantado. Rode `kn-agente instalar` ou "
            f"`/kn-02-mantem-catalogo` (fluxo dominio)._"
        )
    try:
        dfm, _ = frontmatter.ler_arquivo(path, normalizar_disco=True)
    except frontmatter.FrontmatterInvalido as e:
        # domínio ilegível degrada a sinopse, não derruba o launch
        return f"_Domínio `{dom}` com frontmatter inválido — {e}._"
    sinopse = schema.Dominio.from_fm(dfm).sinopse
    if not sinopse:
        return f"_Domínio `{dom}` sem sinopse — corrija o frontmatter de {path}._"
    return sinopse


def _escrever(path, dom, sinopse, itens):
    linhas = frontmatter.compor({
        "tipo": "indice",
        "dominio": dom,
        "gerado": datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        "entradas": len(itens),
    }).split("\n") + [
        "",
        "## Domínio",
        "",
        sinopse,
        "## Entradas catalogadas no escopo",
        "",
    ]
    if not itens:
        linhas.append("_Nenhuma referência catalogada neste domínio._")
    else:
        for rel, desc in itens:
            desc = cortar_descricao(desc)
            linhas.append(f"- `{rel}` — {desc}" if desc else f"- `{rel}`")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(linhas) + "\n")
