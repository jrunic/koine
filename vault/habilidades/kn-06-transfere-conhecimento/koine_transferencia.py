#!/usr/bin/env python3
"""Transferência de conhecimento entre agentes Koine, por projetos escolhidos. Só biblioteca padrão.

Origem (a pessoa que passa os projetos):
  python3 koine_transferencia.py inventariar PASTA [PASTA ...] [--json ARQUIVO]
  python3 koine_transferencia.py montar DESTINO --origem NOME --decisoes ARQUIVO.json PASTA [PASTA ...]
Destino (a pessoa que recebe):
  python3 koine_transferencia.py receber PACOTE.zip PASTA_DE_RECEBIMENTO [--versao-koine X.Y.Z]
  python3 koine_transferencia.py conferir PASTA_DE_RECEBIMENTO [--versao-koine X.Y.Z]
  python3 koine_transferencia.py colisoes PASTA_DE_RECEBIMENTO [--projetos PASTA_BASE] [--depois]
  python3 koine_transferencia.py acrescimo ANTES DEPOIS

Códigos de saída: 0 ok; 1 `colisoes` achou o que tratar; 2 entrada inválida; 3 há memória da ferramenta;
4 achado sem decisão (ou arquivo que nunca vai); 5 arquivo extraído fora da regra; 6 conferência falhou;
7 recebimento em lugar proibido.
"""
import argparse
import datetime
import difflib
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

MARCA = "koine_transferencia"
VERSAO_MINIMA = "0.21.0"
GERADO = "<!-- gerado por kn-agente -->"
SKILLS = {
    "claude": ".claude/skills",
    "agy": ".gemini/antigravity-cli/skills",
    "copilot": ".copilot/skills",
    "opencode": ".config/opencode/skills",
    "codex": ".agents/skills",
}
CLASSES = ("escopo", "dominio", "usuario", "agente", "ambiente", "referencia")
NUNCA_VAI = ("daemon-keypair.json", "server-id", "local-credential", "cli-client-id", ".credentials.json")
NAO_TRANSFERIDO = ["identidade do Paseo (chaves, id do servidor, credencial)", "login do cliente de IA",
                   "credenciais e contas (o destino usa as suas)", "rotina agendada (continua na origem)",
                   "vault e skills kn-* (cada máquina instala as suas)", "memória da ferramenta (só migrada)"]
NOME_DE_CREDENCIAL = re.compile(
    r"(?i)^(\.env(\..*)?|credentials?(\..*)?|.*\.pem|id_(rsa|ed25519|ecdsa)(\.pub)?|rclone\.conf|"
    r"\.credentials\.json|local-credential|daemon-keypair\.json|.*\.p12|.*\.pfx)$")
REGRAS = [
    ("cpf", "sensivel", re.compile(r"(?<!\d)\d{3}\.\d{3}\.\d{3}-\d{2}(?!\d)")),
    ("cnpj", "sensivel", re.compile(r"(?<!\d)\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}(?!\d)")),
    ("email", "sensivel", re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")),
    ("telefone", "sensivel", re.compile(r"(?<!\d)\(?\d{2}\)?\s?9?\d{4}-\d{4}(?!\d)")),
    ("chave-sk", "credencial", re.compile(r"\bsk-[A-Za-z0-9_-]{16,}")),
    ("chave-aws", "credencial", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("chave-github", "credencial", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}")),
    ("chave-privada", "credencial", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("segredo-atribuido", "credencial",
     re.compile(r"(?i)\b(senha|password|passwd|pass|secret|token|api[_-]?key)\b\s*[:=]\s*['\"]?[^\s'\"]{6,}")),
]
BAK = re.compile(r"\.bak([.\-][A-Za-z0-9]+)*$")
LIMITE_VARREDURA = 5 * 1024 * 1024


def casa():
    return Path.home()


def pasta_config(h):
    base = os.environ.get("XDG_CONFIG_HOME")
    return (Path(base) if base else h / ".config") / "koine"


def pasta_paseo(h):
    return Path(os.environ.get("PASEO_HOME") or h / ".paseo")


def sha(caminho):
    d = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            d.update(bloco)
    return d.hexdigest()


def _id(*partes):
    return hashlib.sha1("|".join(partes).encode("utf-8")).hexdigest()[:8]


def frontmatter(texto):
    m = re.match(r"\A---\r?\n(.*?)\r?\n---[ \t]*(\r?\n|\Z)", texto, re.S)
    campos, chave = {}, None
    if not m:
        return campos
    for linha in m.group(1).splitlines():
        item = re.match(r"^\s+-\s+(.*?)\s*$", linha)
        if item and chave:
            if not isinstance(campos.get(chave), list):
                campos[chave] = []
            campos[chave].append(item.group(1).strip("'\""))
            continue
        par = re.match(r"^([\w-]+):\s*(.*?)\s*$", linha)
        if not par:
            continue
        chave, valor = par.group(1), par.group(2).strip("'\"")
        if valor.startswith("[") and valor.endswith("]"):
            campos[chave] = [v.strip().strip("'\"") for v in valor[1:-1].split(",") if v.strip()]
        elif valor == "":
            campos[chave] = ""
        else:
            campos[chave] = valor
    return campos


def lido(caminho):
    try:
        return Path(caminho).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def resolver_tagged(tagged, h):
    if tagged.startswith("home:"):
        return str(h / tagged[len("home:"):])
    if tagged.startswith("abs:"):
        return tagged[len("abs:"):]
    return tagged


def _e_link(p):
    """Link simbólico ou junção do Windows (a junção só é `isjunction` desde o Python 3.12: antes, o atributo do
    sistema de arquivos é o único sinal)."""
    if os.path.islink(p) or getattr(os.path, "isjunction", lambda _: False)(p):
        return True
    try:
        return bool(os.lstat(p).st_file_attributes & 0x400)   # FILE_ATTRIBUTE_REPARSE_POINT (só existe no Windows)
    except (OSError, AttributeError):
        return False


def _eh_binario(bruto):
    return b"\0" in bruto[:8192]


def varrer_texto(texto):
    """[(regra, tipo, linha)]: a primeira linha de cada regra. Nunca devolve o trecho achado."""
    achados = {}
    for n, linha in enumerate(texto.splitlines(), 1):
        for regra, tipo, rx in REGRAS:
            if regra not in achados and rx.search(linha):
                achados[regra] = (regra, tipo, n)
    return list(achados.values())


def varrer_arquivo(caminho):
    """[(regra, tipo, linha)] de um arquivo. Binário ou grande demais vira `nao-varrido`."""
    achados = []
    if NOME_DE_CREDENCIAL.match(os.path.basename(caminho)):
        achados.append(("nome-de-credencial", "credencial", 0))
    try:
        tamanho = os.path.getsize(caminho)
        if tamanho > LIMITE_VARREDURA:
            return achados + [("nao-varrido", "nao-varrido", 0)]
        with open(caminho, "rb") as f:
            bruto = f.read()
    except OSError:
        return achados + [("nao-varrido", "nao-varrido", 0)]
    if _eh_binario(bruto):
        return achados + [("nao-varrido", "nao-varrido", 0)]
    return achados + varrer_texto(bruto.decode("utf-8", errors="replace"))


def achado(item, rel, onde, regra, tipo, linha, exige):
    return {"id": _id(item, rel, onde, regra), "item": item, "arquivo": rel, "onde": onde,
            "regra": regra, "tipo": tipo, "linha": linha, "exige-decisao": exige}


def arvore(pasta):
    """(regulares, fora): regulares = [(rel, abs)]; fora = [{arquivo, motivo, abs}]. Não segue link."""
    regulares, fora = [], []
    for raiz, dirs, nomes in os.walk(pasta, followlinks=False):
        for d in sorted(list(dirs)):
            p = os.path.join(raiz, d)
            rel = os.path.relpath(p, pasta).replace(os.sep, "/")
            if d == ".git":
                dirs.remove(d)
                fora.append({"arquivo": rel, "motivo": "git", "abs": p})
            elif _e_link(p):
                dirs.remove(d)
                fora.append({"arquivo": rel, "motivo": "link", "abs": p})
        dirs.sort()
        for n in sorted(nomes):
            p = os.path.join(raiz, n)
            rel = os.path.relpath(p, pasta).replace(os.sep, "/")
            if n == ".git":
                fora.append({"arquivo": rel, "motivo": "git", "abs": p})
            elif _e_link(p):
                fora.append({"arquivo": rel, "motivo": "link", "abs": p})
            elif BAK.search(n):
                fora.append({"arquivo": rel, "motivo": "bak", "abs": p})
            elif lido(p)[:80].startswith(GERADO) and os.path.getsize(p) < LIMITE_VARREDURA:
                fora.append({"arquivo": rel, "motivo": "gerado", "abs": p})
            else:
                regulares.append((rel, p))
    return regulares, fora


def achados_do_que_ficou_de_fora(item, fora):
    """O que não vai também é varrido: a dona vê o que ficou de fora e por quê. Não exige decisão."""
    saida = []
    for f in fora:
        if f["motivo"] == "bak" or (f["motivo"] == "link" and os.path.isfile(f["abs"])):
            alvos = [(f["arquivo"], f["abs"])]
        elif f["motivo"] == "link" and os.path.isdir(f["abs"]):
            alvos = []
            for raiz, _, nomes in os.walk(f["abs"]):
                alvos += [(f["arquivo"] + "/" + n, os.path.join(raiz, n)) for n in sorted(nomes)]
                if len(alvos) > 500:
                    break
        else:
            continue
        for rel, p in alvos:
            for regra, tipo, linha in varrer_arquivo(p):
                if tipo != "nao-varrido":
                    saida.append(achado(item, rel, f["motivo"], regra, tipo, linha, False))
    return saida


def varrer_historico(item, pasta):
    """Varre o histórico do git da pasta (linhas acrescentadas ou removidas). Devolve (achados, aviso)."""
    raiz = raiz_git(pasta)
    if not os.path.exists(os.path.join(raiz, ".git")):
        return [], None
    comando = ["git", "-C", raiz, "log", "--all", "-p", "--no-color", "--format=commit %h"]
    rel = os.path.relpath(os.path.realpath(pasta), raiz)
    if rel != ".":
        comando += ["--", rel]          # repositório maior: só o que toca a pasta do projeto
    try:
        r = subprocess.run(comando, capture_output=True, text=True, errors="replace", timeout=120)
    except (OSError, subprocess.TimeoutExpired):
        return [], f"{item}: histórico do git NÃO varrido (git ausente ou lento)"
    if r.returncode != 0:
        return [], f"{item}: histórico do git NÃO varrido (o git saiu com erro)"
    vistos, saida, commit = set(), [], "?"
    for linha in r.stdout.splitlines():
        if linha.startswith("commit "):
            commit = linha[7:]
        elif linha.startswith(("+", "-")):
            for regra, tipo, rx in REGRAS:
                if regra not in vistos and rx.search(linha):
                    vistos.add(regra)
                    saida.append(achado(item, f".git@{commit}", "historico", regra, tipo, 0, False))
    return saida, None


def raiz_git(pasta):
    pasta = os.path.realpath(pasta)
    atual = pasta
    while True:
        if os.path.exists(os.path.join(atual, ".git")):
            return atual
        pai = os.path.dirname(atual)
        if pai == atual:
            return pasta
        atual = pai


def chave_do_projeto(caminho):
    return re.sub(r"[^A-Za-z0-9]", lambda m: "--" if ord(m.group()) > 0xFFFF else "-", caminho)


def memoria_da_pasta(h, pasta):
    base = Path(os.environ.get("CLAUDE_CONFIG_DIR") or h / ".claude")
    configurado = ""
    try:
        valor = json.loads((base / "settings.json").read_text(encoding="utf-8")).get("autoMemoryDirectory")
        if isinstance(valor, str) and valor:
            valor = str(h / valor[2:]) if valor.startswith("~/") else valor
            configurado = valor if os.path.isabs(valor) else ""
    except (OSError, ValueError, AttributeError):
        pass
    raiz = raiz_git(pasta)
    nome = os.environ.get("CLAUDE_CODE_PROJECT_DIR_NAME") or chave_do_projeto(raiz)
    diretorio = Path(configurado) if configurado else base / "projects" / nome / "memory"
    arquivos = []
    if diretorio.is_dir():
        for n in sorted(os.listdir(diretorio)):
            p = diretorio / n
            if n.endswith(".md") and p.is_file() and (n != "MEMORY.md" or lido(p).strip()):
                arquivos.append(n)
    return {"diretorio": str(diretorio), "arquivos": arquivos, "compartilhada-por-todos": bool(configurado),
            "raiz-do-git": raiz, "divide-com-o-repositorio": os.path.realpath(pasta) != raiz}


def rotinas_da_pasta(h, pasta):
    """Rotinas que citam a pasta, em cada fonte. Só leitura; nunca fala com daemon."""
    achadas = []
    pastas = {os.path.realpath(pasta), str(pasta)}

    formas = set()
    for p in pastas:
        formas |= {p, p.replace("\\", "\\\\"), p.replace("\\", "/"), p.replace("/", "\\"),
                   p.replace("/", "\\\\")}

    def cita(texto):
        return any(f in texto for f in formas)

    sch = pasta_paseo(h) / "schedules"
    if sch.is_dir():
        for arq in sorted(sch.glob("*.json")):
            if cita(lido(arq)):
                achadas.append({"fonte": "paseo", "onde": str(arq), "projeto": os.path.basename(pasta)})
    cron = os.environ.get("KOINE_TRANSF_CRONTAB")
    texto_cron = lido(cron) if cron else ""
    if not cron and os.name != "nt":
        try:
            texto_cron = subprocess.run(["crontab", "-l"], capture_output=True, text=True, errors="replace",
                                        timeout=10).stdout
        except (OSError, subprocess.TimeoutExpired):
            texto_cron = ""
    for linha in texto_cron.splitlines():
        if not linha.lstrip().startswith("#") and cita(linha):
            achadas.append({"fonte": "cron", "onde": linha.strip(), "projeto": os.path.basename(pasta)})
    agentes = h / "Library" / "LaunchAgents"
    if agentes.is_dir():
        for arq in sorted(agentes.glob("*.plist")):
            if cita(lido(arq)):
                achadas.append({"fonte": "launchd", "onde": str(arq), "projeto": os.path.basename(pasta)})
    if os.name == "nt":
        try:
            saida = subprocess.run(["schtasks", "/query", "/fo", "csv", "/v"], capture_output=True, text=True,
                                   errors="replace", timeout=30).stdout
        except (OSError, subprocess.TimeoutExpired):
            saida = ""
        for linha in saida.splitlines():
            if cita(linha) or cita(linha.replace("\\", "/")):
                achadas.append({"fonte": "agendador-do-windows", "onde": linha[:120], "projeto": os.path.basename(pasta)})
    return achadas


def skills_candidatas(h, config, textos):
    achadas = {}
    pastas = [("usuario", config / "habilidades")] + [(f"cliente:{c}", h / rel) for c, rel in SKILLS.items()]
    for origem, base in pastas:
        if not base.is_dir():
            continue
        for d in sorted(os.listdir(base)):
            real = os.path.realpath(base / d)
            if os.path.isfile(os.path.join(real, "SKILL.md")) and not re.match(r"^kn-\d{2}-", d) and d not in achadas:
                citada = any(re.search(r"(?<![\w-])" + re.escape(d) + r"(?![\w-])", t) for t in textos)
                achadas[d] = {"nome": d, "onde": origem, "pasta": real, "citada": citada}
    return list(achadas.values())


def arquivo_do_usuario(config):
    try:
        mds = [f for f in os.listdir(config) if f.endswith(".md") and f.lower() != "ambiente.md"]
    except OSError:
        return None
    return str(config / mds[0]) if len(mds) == 1 else None


def inventariar(h, pastas):
    config = pasta_config(h)
    inv = {"gerado-por": MARCA, "home": str(h), "config": str(config), "projetos": [], "achados": [], "fora": [],
           "avisos": [], "rotinas": [], "memoria": [], "skills": [], "referencias": [], "classes": {}}
    textos = []
    memorias = {}
    for pasta in pastas:
        pasta = str(Path(pasta).resolve())
        nome = os.path.basename(pasta)
        ctx = os.path.join(pasta, "CONTEXTO.md")
        texto = lido(ctx)
        textos.append(texto)
        fm = frontmatter(texto)
        regulares, fora = arvore(pasta)
        projeto = {"nome": nome, "pasta": pasta, "escopo": fm.get("escopo", ""), "dominios": fm.get("dominios", []),
                   "agente": fm.get("agente", ""), "arquivos": len(regulares)}
        inv["projetos"].append(projeto)
        for rel, p in regulares:
            for regra, tipo, linha in varrer_arquivo(p):
                inv["achados"].append(achado(nome, rel, "arquivo", regra, tipo, linha, True))
        for f in fora:
            inv["fora"].append({"item": nome, "arquivo": f["arquivo"], "motivo": f["motivo"]})
        inv["achados"] += achados_do_que_ficou_de_fora(nome, fora)
        hist, aviso = varrer_historico(nome, pasta)
        inv["achados"] += hist
        if aviso:
            inv["avisos"].append(aviso)
        inv["rotinas"] += rotinas_da_pasta(h, pasta)
        mem = memoria_da_pasta(h, pasta)
        if mem["arquivos"]:
            memorias[mem["diretorio"]] = dict(mem, projetos=memorias.get(mem["diretorio"], {}).get("projetos", []) + [nome])
        esc = pasta_config(h) / "escopos" / f"{projeto['escopo']}.md"
        classes = inv["classes"].setdefault(nome, {})
        classes["escopo"] = {"arquivo": str(esc), "existe": esc.is_file()}
        classes["dominios"] = [{"nome": d, "arquivo": str(config / "dominios" / f"{d}.md"),
                                "existe": (config / "dominios" / f"{d}.md").is_file()} for d in projeto["dominios"]]
        ag = config / "agentes" / f"{projeto['agente']}.md" if projeto["agente"] else None
        classes["agente"] = {"nome": projeto["agente"], "arquivo": str(ag) if ag else "", "existe": bool(ag and ag.is_file())}
        refs = fm_refs = ""
        if esc.is_file():
            fm_refs = frontmatter(lido(esc)).get("pasta-referencias", "")
            refs = resolver_tagged(fm_refs, h) if fm_refs else ""
        if refs and os.path.isdir(refs):
            reg, fora_r = arvore(refs)
            ja = {r["pasta"] for r in inv["referencias"]}
            if refs not in ja:
                inv["referencias"].append({"escopo": projeto["escopo"], "pasta": refs,
                                           "arquivos": [rel for rel, _ in reg]})
                for rel, p in reg:
                    for regra, tipo, linha in varrer_arquivo(p):
                        inv["achados"].append(achado("referencias:" + projeto["escopo"], rel, "arquivo", regra, tipo, linha, True))
    inv["memoria"] = list(memorias.values())
    usuario = arquivo_do_usuario(config)
    inv["classes"]["_config"] = {"usuario": usuario or "", "ambiente": str(config / "ambiente" / "ambiente.md"),
                                 "ambiente-existe": (config / "ambiente" / "ambiente.md").is_file()}
    inv["skills"] = skills_candidatas(h, config, textos)
    for sk in inv["skills"]:
        reg_sk, _ = arvore(sk["pasta"])
        for rel, p in reg_sk:
            for regra, tipo, linha in varrer_arquivo(p):
                inv["achados"].append(achado(f"skill:{sk['nome']}", rel, "arquivo", regra, tipo, linha, True))
    ids = {}
    for a in inv["achados"]:
        ids[a["id"]] = a
    inv["achados"] = sorted(ids.values(), key=lambda a: (a["item"], a["arquivo"], a["regra"], a["onde"]))
    return inv


def mostrar(inv):
    print(f"Casa: {inv['home']}\nConfiguração do Koine: {inv['config']}")
    for p in inv["projetos"]:
        print(f"\nProjeto {p['nome']}: escopo={p['escopo'] or '(nenhum)'} domínios={p['dominios']} "
              f"agente={p['agente'] or '(nenhum)'} arquivos={p['arquivos']}")
        c = inv["classes"][p["nome"]]
        print(f"  escopo: {'existe' if c['escopo']['existe'] else 'NÃO EXISTE'} ({c['escopo']['arquivo']})")
        for d in c["dominios"]:
            print(f"  domínio {d['nome']}: {'existe' if d['existe'] else 'NÃO EXISTE'}")
        if c["agente"]["nome"]:
            print(f"  agente {c['agente']['nome']}: {'existe' if c['agente']['existe'] else 'NÃO EXISTE'}")
    cfg = inv["classes"]["_config"]
    print(f"\nArquivo do usuário: {cfg['usuario'] or '(não achei um só)'}\nAmbiente: {cfg['ambiente']} "
          f"({'existe' if cfg['ambiente-existe'] else 'não existe'})")
    for r in inv["referencias"]:
        print(f"Pasta-referências do escopo {r['escopo']}: {r['pasta']} ({len(r['arquivos'])} arquivos)")
    print("\nMEMÓRIA DA FERRAMENTA:" + ("" if inv["memoria"] else " nenhuma"))
    for m in inv["memoria"]:
        print(f"  {m['diretorio']}: {len(m['arquivos'])} arquivos (projetos: {m['projetos']})"
              + ("; diretório ÚNICO de todos os projetos" if m["compartilhada-por-todos"] else "")
              + ("; a pasta é parte de um repositório maior e divide a memória dele" if m["divide-com-o-repositorio"] else ""))
    print("\nSkills que não são kn-*:")
    for s in inv["skills"]:
        print(f"  {s['nome']} ({s['onde']}) {'citada' if s['citada'] else 'não citada'}")
    print("\nSensíveis e credenciais (a dona decide; o trecho não é impresso):")
    for a in inv["achados"]:
        print(f"  [{a['id']}] {a['tipo']}/{a['regra']} em {a['item']}:{a['arquivo']} ({a['onde']}"
              f"{', linha ' + str(a['linha']) if a['linha'] else ''})" + ("" if a["exige-decisao"] else " — FICA DE FORA"))
    print("\nFica de fora por padrão (histórico do git, cópias .bak, links, arquivos gerados):")
    for f in inv["fora"]:
        print(f"  {f['motivo']}: {f['item']}/{f['arquivo']}")
    print("\nRotinas que citam os projetos (NÃO vão; continuam na origem):")
    for r in inv["rotinas"]:
        print(f"  {r['fonte']}: {r['onde']}")
    for a in inv["avisos"]:
        print(f"AVISO: {a}")


def cmd_inventariar(args):
    for p in args.pastas:
        if not os.path.isdir(p):
            print(f"erro: {p} não é uma pasta", file=sys.stderr)
            return 2
    inv = inventariar(casa(), args.pastas)
    mostrar(inv)
    if args.json:
        Path(args.json).write_text(json.dumps(inv, indent=2, ensure_ascii=False), encoding="utf-8")
    return 0


def lugar_proibido_para_extraidos(h, pasta):
    """Os três lugares onde um arquivo extraído não pode ficar: a pasta de configuração do Koine (qualquer .md na
    raiz vira segundo arquivo de usuário), `agentes/` e as pastas-referências dos escopos."""
    real = os.path.realpath(pasta)
    config = os.path.realpath(pasta_config(h))
    proibidos = [config]
    esc = pasta_config(h) / "escopos"
    if esc.is_dir():
        for md in sorted(esc.glob("*.md")):
            ref = frontmatter(lido(md)).get("pasta-referencias", "")
            if ref:
                proibidos.append(os.path.realpath(resolver_tagged(ref, h)))
    for p in proibidos:
        if real == p or real.startswith(p + os.sep):
            return p
    return None


def montar(h, destino, origem, decisoes_arq, pastas):
    if not re.match(r"^[a-z0-9]+(-[a-z0-9]+)*$", origem):
        print("erro: --origem só aceita letras minúsculas, dígitos e hífen", file=sys.stderr)
        return 2
    destino = Path(destino)
    if destino.exists() and any(destino.iterdir()):
        print(f"erro: {destino} não está vazia; use uma pasta nova", file=sys.stderr)
        return 2
    try:
        dec = json.loads(Path(decisoes_arq).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        print("erro: não consegui ler o arquivo de decisões (JSON)", file=sys.stderr)
        return 2
    for p in pastas:
        if not os.path.isdir(p):
            print(f"erro: {p} não é uma pasta", file=sys.stderr)
            return 2
    inv = inventariar(h, pastas)
    if inv["memoria"]:
        for m in inv["memoria"]:
            print(f"RECUSADO: há memória da ferramenta em {m['diretorio']} ({len(m['arquivos'])} arquivos). "
                  "Migre antes (guia de correção) e rode de novo.", file=sys.stderr)
        return 3
    decididas = dec.get("achados", {})
    extraidos_dir = Path(dec.get("extraidos", "")) if dec.get("extraidos") else None
    extraidos = []
    if extraidos_dir:
        if not extraidos_dir.is_dir():
            print(f"erro: a pasta de extraídos {extraidos_dir} não existe", file=sys.stderr)
            return 2
        lugar = lugar_proibido_para_extraidos(h, extraidos_dir)
        if lugar:
            print(f"RECUSADO: a pasta de extraídos está dentro de {lugar}; monte-os fora da configuração do Koine "
                  "e das pastas-referências.", file=sys.stderr)
            return 5
        if extraidos_dir.name == "agentes" or "agentes" in extraidos_dir.parts[-1:]:
            print("RECUSADO: a pasta de extraídos não pode se chamar agentes.", file=sys.stderr)
            return 5
        rx = re.compile(r"^transferencia-" + re.escape(origem) + r"-(" + "|".join(CLASSES) + r")(-[a-z0-9][a-z0-9-]*)?\.md$")
        for n in sorted(os.listdir(extraidos_dir)):
            if not rx.match(n):
                print(f"RECUSADO: o extraído {n} não segue o nome transferencia-{origem}-<classe>[-assunto].md "
                      f"(classes: {', '.join(CLASSES)}).", file=sys.stderr)
                return 5
            extraidos.append(n)
    roteiro = Path(dec.get("roteiro", "")) if dec.get("roteiro") else None
    if not roteiro or not roteiro.is_file() or not lido(roteiro).strip():
        print("erro: falta o roteiro (campo roteiro das decisões) ou ele está vazio", file=sys.stderr)
        return 2

    # arquivos candidatos
    candidatos = []   # (rel no pacote, abs, classe, item)
    for p in inv["projetos"]:
        regulares, _ = arvore(p["pasta"])
        for rel, ab in regulares:
            candidatos.append((f"projetos/{p['nome']}/{rel}", ab, "pasta", p["nome"], rel))
    for rotulo, ref in (dec.get("referencias") or {}).items():
        pasta_ref = next((r for r in inv["referencias"] if r["escopo"] == rotulo), None)
        if not pasta_ref:
            print(f"erro: o escopo {rotulo} não tem pasta-referências entre os projetos", file=sys.stderr)
            return 2
        for rel in ref:
            ab = os.path.join(pasta_ref["pasta"], rel)
            if not os.path.isfile(ab) or _e_link(ab) or not os.path.realpath(ab).startswith(os.path.realpath(pasta_ref["pasta"]) + os.sep):
                print(f"erro: a referência {rel} não é um arquivo regular da pasta-referências", file=sys.stderr)
                return 2
            candidatos.append((f"referencias/{rotulo}/{rel}", ab, "referencia", "referencias:" + rotulo, rel))
    for n in extraidos:
        candidatos.append((f"extraidos/{n}", str(extraidos_dir / n), "extraido", "extraidos", n))
    candidatos.append(("ROTEIRO.md", str(roteiro), "roteiro", "roteiro", "ROTEIRO.md"))
    skills_decididas = dec.get("skills", {})
    por_nome = {s["nome"]: s for s in inv["skills"]}
    for nome, d in skills_decididas.items():
        if re.match(r"^kn-\d{2}-", nome):
            print(f"RECUSADO: {nome} é do catálogo do produto (kn-*); cada máquina instala as suas.", file=sys.stderr)
            return 2
        if d != "vai":
            continue
        if nome not in por_nome:
            print(f"erro: a skill {nome} não existe entre as candidatas", file=sys.stderr)
            return 2
        reg, _ = arvore(por_nome[nome]["pasta"])
        for rel, ab in reg:
            candidatos.append((f"skills/{nome}/{rel}", ab, "skill", f"skill:{nome}", rel))

    # varredura dos candidatos e decisões
    faltam, excluidos, substituidos, registro = [], set(), {}, {}
    for rel_pacote, ab, classe, item, rel in candidatos:
        base = os.path.basename(ab)
        if base in NUNCA_VAI:
            print(f"RECUSADO: {item}/{rel} nunca vai num pacote (identidade ou login).", file=sys.stderr)
            return 4
        for regra, tipo, linha in varrer_arquivo(ab):
            a = achado(item, rel, "arquivo", regra, tipo, linha, True)
            d = decididas.get(a["id"])
            if d is None:
                faltam.append(a)
            elif d == "fica":
                excluidos.add(rel_pacote)
            elif d == "vai":
                registro.setdefault(rel_pacote, []).append({"achado": a["id"], "regra": regra, "decisao": "vai"})
            elif d.startswith("anonimizado="):
                alvo = d.split("=", 1)[1]
                if not os.path.isfile(alvo):
                    print(f"erro: o arquivo anonimizado {alvo} não existe", file=sys.stderr)
                    return 2
                restos = [r for r, t, _ in varrer_arquivo(alvo) if t != "nao-varrido"]
                if restos:
                    print(f"RECUSADO: o arquivo anonimizado de {rel} ainda aciona {', '.join(sorted(set(restos)))}.",
                          file=sys.stderr)
                    return 4
                substituidos[rel_pacote] = alvo
                registro.setdefault(rel_pacote, []).append({"achado": a["id"], "regra": regra, "decisao": "anonimizado"})
            else:
                print(f"erro: decisão desconhecida para {a['id']}: {d!r} (use vai, fica ou anonimizado=ARQUIVO)", file=sys.stderr)
                return 2
    if "ROTEIRO.md" in excluidos:
        print("erro: o roteiro não pode ficar de fora do pacote; tire o dado dele", file=sys.stderr)
        return 2
    if faltam:
        for a in faltam:
            print(f"SEM DECISÃO: [{a['id']}] {a['tipo']}/{a['regra']} em {a['item']}:{a['arquivo']}", file=sys.stderr)
        return 4

    destino.mkdir(parents=True, exist_ok=True)
    nome_zip = f"pacote-{origem}-{datetime.date.today():%Y%m%d}.zip"
    entradas = []
    zpath = destino / nome_zip
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for rel_pacote, ab, classe, item, rel in sorted(candidatos):
            if rel_pacote in excluidos:
                continue
            fonte = substituidos.get(rel_pacote, ab)
            if rel_pacote == "ROTEIRO.md":
                continue
            z.write(fonte, rel_pacote)
            entradas.append({"caminho": rel_pacote, "classe": classe, "item": item, "sha256": sha(fonte),
                             "tamanho": os.path.getsize(fonte), "decisoes": registro.get(rel_pacote, [])})
        fonte_roteiro = substituidos.get("ROTEIRO.md", str(roteiro))
        z.write(fonte_roteiro, "ROTEIRO.md")
        entradas.append({"caminho": "ROTEIRO.md", "classe": "roteiro", "item": "roteiro", "sha256": sha(fonte_roteiro),
                         "tamanho": os.path.getsize(fonte_roteiro), "decisoes": registro.get("ROTEIRO.md", [])})
        manifesto = {
            "gerado-por": MARCA, "origem": origem, "data": f"{datetime.date.today():%Y-%m-%d}",
            "versao-minima": VERSAO_MINIMA, "home-da-origem": str(h),
            "projetos": [{"nome": p["nome"], "escopo": p["escopo"], "dominios": p["dominios"], "agente": p["agente"]}
                         for p in inv["projetos"]],
            "classes": inv["classes"],
            "referencias-disponiveis": [{"escopo": r["escopo"], "arquivos": r["arquivos"]} for r in inv["referencias"]],
            "memoria": "nenhuma (migrada antes de montar)",
            "arquivos": entradas,
            "fora": inv["fora"],
            "achados-que-ficaram-de-fora": [a for a in inv["achados"] if not a["exige-decisao"]],
            "rotinas-nao-transferidas": inv["rotinas"],
            "skills": [n for n, d in skills_decididas.items() if d == "vai"],
            "skills-nao-levadas": [s["nome"] for s in inv["skills"] if skills_decididas.get(s["nome"]) != "vai"],
            "nao-transferido": NAO_TRANSFERIDO,
        }
        z.writestr("MANIFESTO.json", json.dumps(manifesto, indent=2, ensure_ascii=False))
    with tempfile.TemporaryDirectory(prefix="koine-transf-") as tmp:
        with zipfile.ZipFile(zpath) as z:
            z.extractall(tmp)
        problemas = conferir_pasta(Path(tmp), None, avisar=False)
    if problemas:
        for p in problemas:
            print(f"ERRO: o pacote recém-montado não confere: {p}", file=sys.stderr)
        return 6
    print(f"Pacote: {zpath}")
    mostrar_manifesto(manifesto)
    return 0


def mostrar_manifesto(m):
    """O que a dona lê antes do envio: o que vai, o que ficou de fora e por quê, e o que nunca vai."""
    print(f"\nManifesto (origem {m['origem']}, versão mínima do Koine {m['versao-minima']}):")
    print("Vai no pacote:")
    for e in m["arquivos"]:
        dec = ", ".join(f"{d['regra']}={d['decisao']}" for d in e["decisoes"])
        print(f"  [{e['classe']}] {e['caminho']}" + (f"  (decisão da dona: {dec})" if dec else ""))
    print("Ficou de fora:")
    for f in m["fora"]:
        print(f"  {f['motivo']}: {f['item']}/{f['arquivo']}")
    if not m["fora"]:
        print("  (nada)")
    print("Rotinas que continuam na origem:")
    for r in m["rotinas-nao-transferidas"]:
        print(f"  {r['fonte']}: {r['onde']}")
    if not m["rotinas-nao-transferidas"]:
        print("  (nenhuma achada)")
    print("Nunca vai:")
    for n in m["nao-transferido"]:
        print(f"  {n}")


def _versao(v):
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3])


def conferir_pasta(pasta, versao_koine, avisar=True):
    """Lista de problemas (vazia = confere): arquivo corrompido, faltando, a mais, manifesto ilegível ou versão menor."""
    mf = pasta / "MANIFESTO.json"
    try:
        manifesto = json.loads(mf.read_text(encoding="utf-8"))
        listados = {e["caminho"]: e["sha256"] for e in manifesto["arquivos"]}
        outro = manifesto["gerado-por"] != MARCA
    except (OSError, ValueError, KeyError, TypeError):
        return ["MANIFESTO.json ausente, ilegível ou de outro programa"]
    if outro:
        return ["MANIFESTO.json ausente, ilegível ou de outro programa"]
    problemas = []
    for caminho, esperado in sorted(listados.items()):
        p = pasta / caminho
        if not p.is_file():
            problemas.append(f"faltando: {caminho}")
        elif sha(p) != esperado:
            problemas.append(f"corrompido (o hash não bate): {caminho}")
    reais = set()
    for raiz, _, nomes in os.walk(pasta):
        for n in nomes:
            reais.add(os.path.relpath(os.path.join(raiz, n), pasta).replace(os.sep, "/"))
    for extra in sorted(reais - set(listados) - {"MANIFESTO.json"}):
        problemas.append(f"a mais (não está no manifesto): {extra}")
    minima = manifesto.get("versao-minima", VERSAO_MINIMA)
    if not versao_koine:
        if avisar:
            print(f"AVISO: a versão do Koine não foi conferida (passe --versao-koine; a mínima é {minima}).",
                  file=sys.stderr)
    elif _versao(versao_koine) < _versao(minima):
        problemas.append(f"versão do Koine {versao_koine} é menor que a mínima {minima}: atualize antes")
    return problemas


def receber(h, pacote, pasta, versao_koine):
    pasta = Path(pasta)
    if pasta.exists() and any(pasta.iterdir()):
        print(f"erro: {pasta} não está vazia", file=sys.stderr)
        return 2
    lugar = lugar_proibido_para_extraidos(h, pasta)
    if lugar:
        print(f"RECUSADO: a pasta de recebimento está dentro de {lugar}; use um lugar fora da configuração do Koine "
              "e das pastas-referências.", file=sys.stderr)
        return 7
    if pasta.name == "agentes":
        print("RECUSADO: a pasta de recebimento não pode se chamar agentes.", file=sys.stderr)
        return 7
    try:
        z = zipfile.ZipFile(pacote)
    except (OSError, zipfile.BadZipFile):
        print("erro: o pacote não abre como zip", file=sys.stderr)
        return 2
    with z:
        raiz = os.path.realpath(pasta)
        for nome in z.namelist():
            alvo = os.path.realpath(os.path.join(raiz, nome))
            if os.path.isabs(nome) or ".." in Path(nome).parts or not (alvo == raiz or alvo.startswith(raiz + os.sep)):
                print(f"RECUSADO: o pacote tem um caminho que sai da pasta ({nome}).", file=sys.stderr)
                return 6
        pasta.mkdir(parents=True, exist_ok=True)
        z.extractall(pasta)
    return cmd_conferir_pasta(pasta, versao_koine)


def cmd_conferir_pasta(pasta, versao_koine):
    problemas = conferir_pasta(Path(pasta), versao_koine)
    for p in problemas:
        print(f"NÃO CONFERE: {p}", file=sys.stderr)
    if problemas:
        return 6
    print(f"Confere: {pasta}")
    return 0


def colisoes(h, pasta, projetos_base, depois=False):
    pasta = Path(pasta)
    try:
        manifesto = json.loads((pasta / "MANIFESTO.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        print("erro: sem MANIFESTO.json legível; rode conferir primeiro", file=sys.stderr)
        return 2
    config = pasta_config(h)
    origem = manifesto.get("origem", "")
    apontamentos = []

    def ap(tipo, texto):
        apontamentos.append((tipo, texto))

    for p in manifesto.get("projetos", []):
        p = dict(p)
        if depois and projetos_base and (Path(projetos_base) / p["nome"] / "CONTEXTO.md").is_file():
            # depois de tratar: vale o que ficou no CONTEXTO.md da pasta criada (escopo, domínios e agente do dono)
            fm = frontmatter(lido(Path(projetos_base) / p["nome"] / "CONTEXTO.md"))
            p["escopo"] = fm.get("escopo", "")
            p["dominios"] = fm.get("dominios", []) if isinstance(fm.get("dominios", []), list) else []
            p["agente"] = fm.get("agente", "")
        esc = config / "escopos" / f"{p['escopo']}.md"
        extra = pasta / "extraidos" / f"transferencia-{origem}-escopo-{p['escopo']}.md"
        if not esc.is_file():
            ap("escopo-ausente", f"{p['nome']}: o escopo {p['escopo']} não existe no destino; crie a partir de {extra.name if extra.is_file() else 'o roteiro'}")
        elif extra.is_file() and not depois:
            atual = frontmatter(lido(esc)).get("pasta-referencias", "")
            vindo = frontmatter(lido(extra)).get("pasta-referencias", "")
            if atual and vindo and atual != vindo:
                ap("escopo-homonimo-outra-referencia",
                   f"{p['nome']}: o escopo {p['escopo']} já existe no destino com outra pasta-referências ({atual} contra {vindo})")
        for d in p.get("dominios", []):
            if not (config / "dominios" / f"{d}.md").is_file():
                ap("dominio-ausente", f"{p['nome']}: o domínio {d} não existe no destino")
        if p.get("agente") and not (config / "agentes" / f"{p['agente']}.md").is_file() and p["agente"] != "hermes":
            ap("agente-ausente", f"{p['nome']}: o agente {p['agente']} não existe no destino (pelo Paseo a sessão abriria com o Hermes, sem erro)")
        if projetos_base and not depois and (Path(projetos_base) / p["nome"]).exists():
            ap("pasta-ja-existe", f"{p['nome']}: já existe uma pasta com esse nome em {projetos_base}")
    for s in manifesto.get("skills", []):
        existentes = [] if depois else [str(b / s) for b in [config / "habilidades"] + [h / rel for rel in SKILLS.values()] if (b / s).exists()]
        if existentes:
            ap("skill-homonima", f"a skill {s} já existe no destino ({existentes[0]}); decida com o dono, não sobrescreva")
    origem_home = manifesto.get("home-da-origem", "")
    for e in manifesto.get("arquivos", []):
        if not e["caminho"].endswith(".md") or e["classe"] not in ("pasta", "extraido", "skill", "referencia"):
            continue
        rotulo = e["caminho"]
        texto = lido(pasta / rotulo)
        if depois and projetos_base and rotulo.startswith("projetos/") and rotulo.endswith("/CONTEXTO.md"):
            criado = Path(projetos_base) / rotulo[len("projetos/"):]
            if criado.is_file():
                texto = lido(criado)          # depois de tratar: o arquivo que ficou no destino, não o do pacote
        for n, linha in enumerate(texto.splitlines(), 1):
            if origem_home and origem_home in linha:
                ap("caminho-da-origem", f"{e['caminho']}:{n}")
            if e["caminho"].endswith("/CONTEXTO.md") and re.search(r"(?i)\b(token|senha|password|credencial|conta|login)\b", linha):
                ap("conta-ou-credencial-citada", f"{e['caminho']}:{n}")
            if e["caminho"].endswith("/CONTEXTO.md") and re.search(r"(?i)\b(cron|agendad|schedule|launchd|agendador)", linha):
                ap("agendamento-citado", f"{e['caminho']}:{n}")
    for tipo, texto in apontamentos:
        print(f"{tipo}: {texto}")
    if not apontamentos:
        print("Nenhuma colisão nem item a tratar.")
    return 1 if apontamentos else 0


def acrescimo(antes, depois):
    """Confere que `depois` só ACRESCENTA linhas a `antes`: nada apagado, nada trocado, a primeira linha igual."""
    a = lido(antes).splitlines(keepends=True)
    d = lido(depois).splitlines(keepends=True)
    problemas = []
    if a and (not d or a[0] != d[0]):
        problemas.append("a primeira linha mudou (a ficha do arquivo pode ter sido levada)")
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, d, autojunk=False).get_opcodes():
        if tag in ("delete", "replace"):
            problemas.append(f"linhas {i1 + 1}-{i2} do original foram apagadas ou trocadas")
    for p in problemas:
        print(f"NÃO É SÓ ACRÉSCIMO: {p}", file=sys.stderr)
    if problemas:
        return 6
    print("Só acréscimo: o conteúdo anterior está intacto.")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="koine_transferencia.py")
    sub = p.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("inventariar"); i.add_argument("pastas", nargs="+"); i.add_argument("--json")
    m = sub.add_parser("montar"); m.add_argument("destino"); m.add_argument("--origem", required=True)
    m.add_argument("--decisoes", required=True); m.add_argument("pastas", nargs="+")
    r = sub.add_parser("receber"); r.add_argument("pacote"); r.add_argument("pasta"); r.add_argument("--versao-koine")
    c = sub.add_parser("conferir"); c.add_argument("pasta"); c.add_argument("--versao-koine")
    o = sub.add_parser("colisoes"); o.add_argument("pasta"); o.add_argument("--projetos"); o.add_argument("--depois", action="store_true")
    a = sub.add_parser("acrescimo"); a.add_argument("antes"); a.add_argument("depois")
    args = p.parse_args(argv)
    h = casa()
    if args.cmd == "inventariar":
        return cmd_inventariar(args)
    if args.cmd == "montar":
        return montar(h, args.destino, args.origem, args.decisoes, args.pastas)
    if args.cmd == "receber":
        return receber(h, args.pacote, args.pasta, args.versao_koine)
    if args.cmd == "conferir":
        return cmd_conferir_pasta(args.pasta, args.versao_koine)
    if args.cmd == "colisoes":
        return colisoes(h, args.pasta, args.projetos, args.depois)
    return acrescimo(args.antes, args.depois)


if __name__ == "__main__":
    sys.exit(main())
