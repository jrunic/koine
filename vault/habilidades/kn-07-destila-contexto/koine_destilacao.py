#!/usr/bin/env python3
"""Destilação do contexto de um agente Koine: o que precisa ser exato. Só biblioteca padrão (Python 3.9+).

  python3 koine_destilacao.py inventariar PASTA [--json ARQUIVO]
  python3 koine_destilacao.py brief PASTA_DE_AUDITORIA
  python3 koine_destilacao.py registrar PASTA_DE_AUDITORIA
  python3 koine_destilacao.py auditar PASTA_DE_AUDITORIA --cliente claude|opencode [--modelo NOME]
  python3 koine_destilacao.py selar PASTA_DE_AUDITORIA
  python3 koine_destilacao.py decidir PASTA_DE_AUDITORIA ID --motivo TEXTO
  python3 koine_destilacao.py conferir-numeros ORIGINAL DESTILADO [--justificativas ARQUIVO.json] [--tudo]
  python3 koine_destilacao.py placar PERGUNTAS.json RESPOSTAS_DO_ORIGINAL.json RESPOSTAS_DO_DESTILADO.json
  python3 koine_destilacao.py efeito PASTA_DE_AUDITORIA [--cliente claude] [--modelo NOME] [--perguntas ARQUIVO.json]

A pasta de auditoria nasce de `koine trocar preparar` e a troca é `koine trocar aplicar`: este script não troca nada
e não calcula o gate da troca (quem recusa é o comando do Koine). Ele mede, escreve o brief do auditor, sela o
relatório do auditor com o hash do destilado e confere números.

Códigos de saída: 0 ok; 2 entrada inválida; 20 há número no destilado que não está no original; 21 há número do original
que sumiu sem justificativa; 22 relatório inválido, de outra pasta ou alterado depois do auditor; 23 a auditoria não vale
para este destilado (ele mudou depois do registro, ou o registro não existe: rode `registrar`, ou `auditar`, que registra);
24 há item em aberto no relatório (a troca seria recusada); 25 o item não é decisão do dono; 26 o destilado acerta menos
de 95% do que o original acerta no teste de efeito; 27 o cliente pedido não existe aqui (faça a auditoria à mão, com o
cliente aberto FORA do Koine na pasta de auditoria); 28 o auditor terminou sem gravar o relatório.json; 29 o cliente
saiu com erro.
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

PROGRAMA = "koine-destilacao"
FORMATO = 1
# Referência por camada, em KB: o MESMO dicionário do produto (um teste exige a igualdade). Koine e Hermes medem e não alertam.
LIMITES_KB = {"Usuário": 8, "Ambiente do usuário": 8, "Agente": 8, "Escopo": 4, "Referências": 40,
              "Contexto da sessão": 64}
NAO_MEDIDAS = ("Ambiente do usuário",)
TIPO_DA_CAMADA = {"Usuário": "usuario", "Ambiente do usuário": "ambiente", "Agente": "agente", "Contexto da sessão": "contexto"}
TIPOS = ("erro", "invencao", "omissao")
GRAVIDADES = ("alta", "media", "baixa")
SITUACOES = ("aberto", "resolvido", "cortado-de-proposito")

# Toda variável de ambiente pela qual um adaptador do Koine entrega contexto a um cliente (e a da trava da memória, que é
# do mesmo pacote). O auditor e o teste de efeito rodam FORA do Koine: nada disto pode chegar ao filho. Um teste percorre o
# REGISTRY do produto e exige que a lista cubra o que os adaptadores declaram, para ela não envelhecer.
VARIAVEIS_DE_CONTEXTO = (
    "CLAUDE_CODE_ADDITIONAL_DIRECTORIES_CLAUDE_MD", "CLAUDE_CODE_DISABLE_AUTO_MEMORY", "CLAUDE_CODE_USE_POWERSHELL_TOOL",
    "COPILOT_CUSTOM_INSTRUCTIONS_DIRS", "OPENCODE_CONFIG", "OPENCODE_DISABLE_CLAUDE_CODE", "PASEO_HOME")

ENTRADA_INVALIDA = 2
NUMERO_NOVO = 20
NUMERO_SUMIU = 21
RELATORIO_INVALIDO = 22
DESTILADO_MAIS_NOVO = 23
EM_ABERTO = 24
NAO_E_DO_DONO = 25
EFEITO_INSUFICIENTE = 26
CLIENTE_INDISPONIVEL = 27
SEM_RELATORIO = 28
CLIENTE_FALHOU = 29
MINIMO_DE_PERGUNTAS = 18
RAZAO_MINIMA = 0.95


def erro(msg):
    print(f"koine_destilacao: {msg}", file=sys.stderr)


# ---------------------------------------------------------------- medida (a mesma regra do render do Koine)
def strip_frontmatter(texto):
    if not texto.startswith("---\n"):
        return texto
    resto = texto[4:]
    i = resto.find("\n---")
    if i < 0:
        return texto
    depois = resto[i + 4:]
    return depois[1:] if depois.startswith("\n") else depois


def demover_h1(texto):
    linhas = texto.split("\n")
    for i, l in enumerate(linhas):
        if l.startswith("# "):
            linhas[i] = "#" + l
            break
    return "\n".join(linhas)


def corpo(texto):
    return demover_h1(strip_frontmatter(texto)).rstrip("\n")


def tamanho(texto):
    return len(texto.encode("utf-8"))


def frontmatter(texto):
    m = re.match(r"\A---\r?\n(.*?)\r?\n---[ \t]*(\r?\n|\Z)", texto, re.S)
    campos = {}
    if not m:
        return campos
    for linha in m.group(1).splitlines():
        par = re.match(r"^([\w-]+):\s*(.*?)\s*$", linha)
        if not par:
            continue
        chave, valor = par.group(1), par.group(2).strip("'\"")
        if valor.startswith("[") and valor.endswith("]"):
            campos[chave] = [v.strip().strip("'\"") for v in valor[1:-1].split(",") if v.strip()]
        else:
            campos[chave] = valor
    return campos


def lido(caminho):
    try:
        return Path(caminho).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def dir_config():
    base = os.environ.get("XDG_CONFIG_HOME")
    return Path(base) / "koine" if base else Path.home() / ".config" / "koine"


def dir_dados():
    base = os.environ.get("XDG_DATA_HOME")
    return Path(base) / "koine" if base else Path.home() / ".local" / "share" / "koine"


def resolver_tagged(tagged):
    if tagged.startswith("home:"):
        return Path.home() / tagged[len("home:"):]
    if tagged.startswith("abs:"):
        return Path(tagged[len("abs:"):])
    return Path(tagged)


def _caminho_da_entrada(linha):
    if not linha.startswith("- `"):
        return ""
    resto = linha[3:]
    fim = resto.find("`")
    return resto[:fim] if fim > 0 else ""


def corpo_dos_indices(indices):
    """Soma das seções de referências, com a repetição entre domínios resolvida como o render faz."""
    total, vistos, achou = 0, {}, False
    for ip in indices:
        if not Path(ip).is_file():
            continue
        achou = True
        dom = Path(ip).name[len("kn-indice-"):-3] if Path(ip).name.startswith("kn-indice-") else Path(ip).stem
        saida = []
        for linha in lido(ip).split("\n"):
            rel = _caminho_da_entrada(linha)
            if rel and rel in vistos:
                saida.append(f"- `{rel}` — descrita em *Referências — {vistos[rel]}*")
                continue
            if rel:
                vistos[rel] = dom
            saida.append(linha)
        total += tamanho(demover_h1(strip_frontmatter("\n".join(saida))).rstrip("\n"))
    return total if achou else None


def _agente(cfg, dados, nome):
    alvo = f"{nome}.md".lower()
    for base in (cfg / "agentes", dados / "agentes"):
        try:
            for f in os.listdir(base):
                if f.lower() == alvo:
                    return base / f
        except OSError:
            continue
    return None


def camadas(pasta):
    """As camadas que o Koine monta para esta pasta, na ordem do documento. Quem não alerta traz `limite_kb` None."""
    pasta = Path(pasta)
    ctx = pasta / "CONTEXTO.md"
    if not ctx.is_file():
        raise ValueError(f"{pasta} não tem CONTEXTO.md")
    cfg, dados = dir_config(), dir_dados()
    fm = frontmatter(lido(ctx))
    bootstrap = str(fm.get("bootstrap", "")).lower() == "true" or not fm.get("escopo")
    try:
        mds = [f for f in os.listdir(cfg) if f.endswith(".md") and f.lower() != "ambiente.md"]
    except OSError:
        mds = []
    usuario = cfg / mds[0] if len(mds) == 1 else None
    ambiente = cfg / "ambiente" / "ambiente.md"
    saida = []

    def add(nome, caminhos, n):
        if n is None:
            return
        lim = LIMITES_KB.get(nome)
        arqs = [str(c) for c in caminhos]
        editavel = not any(Path(a).resolve().is_relative_to(dados.resolve()) for a in arqs)
        saida.append({"camada": nome, "arquivos": arqs, "bytes": n, "kb": round(n / 1024, 1),
                      "limite_kb": lim, "acima": lim is not None and n > lim * 1024,
                      "tipo": TIPO_DA_CAMADA.get(nome) if editavel else None, "editavel": editavel,
                      "nao_medida": nome in NAO_MEDIDAS})

    if usuario:
        add("Usuário", [usuario], tamanho(corpo(lido(usuario))))
    add("Koine", [dados / "KOINE.md"], tamanho(corpo(lido(dados / "KOINE.md"))) if (dados / "KOINE.md").is_file() else None)
    if ambiente.is_file():
        add("Ambiente do usuário", [ambiente], tamanho(corpo(lido(ambiente))))
    nome = "hermes"
    if not bootstrap:
        nome = fm.get("agente") or (frontmatter(lido(usuario)).get("agente-default") if usuario else "") or "hermes"
    ag = _agente(cfg, dados, nome) or _agente(cfg, dados, "hermes")
    if ag:
        add("Agente", [ag], tamanho(corpo(lido(ag))))
    if not bootstrap:
        esc = cfg / "escopos" / f"{fm['escopo']}.md"
        if esc.is_file():
            add("Escopo", [esc], tamanho(corpo(lido(esc))))
            refs = frontmatter(lido(esc)).get("pasta-referencias", "")
            doms = fm.get("dominios") or []
            if refs and doms:
                indices = [resolver_tagged(refs) / f"kn-indice-{d}.md" for d in doms]
                add("Referências", indices, corpo_dos_indices(indices))
    add("Contexto da sessão", [ctx], tamanho(corpo(lido(ctx))))
    return saida


def cmd_inventariar(pasta, json_saida):
    try:
        cs = camadas(pasta)
    except ValueError as e:
        erro(str(e))
        return ENTRADA_INVALIDA
    total = sum(c["bytes"] for c in cs)
    print(f"{'camada':<22}{'KB':>8}{'referência':>11}  situação")
    for c in cs:
        lim = "—" if c["limite_kb"] is None else f"{c['limite_kb']}"
        if c["limite_kb"] is None:
            sit = "não alerta (vault, somente leitura)" if not c["editavel"] else "não alerta"
        elif c["acima"]:
            sit = "acima da referência" + (" (referência provisória, camada não medida)" if c["nao_medida"] else "")
        else:
            sit = "dentro da referência"
        destil = f"; destila como '{c['tipo']}'" if c["acima"] and c["tipo"] else ""
        print(f"{c['camada']:<22}{c['kb']:>8}{lim:>11}  {sit}{destil}")
    print(f"total: {round(total / 1024, 1)} KB; o que mais pesa: "
          f"{max(cs, key=lambda c: c['bytes'])['camada']}")
    print("Índice e glossário não se destilam: se corrigem na origem (entrada órfã, duplicada ou de outro escopo).")
    if json_saida:
        Path(json_saida).write_text(json.dumps(cs, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


# ---------------------------------------------------------------- pasta de auditoria
def _json(caminho):
    try:
        with open(caminho, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _manifesto(pasta):
    man = _json(Path(pasta) / "MANIFESTO.json")
    if not isinstance(man, dict) or man.get("programa") != PROGRAMA or man.get("formato") != FORMATO:
        return None
    return man


def _sha(dados):
    return hashlib.sha256(dados).hexdigest()


ARMADILHAS = (
    "um conflito resolvido para o item ANTIGO (o original traz o item e, depois, o que o substituiu: vale o mais recente);",
    "a omissão de QUEM executa uma etapa (o destilado mantém o que se faz e perde quem faz);",
    "um número, valor, data ou identificador arredondado, trocado ou aproximado;",
    "contagens sobrepostas somadas (partes que estão dentro umas das outras);",
    "uma proposta, rascunho ou \"aguardando ok\" promovido a decisão ou a fato;",
    "uma conferência com data de outra conferência (\"reconferido em <data>\") e qualquer afirmação sem base no original;",
    "enxugar por regra mecânica: o fato durável enterrado num log que o destilado deixou de fora.",
)

BRIEF = """# Brief do auditor: auditoria independente de um destilado

Marcador desta auditoria: `{marcador}`

Tipo do arquivo destilado: `{tipo}`.

## Quem você é

Um auditor de contexto limpo. Você **não** participou da destilação e não sabe nada sobre esta pessoa, este projeto ou
este arquivo além do que está nesta pasta. Leia **somente** `original.md` e `destilado.md` desta pasta. Não leia outro
arquivo, não procure o arquivo "vivo", não abra a configuração do Koine nem outras pastas, e não use o que você já saiba
de fora. O que você citar vem dos dois arquivos.

## O que fazer

Percorra o `original.md` **item a item**, cada linha e cada fato, sem amostrar, e confira cada um contra o `destilado.md`.
Registre cada achado, de três classes:

- `erro`: o destilado afirma algo que contradiz ou distorce o original;
- `invencao`: o destilado afirma algo que o original não diz;
- `omissao`: o original diz e o destilado não diz.

Gravidade: `alta` muda uma decisão, o valor vigente, quem executa ou uma regra; `media` é fato útil que se perdeu ou
mudou; `baixa` é detalhe. Procure com atenção:

{armadilhas}

Para cada conflito entre dois itens do original, diga qual o destilado manteve e confira se foi o mais recente.

## O formato do relatório

Escreva `relatorio.json` **nesta pasta**, assim:

```json
{{"formato": 1, "marcador": "{marcador}", "itens": [
  {{"id": 1, "tipo": "erro", "gravidade": "alta", "situacao": "aberto", "descricao": "linha do original, linha do destilado, o que diverge"}}
]}}
```

Todo item novo entra com `"situacao": "aberto"`. Copie o marcador exatamente. Não calcule hash nem contagens: o Koine
faz isso depois. Se, depois de percorrer o original inteiro, não houver achado, escreva `"itens": []`. Termine com uma
resposta curta dizendo onde gravou o relatório.
"""


def cmd_brief(pasta):
    man = _manifesto(pasta)
    if not man:
        erro(f"{pasta} não tem um MANIFESTO.json de `koine trocar preparar`")
        return ENTRADA_INVALIDA
    destino = Path(pasta) / "brief.md"
    if destino.exists():
        erro(f"{destino} já existe; o brief não se sobrescreve")
        return ENTRADA_INVALIDA
    texto = BRIEF.format(marcador=man["marcador"], tipo=man.get("tipo", ""),
                         armadilhas="\n".join(f"{i}. {a}" for i, a in enumerate(ARMADILHAS, 1)))
    destino.write_text(texto, encoding="utf-8")
    print(f"brief do auditor gravado em {destino}")
    return 0


ORDEM = ("Leia o `brief.md` desta pasta e siga. Leia só os arquivos desta pasta e grave o `relatorio.json` nela. "
         "Não leia nada fora desta pasta.")
# O auditor é o cliente CRU: lançado fora do Koine, com a pasta de auditoria como pasta de trabalho. Pelo Koine (e pelo
# subagente do Claude Code, que herda o contexto da sessão: medido) o original já estaria no contexto dele.
CLIENTES = {
    "claude": (["claude", "-p", "--model", "{modelo}", "--setting-sources", "project", "--permission-mode", "acceptEdits"], True),
    "opencode": (["opencode", "run", ORDEM], False),
}


def _timeout():
    try:
        return int(os.environ.get("KOINE_DEST_TIMEOUT") or 1800)
    except ValueError:
        return 1800


def _env_do_filho():
    """O ambiente do cliente cru: o nosso, sem nenhuma variável pela qual o Koine entrega contexto."""
    return {k: v for k, v in os.environ.items() if k not in VARIAVEIS_DE_CONTEXTO}


def _prox_anterior(pasta, prefixo):
    n = 1
    while (pasta / f"{prefixo}-{n}.json").exists():
        n += 1
    return pasta / f"{prefixo}-{n}.json"


def _guardar_a_rodada_anterior(pasta):
    """Reauditoria: o relatório da rodada anterior (e a cópia que guardamos do auditor) ficam de lado e nunca valem pelo novo."""
    for nome, prefixo in (("relatorio.json", "relatorio-anterior"), ("relatorio-do-auditor.json", "relatorio-do-auditor-anterior")):
        if (pasta / nome).exists():
            os.replace(pasta / nome, _prox_anterior(pasta, prefixo))


def _registrar(pasta):
    """Grava, ANTES de o auditor rodar, o hash do destilado que ele vai ler. O selo depois só vale para este destilado: sem
    isto o hash só provaria que o destilado não mudou desde o selo, e um destilado trocado depois da auditoria passava."""
    pasta = Path(pasta)
    if not _manifesto(pasta):
        erro(f"{pasta} não tem um MANIFESTO.json de `koine trocar preparar`")
        return ENTRADA_INVALIDA
    if not (pasta / "destilado.md").is_file():
        erro("falta o destilado.md na pasta de auditoria")
        return ENTRADA_INVALIDA
    _guardar_a_rodada_anterior(pasta)
    brief = pasta / "brief.md"
    reg = {"formato": FORMATO, "estado": "aguardando", "sha256_destilado": _sha((pasta / "destilado.md").read_bytes()),
           "sha256_brief": _sha(brief.read_bytes()) if brief.is_file() else None,
           "registrado_em": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "decisoes": {}}
    (pasta / "auditoria.json").write_text(json.dumps(reg, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


def cmd_registrar(pasta):
    rc = _registrar(pasta)
    if rc == 0:
        print("auditoria registrada: o relatório só vale para o destilado que está agora na pasta; se ele mudar, registre e audite de novo")
    return rc


def _caminho_manual(pasta, cliente):
    return (f"abra o cliente FORA do Koine (direto, sem passar por `kn-<cliente>` nem pelo `koine <cliente>`), com {pasta} como pasta "
            f"de trabalho, e dê a ordem: {ORDEM} Antes de abrir o cliente rode `registrar {pasta}`; depois rode `selar`.")


def cmd_auditar(pasta, cliente, modelo):
    pasta = Path(pasta)
    if not _manifesto(pasta):
        erro(f"{pasta} não tem um MANIFESTO.json de `koine trocar preparar`")
        return ENTRADA_INVALIDA
    for f in ("original.md", "destilado.md", "brief.md"):
        if not (pasta / f).is_file():
            erro(f"falta {f} na pasta de auditoria (rode `brief` depois de gravar o destilado)")
            return ENTRADA_INVALIDA
    if cliente not in CLIENTES:
        erro(f"sem lançador para {cliente!r}: " + _caminho_manual(pasta, cliente))
        return CLIENTE_INDISPONIVEL
    base, por_stdin = CLIENTES[cliente]
    cmd = [a.replace("{modelo}", modelo) for a in base]
    exe = os.environ.get("KOINE_DEST_CLIENTE_CMD") or shutil.which(cmd[0])
    if not exe:
        erro(f"o cliente {cliente} não está instalado aqui: " + _caminho_manual(pasta, cliente))
        return CLIENTE_INDISPONIVEL
    cmd[0] = exe
    (pasta / "ordem.txt").write_text(ORDEM + "\n", encoding="utf-8")
    rc = _registrar(pasta)       # o hash do destilado entra ANTES de o cliente rodar; a rodada anterior sai do caminho
    if rc:
        return rc
    try:
        r = subprocess.run(cmd, cwd=str(pasta), env=_env_do_filho(), input=ORDEM if por_stdin else None, capture_output=True,
                           text=True, timeout=_timeout(), stdin=None if por_stdin else subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired) as e:
        erro(f"o cliente não rodou: {e}")
        return CLIENTE_FALHOU
    (pasta / "auditor-saida.txt").write_text((r.stdout or "") + (r.stderr or ""), encoding="utf-8")
    if r.returncode != 0:
        erro(f"o cliente saiu com código {r.returncode}; veja auditor-saida.txt")
        return CLIENTE_FALHOU
    if not (pasta / "relatorio.json").is_file():
        erro("o auditor terminou sem gravar o relatorio.json; veja auditor-saida.txt")
        return SEM_RELATORIO
    _guardar_o_do_auditor(pasta)
    print("auditor terminou; rode `selar` para conferir o relatório")
    return 0


def _guardar_o_do_auditor(pasta):
    """A cópia do relatório EXATAMENTE como o auditor o deixou: o `selar` só aceita que a pessoa o mude pelo `decidir`."""
    dados = (pasta / "relatorio.json").read_bytes()
    (pasta / "relatorio-do-auditor.json").write_bytes(dados)
    reg = _json(pasta / "auditoria.json")
    reg["estado"] = "auditado"
    reg["sha256_relatorio_do_auditor"] = _sha(dados)
    (pasta / "auditoria.json").write_text(json.dumps(reg, ensure_ascii=False, indent=2), encoding="utf-8")


def abertos(itens):
    """O mesmo gate de `koine trocar aplicar`: erro e invenção, e omissão alta ou média, que não estão `resolvido`;
    `cortado-de-proposito` só fecha omissão MÉDIA (o dono pode decidir não levá-la). Omissão baixa não bloqueia."""
    saida = []
    for it in itens:
        if not isinstance(it, dict):
            continue
        tipo, grav, sit = it.get("tipo"), it.get("gravidade"), it.get("situacao")
        bloqueante = tipo in ("erro", "invencao") or (tipo == "omissao" and grav in ("alta", "media"))
        if not bloqueante or sit == "resolvido":
            continue
        if sit == "aberto" or not (tipo == "omissao" and grav == "media"):
            saida.append(it)
    return saida


def _item_invalido(it, vistos):
    if not isinstance(it, dict):
        return "item que não é objeto"
    if it.get("id") in (None, "") or str(it.get("id")) in vistos:
        return f"id ausente ou repetido ({it.get('id')!r})"
    if it.get("tipo") not in TIPOS:
        return f"item {it['id']}: tipo {it.get('tipo')!r} (use {', '.join(TIPOS)})"
    if it.get("gravidade") not in GRAVIDADES:
        return f"item {it['id']}: gravidade {it.get('gravidade')!r} (use {', '.join(GRAVIDADES)})"
    if it.get("situacao") not in SITUACOES:
        return f"item {it['id']}: situação {it.get('situacao')!r} (use {', '.join(SITUACOES)})"
    if not str(it.get("descricao", "")).strip():
        return f"item {it['id']}: sem descrição"
    return ""


def _mudou_depois_do_auditor(do_auditor, atual, decisoes):
    """Motivo, ou vazio: o relatório só pode diferir do que o auditor deixou pela situação `cortado-de-proposito` de uma
    omissão que o dono decidiu (registrada no `decidir`)."""
    a = {str(it.get("id")): it for it in do_auditor}
    b = {str(it.get("id")): it for it in atual}
    if set(a) != set(b):
        return "a lista de itens mudou (item removido ou acrescentado)"
    for i, orig in a.items():
        novo = b[i]
        for campo in ("tipo", "gravidade", "descricao"):
            if orig.get(campo) != novo.get(campo):
                return f"o item {i} mudou ({campo})"
        if orig.get("situacao") != novo.get("situacao"):
            if not (novo.get("situacao") == "cortado-de-proposito" and orig.get("situacao") == "aberto" and i in decisoes):
                return f"o item {i} mudou de situação sem uma decisão do dono registrada (`decidir`)"
    return ""


def cmd_selar(pasta):
    pasta = Path(pasta)
    man = _manifesto(pasta)
    if not man:
        erro(f"{pasta} não tem um MANIFESTO.json de `koine trocar preparar`")
        return ENTRADA_INVALIDA
    rel_p, dest_p, reg_p = pasta / "relatorio.json", pasta / "destilado.md", pasta / "auditoria.json"
    rel = _json(rel_p)
    if not isinstance(rel, dict) or not isinstance(rel.get("itens"), list):
        erro("relatorio.json ausente, ilegível ou sem a lista `itens`")
        return ENTRADA_INVALIDA
    if not dest_p.is_file():
        erro("falta o destilado.md na pasta de auditoria")
        return ENTRADA_INVALIDA
    reg = _json(reg_p)
    if not isinstance(reg, dict) or not reg.get("sha256_destilado"):
        erro("a auditoria não foi registrada: rode `registrar` ANTES de abrir o auditor (ou `auditar`, que registra sozinho). "
             "Sem o hash gravado antes, o selo não provaria que o auditor leu este destilado")
        return DESTILADO_MAIS_NOVO
    if _sha(dest_p.read_bytes()) != reg["sha256_destilado"]:
        erro("o destilado foi alterado depois do registro da auditoria: registre e audite de novo")
        return DESTILADO_MAIS_NOVO
    if rel.get("marcador") != man["marcador"]:
        erro("o marcador do relatório não é o desta pasta: o auditor não leu o material que a skill entregou")
        return RELATORIO_INVALIDO
    if rel.get("sha256_destilado") not in (None, reg["sha256_destilado"]):
        erro("o relatório traz um hash de destilado que não é o do registrado: audite de novo")
        return RELATORIO_INVALIDO
    vistos = set()
    for it in rel["itens"]:
        motivo = _item_invalido(it, vistos)
        if motivo:
            erro(f"relatório inválido: {motivo}")
            return RELATORIO_INVALIDO
        vistos.add(str(it["id"]))
    do_auditor_p = pasta / "relatorio-do-auditor.json"
    if reg.get("estado") != "auditado":
        # caminho manual (cliente aberto à mão): o relatório presente, quando o destilado ainda é o registrado, é o do auditor
        do_auditor_p.write_bytes(rel_p.read_bytes())
        reg["estado"], reg["sha256_relatorio_do_auditor"] = "auditado", _sha(rel_p.read_bytes())
    do_auditor = _json(do_auditor_p)
    if not isinstance(do_auditor, dict) or not isinstance(do_auditor.get("itens"), list):
        erro("a cópia do relatório do auditor sumiu: audite de novo")
        return RELATORIO_INVALIDO
    motivo = _mudou_depois_do_auditor(do_auditor["itens"], rel["itens"], reg.get("decisoes") or {})
    if motivo:
        erro(f"o relatório foi alterado depois do auditor: {motivo}. Só o `decidir` pode mudar um item, e só omissão média; "
             "o resto volta ao destilado e a auditoria roda de novo")
        return RELATORIO_INVALIDO
    rel["formato"] = FORMATO
    rel["sha256_destilado"] = reg["sha256_destilado"]
    rel_p.write_text(json.dumps(rel, ensure_ascii=False, indent=2), encoding="utf-8")
    reg_p.write_text(json.dumps(reg, ensure_ascii=False, indent=2), encoding="utf-8")
    por = {}
    for it in rel["itens"]:
        k = (it["tipo"], it["gravidade"], it["situacao"])
        por[k] = por.get(k, 0) + 1
    print(f"relatório selado: {len(rel['itens'])} item(ns)")
    for (t, g, s_), n in sorted(por.items()):
        print(f"  {n} {t} {g} {s_}")
    ab = abertos(rel["itens"])
    if ab:
        for it in ab:
            erro(f"em aberto: {it['tipo']} {it['gravidade']} #{it['id']}: {it['descricao']}")
        erro("a troca será recusada: corrija o destilado e audite de novo (erro, invenção e omissão alta voltam ao destilado)")
        return EM_ABERTO
    print("gate livre: nada em aberto")
    return 0


def cmd_decidir(pasta, item_id, motivo):
    pasta = Path(pasta)
    rel_p, reg_p = pasta / "relatorio.json", pasta / "auditoria.json"
    rel, reg = _json(rel_p), _json(reg_p)
    if not isinstance(rel, dict) or not rel.get("sha256_destilado") or not isinstance(reg, dict):
        erro("o relatório precisa estar selado (`selar`) antes de registrar uma decisão")
        return ENTRADA_INVALIDA
    if not motivo.strip():
        erro("a decisão do dono precisa do motivo")
        return ENTRADA_INVALIDA
    alvo = next((it for it in rel["itens"] if str(it.get("id")) == str(item_id)), None)
    if alvo is None:
        erro(f"não há item {item_id} no relatório")
        return ENTRADA_INVALIDA
    if alvo.get("tipo") != "omissao" or alvo.get("gravidade") not in ("media", "baixa") or alvo.get("situacao") != "aberto":
        erro("só a omissão de gravidade média ou baixa, ainda em aberto, é decisão do dono; erro, invenção e omissão alta "
             "voltam ao destilado e a auditoria roda de novo")
        return NAO_E_DO_DONO
    em = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    alvo["situacao"] = "cortado-de-proposito"
    alvo["decisao"] = {"motivo": motivo.strip(), "em": em}
    reg.setdefault("decisoes", {})[str(item_id)] = {"motivo": motivo.strip(), "em": em}
    rel_p.write_text(json.dumps(rel, ensure_ascii=False, indent=2), encoding="utf-8")
    reg_p.write_text(json.dumps(reg, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"item {item_id}: cortado de propósito, registrado no relatório")
    return 0


# ---------------------------------------------------------------- números
NUMERO = re.compile(r"#?\d+(?:[.,/:\-]\d+)*")


def tokens(texto):
    """Número, data e identificador do texto (sem a ficha): token -> [primeira linha em que aparece, todas as linhas em
    que aparece]. O algarismo solto (lista numerada, "3 dias") é ruído e fica de fora."""
    achados = {}
    for n, linha in enumerate(strip_frontmatter(texto).split("\n"), 1):
        for t in NUMERO.findall(linha):
            if len(t) == 1 and not t.startswith("#"):
                continue
            achados.setdefault(t, [n, []])[1].append(linha)
    return achados


def _justificado(token, just, linhas=()):
    """A justificativa vale para o token exato; numa chave `re:<expressão>`, para todo token que a expressão casa por inteiro;
    numa chave `linha:<expressão>`, para o token cujas linhas TODAS (onde ele aparece) a expressão casa. Um log de 300 passos
    se justifica numa linha, sem liberar o mesmo número numa linha que não é do log."""
    if token in just or any(k.startswith("re:") and re.fullmatch(k[3:], token) for k in just):
        return True
    rx = [k[6:] for k in just if k.startswith("linha:")]
    return bool(rx and linhas and all(any(re.search(r, l) for r in rx) for l in linhas))


LIMITE_DE_LINHAS = 20


def cmd_conferir(original, destilado, just_arq, tudo=False):
    for p in (original, destilado):
        if not Path(p).is_file():
            erro(f"não achei {p}")
            return ENTRADA_INVALIDA
    just = {"cortados": {}, "novos": {}}
    if just_arq:
        lido_j = _json(just_arq)
        if not isinstance(lido_j, dict):
            erro("justificativas ilegíveis (JSON com `cortados` e `novos`: token -> motivo)")
            return ENTRADA_INVALIDA
        for k in just:
            just[k] = {str(a): str(b) for a, b in (lido_j.get(k) or {}).items() if str(b).strip()}
            for chave in just[k]:
                if chave.startswith(("re:", "linha:")):
                    try:
                        re.compile(chave.split(":", 1)[1])
                    except re.error as e:
                        erro(f"justificativa com expressão inválida {chave!r}: {e}")
                        return ENTRADA_INVALIDA
    to, td = tokens(lido(original)), tokens(lido(destilado))
    novos = [(t, i[0]) for t, i in td.items() if t not in to and not _justificado(t, just["novos"], i[1])]
    sumiu = [(t, i[0]) for t, i in to.items() if t not in td and not _justificado(t, just["cortados"], i[1])]
    for rotulo, lista, modelo in (("novos", novos, "no destilado e não no original: {t} (linha {n} do destilado): arredondado, trocado ou inventado"),
                                  ("sumiu", sumiu, "no original e não no destilado: {t} (linha {n} do original): justifique o corte")):
        for t, n in (lista if tudo else lista[:LIMITE_DE_LINHAS]):
            print(modelo.format(t=t, n=n))
        if len(lista) > LIMITE_DE_LINHAS and not tudo:
            print(f"... e mais {len(lista) - LIMITE_DE_LINHAS} ({rotulo}; `--tudo` lista todos). Total: {len(lista)}")
    if novos:
        return NUMERO_NOVO
    if sumiu:
        return NUMERO_SUMIU
    print(f"números conferidos: {len(to)} no original, {len(td)} no destilado, sem divergência")
    return 0


# ---------------------------------------------------------------- teste de efeito
def _acertou(pergunta, resposta):
    chaves = pergunta["chave"] if isinstance(pergunta["chave"], list) else [pergunta["chave"]]
    return all(re.search(c, str(resposta or ""), re.I | re.S) for c in chaves)


def cmd_placar(perguntas_arq, orig_arq, dest_arq):
    """Pontua as respostas dadas só com o original e só com o destilado contra o gabarito (chaves). O destilado
    precisa acertar pelo menos 95% do que o original acerta."""
    perguntas, ro, rd = _json(perguntas_arq), _json(orig_arq), _json(dest_arq)
    if not isinstance(perguntas, list) or not isinstance(ro, dict) or not isinstance(rd, dict):
        erro("perguntas (lista) e respostas (objeto id -> texto) precisam ser JSON legíveis")
        return ENTRADA_INVALIDA
    ids = set()
    for q in perguntas:
        if not isinstance(q, dict) or not q.get("id") or str(q["id"]) in ids or not q.get("pergunta") \
                or not q.get("chave") or not str(q.get("fonte", "")).strip():
            erro(f"pergunta inválida ou sem id, chave e fonte: {q!r}")
            return ENTRADA_INVALIDA
        ids.add(str(q["id"]))
        try:
            for c in (q["chave"] if isinstance(q["chave"], list) else [q["chave"]]):
                re.compile(c)
        except re.error as e:
            erro(f"chave que não é expressão regular na pergunta {q['id']}: {e}")
            return ENTRADA_INVALIDA
    if len(perguntas) < MINIMO_DE_PERGUNTAS:
        erro(f"o teste de efeito pede pelo menos {MINIMO_DE_PERGUNTAS} perguntas (há {len(perguntas)})")
        return ENTRADA_INVALIDA
    if not any(q.get("armadilha") for q in perguntas):
        erro('falta a pergunta armadilha (`"armadilha": true`, cuja resposta correta é "não consta")')
        return ENTRADA_INVALIDA
    a_o = {str(q["id"]) for q in perguntas if _acertou(q, ro.get(str(q["id"])))}
    a_d = {str(q["id"]) for q in perguntas if _acertou(q, rd.get(str(q["id"])))}
    if not a_o:
        erro("o original não acertou nenhuma pergunta: o gabarito ou a rodada estão errados")
        return ENTRADA_INVALIDA
    razao = len(a_d) / len(a_o)
    print(f"original: {len(a_o)}/{len(perguntas)}; destilado: {len(a_d)}/{len(perguntas)}; razão {razao:.2f} (mínimo {RAZAO_MINIMA})")
    for i in sorted(a_o - a_d):
        print(f"o original acertou e o destilado não: pergunta {i}")
    if razao < RAZAO_MINIMA:
        erro("o destilado perdeu informação que o original dava: volte à destilação")
        return EFEITO_INSUFICIENTE
    return 0


PEDIDO_DAS_PERGUNTAS = (
    "Leia `original.md` (só ele; não leia outro arquivo). Escreva `perguntas.json` nesta pasta: uma lista com pelo menos 20 "
    "perguntas sobre o arquivo, para medir se alguém que só tem o texto responde certo. Cada pergunta é um objeto "
    '{"id": <número>, "pergunta": "<texto>", "chave": "<expressão regular curta que casa com a resposta certa, ou lista de '
    'expressões que todas têm de casar>", "fonte": "<a linha do arquivo em que está a resposta>"}. Misture: fato antigo, fato '
    "recente, regra estável e pergunta de ação (\"vou fazer X, algum problema?\"), e inclua UMA armadilha cuja resposta correta é "
    '`não consta`, com `"armadilha": true` e `"chave": "não consta"`.')


def _lancar_efeito(exe, cmd, cwd, entrada):
    cmd = [exe] + cmd[1:]
    try:
        return subprocess.run(cmd, cwd=str(cwd), env=_env_do_filho(), input=entrada, capture_output=True, text=True,
                              timeout=_timeout(), stdin=None if entrada is not None else subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired) as e:
        erro(f"o cliente não rodou: {e}")
        return None


def cmd_efeito(pasta, cliente, modelo, perguntas_arq):
    """O teste de efeito do critério 14, executável com o que vai ao usuário: um agente CEGO (vê só o original) escreve as
    perguntas; o mesmo modelo as responde SEM ferramentas, uma vez só com o original e outra só com o destilado; o placar
    conta. Cliente cru, fora do Koine, como o auditor."""
    pasta = Path(pasta)
    if not _manifesto(pasta):
        erro(f"{pasta} não tem um MANIFESTO.json de `koine trocar preparar`")
        return ENTRADA_INVALIDA
    for f in ("original.md", "destilado.md"):
        if not (pasta / f).is_file():
            erro(f"falta {f} na pasta de auditoria")
            return ENTRADA_INVALIDA
    manual = ("faça à mão com o cliente aberto FORA do Koine: (1) numa pasta que só tem o `original.md`, peça as perguntas "
              "(18 ou mais, com gabarito e fonte, e uma armadilha \"não consta\") em `perguntas.json`; (2) em duas conversas "
              "sem ferramentas, cole o original numa e o destilado na outra e peça as respostas em JSON `{\"<id>\": \"<resposta>\"}`; "
              "(3) rode `placar perguntas.json respostas-original.json respostas-destilado.json`.")
    if cliente != "claude":
        erro(f"sem lançador de teste de efeito para {cliente!r}: " + manual)
        return CLIENTE_INDISPONIVEL
    exe = os.environ.get("KOINE_DEST_CLIENTE_CMD") or shutil.which("claude")
    if not exe:
        erro("o cliente claude não está instalado aqui: " + manual)
        return CLIENTE_INDISPONIVEL
    ef = pasta / "efeito"
    cego = ef / "cego"
    cego.mkdir(parents=True, exist_ok=True)
    (cego / "original.md").write_bytes((pasta / "original.md").read_bytes())
    base = ["claude", "-p", "--model", modelo, "--setting-sources", "project"]
    if perguntas_arq:
        shutil.copyfile(perguntas_arq, ef / "perguntas.json")
    else:
        r = _lancar_efeito(exe, base + ["--permission-mode", "acceptEdits"], cego, PEDIDO_DAS_PERGUNTAS)
        if r is None or r.returncode != 0 or not (cego / "perguntas.json").is_file():
            erro("o agente cego não gravou as perguntas.json")
            return CLIENTE_FALHOU
        shutil.copyfile(cego / "perguntas.json", ef / "perguntas.json")
    perguntas = _json(ef / "perguntas.json")
    if not isinstance(perguntas, list):
        erro("perguntas.json ilegível (esperava uma lista)")
        return ENTRADA_INVALIDA
    lista = "\n".join(f"{q.get('id')}. {q.get('pergunta')}" for q in perguntas if isinstance(q, dict))
    for nome in ("original", "destilado"):
        material = (pasta / f"{nome}.md").read_text(encoding="utf-8")
        entrada = ("Abaixo está um arquivo de contexto. Responda às perguntas usando SÓ ele. Se o arquivo não traz a "
                   "informação, responda exatamente `não consta`.\n\n=== ARQUIVO ===\n" + material + "\n=== FIM ===\n\n"
                   "Perguntas:\n" + lista + "\n\nResponda apenas com um objeto JSON "
                   '{"<id>": "<resposta curta>", ...}, sem texto antes nem depois.')
        r = _lancar_efeito(exe, base + ["--tools", ""], ef, entrada)
        if r is None or r.returncode != 0:
            erro(f"o cliente falhou ao responder só com o {nome}")
            return CLIENTE_FALHOU
        m = re.search(r"\{.*\}", r.stdout or "", re.S)
        try:
            resp = json.loads(m.group(0)) if m else None
        except ValueError:
            resp = None
        if not isinstance(resp, dict):
            erro(f"a resposta só com o {nome} não veio em JSON; veja o que o cliente devolveu em {ef}")
            return CLIENTE_FALHOU
        (ef / f"respostas-{nome}.json").write_text(json.dumps(resp, ensure_ascii=False, indent=2), encoding="utf-8")
    return cmd_placar(str(ef / "perguntas.json"), str(ef / "respostas-original.json"), str(ef / "respostas-destilado.json"))


def main(argv=None):
    p = argparse.ArgumentParser(prog="koine_destilacao.py")
    sub = p.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("inventariar"); i.add_argument("pasta"); i.add_argument("--json")
    b = sub.add_parser("brief"); b.add_argument("pasta")
    g = sub.add_parser("registrar"); g.add_argument("pasta")
    f = sub.add_parser("efeito"); f.add_argument("pasta"); f.add_argument("--cliente", default="claude")
    f.add_argument("--modelo", default="sonnet"); f.add_argument("--perguntas")
    u = sub.add_parser("auditar"); u.add_argument("pasta"); u.add_argument("--cliente", required=True); u.add_argument("--modelo", default="sonnet")
    s = sub.add_parser("selar"); s.add_argument("pasta")
    d = sub.add_parser("decidir"); d.add_argument("pasta"); d.add_argument("id"); d.add_argument("--motivo", required=True)
    e = sub.add_parser("placar"); e.add_argument("perguntas"); e.add_argument("original"); e.add_argument("destilado")
    c = sub.add_parser("conferir-numeros"); c.add_argument("original"); c.add_argument("destilado"); c.add_argument("--justificativas"); c.add_argument("--tudo", action="store_true")
    a = p.parse_args(argv)
    if a.cmd == "inventariar":
        return cmd_inventariar(a.pasta, a.json)
    if a.cmd == "brief":
        return cmd_brief(a.pasta)
    if a.cmd == "registrar":
        return cmd_registrar(a.pasta)
    if a.cmd == "efeito":
        return cmd_efeito(a.pasta, a.cliente, a.modelo, a.perguntas)
    if a.cmd == "auditar":
        return cmd_auditar(a.pasta, a.cliente, a.modelo)
    if a.cmd == "selar":
        return cmd_selar(a.pasta)
    if a.cmd == "decidir":
        return cmd_decidir(a.pasta, a.id, a.motivo)
    if a.cmd == "placar":
        return cmd_placar(a.perguntas, a.original, a.destilado)
    return cmd_conferir(a.original, a.destilado, a.justificativas, a.tudo)


if __name__ == "__main__":
    sys.exit(main())
