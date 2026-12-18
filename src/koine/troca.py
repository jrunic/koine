"""A troca de um arquivo de contexto pelo seu destilado (jd-task #1703).

Dois passos, os dois por comando e nunca por instrução em prosa:

- `preparar`: congela o arquivo vivo numa PASTA DE AUDITORIA (cópia exata, hash e um
  marcador sorteado). A pasta fica fora da configuração do Koine e de qualquer
  pasta-referências: o Koine trata como arquivo do usuário todo `.md` da raiz da
  configuração (exige exatamente um), como agente todo `.md` de `agentes/` e como
  referência todo arquivo com `dominios:` numa pasta-referências. Um destilado
  "ao lado" do original derrubava a sessão.
- `aplicar`: confere tudo e só então troca. A cópia do original vai para um `.bak`
  livre ao lado ANTES, a troca é por temporário + `os.replace` (o arquivo não deixa
  de existir em instante nenhum) e o fim de linha do original é preservado.

Contrato com a skill (formato 1)
--------------------------------
`MANIFESTO.json`: formato, programa, tipo (contexto|usuario|agente|ambiente), alvo
(caminho absoluto do arquivo vivo), sha256_original, marcador.
`original.md`: cópia byte a byte. `destilado.md`: o que o destilador escreveu.
`relatorio.json` (do auditor): formato, marcador (o do manifesto), sha256_destilado
(o do destilado que o AUDITOR LEU: quem lança o auditor o grava antes de rodá-lo, e
não se carimba depois, senão o hash só prova que o destilado não mudou desde o selo)
e itens: lista de {id, tipo (erro|invencao|omissao),
gravidade (alta|media|baixa), situacao (aberto|resolvido|cortado-de-proposito),
descricao}. O gate é calculado dos itens; contagens do auditor não valem. Valor que o
comando não reconhece (tipo, gravidade ou situação fora dos possíveis, item sem `id`)
é entrada inválida: nunca vira 'não aberto'. `cortado-de-proposito` só fecha omissão
média; erro, invenção e omissão alta voltam ao destilado.

O comando garante que o relatório é DESTA pasta e do destilado ATUAL. Que o auditor
não herdou o original por outro caminho não é verificável por comando.
"""
import hashlib
import json
import os
import secrets
import sys

from koine import backup as _backup
from koine import frontmatter, indice, paths

PROGRAMA = "koine-destilacao"
FORMATO = 1
TIPOS = ("contexto", "usuario", "agente", "ambiente")

ENTRADA_INVALIDA = 2
FALHA_DE_ESCRITA = 10
ALVO_PROIBIDO = 12
ORIGINAL_MUDOU = 13
FICHA_ALTERADA = 14
RELATORIO_VELHO = 15
GATE_ABERTO = 16


def _sha(dados: bytes) -> str:
    return hashlib.sha256(dados).hexdigest()


def _erro(msg: str) -> None:
    print(f"koine trocar: {msg}", file=sys.stderr)


def _dentro(filho: str, pai: str) -> bool:
    f, p = os.path.normcase(os.path.realpath(filho)), os.path.normcase(os.path.realpath(pai))
    return f == p or f.startswith(p + os.sep)


def _alvo_permitido(alvo: str) -> str:
    """Motivo da recusa, ou vazio: arquivo regular, fora do vault instalado."""
    if os.path.islink(alvo) or not os.path.isfile(alvo):
        return "o alvo precisa ser um arquivo regular (link simbólico e pasta não valem)"
    if _dentro(alvo, paths.vault_dir()):
        return "o alvo está no vault instalado, que é somente leitura"
    return ""


def _pasta_permitida(pasta: str) -> str:
    if _dentro(pasta, paths.config_dir()) or _dentro(pasta, paths.vault_dir()):
        return "a pasta de auditoria não pode ficar dentro da configuração do Koine"
    cfg = paths.config_dir()
    for refs in indice.pastas_referencias_declaradas(cfg):
        if _dentro(pasta, refs):
            return "a pasta de auditoria não pode ficar dentro de uma pasta-referências"
    return ""


def preparar(alvo: str, pasta: str, tipo: str) -> int:
    if tipo not in TIPOS:
        _erro(f"tipo inválido {tipo!r}; use um de {', '.join(TIPOS)}")
        return ENTRADA_INVALIDA
    alvo = os.path.abspath(alvo)
    pasta = os.path.abspath(pasta)
    motivo = _alvo_permitido(alvo) or _pasta_permitida(pasta)
    if motivo:
        _erro(motivo)
        return ALVO_PROIBIDO
    if os.path.lexists(pasta) and (not os.path.isdir(pasta) or os.listdir(pasta)):
        _erro(f"a pasta de auditoria precisa estar vazia ou não existir: {pasta}")
        return ENTRADA_INVALIDA
    with open(alvo, "rb") as f:
        dados = f.read()
    os.makedirs(pasta, exist_ok=True)
    with open(os.path.join(pasta, "original.md"), "wb") as f:
        f.write(dados)
    manifesto = {"formato": FORMATO, "programa": PROGRAMA, "tipo": tipo, "alvo": alvo,
                 "sha256_original": _sha(dados), "marcador": secrets.token_hex(8)}
    with open(os.path.join(pasta, "MANIFESTO.json"), "w", encoding="utf-8") as f:
        json.dump(manifesto, f, ensure_ascii=False, indent=2)
    print(f"pasta de auditoria pronta em {pasta}\nmarcador: {manifesto['marcador']}")
    return 0


def _json(path: str):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _ficha(dados: bytes) -> dict:
    try:
        fm, _ = frontmatter.ler(dados.decode("utf-8"))
        return fm
    except (UnicodeDecodeError, frontmatter.FrontmatterInvalido):
        return {"__ilegivel__": True}


TIPOS_DE_ITEM = ("erro", "invencao", "omissao")
GRAVIDADES = ("alta", "media", "baixa")
SITUACOES = ("aberto", "resolvido", "cortado-de-proposito")


def _item_invalido(itens: list) -> str:
    """Motivo da recusa, ou vazio. O gate nunca fecha em valor que não reconhece:
    `open`, situação ausente, `invenção` com acento ou item sem identificador eram
    lidos como 'não aberto' e deixavam passar um erro de gravidade alta."""
    for n, it in enumerate(itens, 1):
        if not isinstance(it, dict):
            return f"item {n} do relatório não é um objeto"
        if it.get("id") in (None, ""):
            return f"item {n} do relatório não tem `id`"
        for campo, validos in (("tipo", TIPOS_DE_ITEM), ("gravidade", GRAVIDADES),
                               ("situacao", SITUACOES)):
            if it.get(campo) not in validos:
                return (f"item {it['id']}: `{campo}` {it.get(campo)!r} não é um de "
                        f"{', '.join(validos)}")
    return ""


def _itens_abertos(itens: list) -> list:
    """O que impede a troca: erro e invenção (qualquer gravidade) e omissão alta ou
    média que não estão `resolvido`. `cortado-de-proposito` só fecha omissão média ou
    baixa, que o dono pode decidir não levar; erro, invenção e omissão alta voltam ao
    destilado. Omissão baixa não bloqueia."""
    abertos = []
    for it in itens:
        tipo, grav, sit = it["tipo"], it["gravidade"], it["situacao"]
        bloqueante = tipo in ("erro", "invencao") or (tipo == "omissao" and grav in ("alta", "media"))
        if not bloqueante or sit == "resolvido":
            continue
        pode_cortar = tipo == "omissao" and grav == "media"
        if sit == "aberto" or not pode_cortar:
            abertos.append(it)
    return abertos


def aplicar(pasta: str) -> int:
    pasta = os.path.abspath(pasta)
    man = _json(os.path.join(pasta, "MANIFESTO.json"))
    if not isinstance(man, dict) or man.get("programa") != PROGRAMA or man.get("formato") != FORMATO:
        _erro(f"{pasta} não tem um MANIFESTO.json deste programa (formato {FORMATO})")
        return ENTRADA_INVALIDA
    rel = _json(os.path.join(pasta, "relatorio.json"))
    if not isinstance(rel, dict) or rel.get("formato") != FORMATO or not isinstance(rel.get("itens"), list):
        _erro("relatorio.json ausente, ilegível ou fora do formato")
        return ENTRADA_INVALIDA
    try:
        with open(os.path.join(pasta, "original.md"), "rb") as f:
            copia = f.read()
        with open(os.path.join(pasta, "destilado.md"), "rb") as f:
            destilado = f.read()
    except OSError as e:
        _erro(f"falta material na pasta de auditoria: {e}")
        return ENTRADA_INVALIDA

    alvo = man.get("alvo", "")
    motivo = _alvo_permitido(alvo)
    if motivo:
        _erro(motivo)
        return ALVO_PROIBIDO
    with open(alvo, "rb") as f:
        vivo = f.read()
    if _sha(vivo) != man.get("sha256_original") or _sha(copia) != man.get("sha256_original"):
        _erro("o arquivo mudou depois da preparação (ou a cópia do original foi alterada): "
              "prepare de novo; a sessão que destila não pode gravar nele")
        return ORIGINAL_MUDOU
    if _ficha(vivo) != _ficha(destilado):
        _erro("o destilado não carrega a ficha do original, ou a alterou")
        return FICHA_ALTERADA
    if rel.get("marcador") != man.get("marcador") or rel.get("sha256_destilado") != _sha(destilado):
        _erro("o relatório não é desta pasta de auditoria ou é de um destilado que mudou "
              "depois da auditoria: audite de novo")
        return RELATORIO_VELHO
    motivo = _item_invalido(rel["itens"])
    if motivo:
        _erro(motivo)
        return ENTRADA_INVALIDA
    abertos = _itens_abertos(rel["itens"])
    if abertos:
        for it in abertos:
            _erro(f"em aberto: {it.get('tipo')} {it.get('gravidade')} #{it.get('id')} — {it.get('descricao', '')}")
        return GATE_ABERTO

    if not os.access(os.path.dirname(alvo) or ".", os.W_OK) or not os.access(alvo, os.W_OK):
        _erro(f"sem permissão para escrever em {alvo}")
        return FALHA_DE_ESCRITA
    novo = destilado.replace(b"\r\n", b"\n")
    if b"\r\n" in vivo:
        novo = novo.replace(b"\n", b"\r\n")
    bak = _backup.caminho_livre(alvo + ".bak")
    tmp = _backup.caminho_livre(os.path.join(os.path.dirname(alvo), f".{os.path.basename(alvo)}.koine-tmp"))
    try:
        with open(bak, "wb") as f:       # cópia: o original continua no lugar até a troca
            f.write(vivo)
        with open(tmp, "wb") as f:
            f.write(novo)
        os.replace(tmp, alvo)
    except OSError as e:
        _erro(f"a troca falhou ({e}); o arquivo original continua como estava")
        return FALHA_DE_ESCRITA
    finally:
        if os.path.lexists(tmp):
            os.remove(tmp)
    print(f"trocado: {alvo}\noriginal guardado em {bak}")
    return 0
