---
id: 202612162015
projeto: koine
tipo: guia
status: rascunho
escopo: repo:koine
plataforma: "*"
descricao: "Guia para quem usa Koine — o que guardar do Koine, do Paseo e das skills, de quanto em quanto tempo, e como restaurar e provar que restaurou"
dominios: [tecnologia]
tags: [guia, backup, koine]
---

# Fazer o backup do Koine

Este guia mostra o que perder se a máquina morrer, o que guardar, onde guardar, de quanto em quanto tempo, e como provar que o backup restaura. Serve a quem usa o Koine e o Paseo e quer proteger os agentes e o que eles aprenderam.

O guia traz um script de Python, na seção 4. Ele **não é um comando do Koine**: você o salva num arquivo e o roda. Só precisa do Python que o Koine já usa. Não cobre o modo skills, para quem não pode rodar Python.

## 1. Antes de começar: a memória da ferramenta

O Claude Code guarda uma memória própria por projeto, fora do que o Koine conhece. Ela **não entra neste backup e não se restaura**. Se existir, leve o que importa para os arquivos do Koine **antes** do primeiro backup.

Confira com `koine validar <pasta-do-projeto>`: a seção "Memória da ferramenta" lista o que existe. Se ela não aparece, não há memória a levar. Essa seção chega na versão 0.21.0 do Koine; em versão anterior, olhe à mão a pasta `memory` dentro de `projects` no diretório do Claude Code. Havendo memória, siga o guia [Corrigir uma instalação que usa a memória da ferramenta](corrigir-instalacao-com-memoria-da-ferramenta.md).

## 2. O que se perde sem backup

Três classes. **Entra** é o que só existe aqui e você escreveu ou configurou. **Regenera** é o que um comando ou o próprio programa refaz. **Fica de fora** é o que não vale levar, e o motivo vem junto.

| Item | Classe | Por quê |
|---|---|---|
| Pasta de configuração do Koine: arquivo do usuário, `escopos`, `dominios`, `agentes`, `ambiente`, `aliases.json`, skills de usuário | entra | é o que você escreveu |
| Pastas de skills de cada cliente de IA (tabela abaixo), **seguindo os links** | entra | a skill que você criou pode existir só ali, e o Koine reinstala só as dele (`kn-*`) |
| No cliente Claude Code: `settings.json`, `CLAUDE.md`, `agents`, `commands`, `hooks` e o arquivo `.claude.json` | entra | configuração e instruções suas |
| Paseo: `config.json`, `daemon-keypair.json`, `server-id`, `local-credential`, `cli-client-id` | entra | identidade e configuração; perdê-las obriga a parear de novo todos os aparelhos, sem mensagem de erro |
| Paseo: `agents`, `schedules`, `projects`, `paseo-attachments`, `uploads`, `creations`, `agent-requests`, `plugin-settings` | entra | registro dos seus agentes, agendamentos e anexos |
| Paseo: o banco `paseo.db` | entra, por cópia consistente | o banco tem um log de escrita ativo; copiar só o arquivo perde dado (seção 5) |
| `CONTEXTO.md` de cada pasta de trabalho, a pasta-referências de cada escopo e o diário da sessão | entra, **se você não os salva por outro caminho** | ficam fora da pasta do Koine. O `medir` lista as pastas-referências dos seus escopos e as pastas de trabalho que você registrou como apelido; o diário você localiza (fica na pasta de trabalho do seu agente). Leve-os com `--tambem` (seção 3) |
| Dados do Koine (o vault) | regenera | o `koine instalar` repõe |
| Cache do Koine | regenera em parte | guarda a foto da ficha de cada pasta e os backups das skills trocadas numa atualização, que não se refazem sozinhos; nasce vazio numa instalação nova |
| Paseo: `cache`, `runtime`, `terminal-worker`, modelos de voz | regenera | o Paseo recria |
| Paseo e Claude Code: `plugins` | fica de fora | cada plugin se reinstala. Guarde só a lista: `plugins/sources.json` no Paseo e `plugins/known_marketplaces.json` no Claude Code, com `--tambem` (seção 4) |
| Claude Code: `.credentials.json` | fica de fora | é a credencial do seu login; levá-la poria um segredo a mais no backup, e entrar de novo resolve |
| Claude Code: `projects` (transcrições e memória) | fica de fora | volume (da ordem de gigabytes), dado sensível, e o que importa já vai para os seus arquivos. Para levá-las mesmo assim: `--tambem` |
| Claude Code: histórico, sessões, `file-history`, `telemetry`, `debug`, `cache`, `backups` | fica de fora | estado de sessão e da máquina |
| Logs do Paseo, `paseo.pid` e as cópias antigas `config.json.bak-*` | fica de fora | volume e estado de processo |

**Pastas de skills de cada cliente.** O script leva as que existirem:

| Cliente | Linux e macOS | Windows |
|---|---|---|
| Claude Code | `.claude/skills` | `.claude\skills` |
| Antigravity | `.gemini/antigravity-cli/skills` | `.gemini\antigravity-cli\skills` |
| Copilot | `.copilot/skills` | `.copilot\skills` |
| OpenCode | `.config/opencode/skills` | `.config\opencode\skills` |
| Codex (pasta compartilhada) | `.agents/skills` | `.agents\skills` |

As variáveis `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `XDG_CACHE_HOME` e `PASEO_HOME`, quando definidas, **mudam** a pasta do Koine e a do Paseo. O script as respeita. A variável `CLAUDE_CONFIG_DIR` não é tratada: se você a usa, passe a pasta com `--tambem`.

## 3. Meça a sua máquina

Primeiro veja o que você tem e quanto pesa. Salve o script da seção 4 como `koine_backup.py` numa pasta sua e rode, de dentro dessa pasta:

```bash
python3 koine_backup.py medir
```

No Windows, use `py koine_backup.py medir`. O comando só lê. Mostra cada pasta com o tamanho. Marca o que é link e para onde aponta, e avisa de link quebrado. Diz **qual pasta do Paseo** está usando. Lista também as pastas-referências que os seus escopos declaram e as pastas de trabalho que você registrou como apelido. Essas ficam fora da pasta do Koine. Se você não as guarda de outro jeito, passe cada uma com `--tambem`.

## 4. O script

Salve como `koine_backup.py`. Os comandos são:

- `medir`: o que você tem.
- `montar DESTINO [--tambem PASTA]`: monta uma cópia numa pasta nova e vazia. `--tambem` pode repetir.
- `rotina REMOTO [--dias 30] [--tambem PASTA] [--sem-cifra]`: monta numa pasta temporária, envia e limpa. É o que se agenda.
- `enviar PASTA REMOTO [--dias 30] [--sem-cifra]`: envia uma cópia já montada e apaga as versões com mais de 30 dias.
- `restaurar PASTA [--home PASTA]`: devolve a cópia para o lugar. Sem `--home`, é o seu HOME.
- `bak [--apagar]`: limpa as cópias `.bak` do arquivo do usuário.

```python
#!/usr/bin/env python3
"""Backup do Koine, do Paseo e das skills dos clientes de IA. Só biblioteca padrão.

Uso:
  python3 koine_backup.py medir
  python3 koine_backup.py montar DESTINO [--tambem PASTA ...]
  python3 koine_backup.py enviar PASTA_MONTADA REMOTO [--dias 30] [--sem-cifra]
  python3 koine_backup.py rotina REMOTO [--dias 30] [--tambem PASTA ...] [--sem-cifra]
  python3 koine_backup.py restaurar PASTA_MONTADA [--home PASTA]
  python3 koine_backup.py bak [--apagar]
"""
import argparse
import datetime
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

SKILLS = {
    "claude": ".claude/skills",
    "agy": ".gemini/antigravity-cli/skills",
    "copilot": ".copilot/skills",
    "opencode": ".config/opencode/skills",
    "codex": ".agents/skills",
}
CLAUDE = [".claude.json", ".claude/settings.json", ".claude/CLAUDE.md",
          ".claude/agents", ".claude/commands", ".claude/hooks"]
PASEO_ENTRA = ["config.json", "daemon-keypair.json", "server-id", "local-credential",
               "cli-client-id", "agents", "schedules", "projects", "paseo-attachments",
               "uploads", "creations", "agent-requests", "plugin-settings"]
BANCO = "paseo.db"
MARCA = "koine_backup"
RCLONE = os.environ.get("KOINE_BACKUP_RCLONE") or "rclone"


def raizes(home, ambiente=True):
    """Pastas do Koine, do Paseo e das skills. `ambiente=False` ignora XDG e PASEO_HOME."""
    def xdg(variavel, *padrao):
        base = os.environ.get(variavel) if ambiente else None
        return (Path(base) if base else home.joinpath(*padrao)) / "koine"
    paseo = (os.environ.get("PASEO_HOME") if ambiente else None) or home / ".paseo"
    return {
        "config": xdg("XDG_CONFIG_HOME", ".config"),
        "dados": xdg("XDG_DATA_HOME", ".local", "share"),
        "cache": xdg("XDG_CACHE_HOME", ".cache"),
        "paseo": Path(paseo),
        "skills": {c: home.joinpath(*rel.split("/")) for c, rel in SKILLS.items()},
    }


def tamanho(caminho):
    caminho = str(caminho)
    if os.path.isfile(caminho):
        return os.path.getsize(caminho)
    total, vistos = 0, set()
    for raiz, dirs, arquivos in os.walk(caminho, followlinks=True):
        real = os.path.realpath(raiz)
        if real in vistos:
            dirs[:] = []
            continue
        vistos.add(real)
        for a in arquivos:
            try:
                total += os.path.getsize(os.path.join(raiz, a))
            except OSError:
                pass
    return total


def humano(n):
    for unidade in ("B", "KB", "MB", "GB"):
        if n < 1024 or unidade == "GB":
            return f"{n:.0f} {unidade}" if unidade == "B" else f"{n:.1f} {unidade}"
        n /= 1024


def listar(rotulo, pasta):
    print(f"\n{rotulo}: {pasta}")
    if not pasta.is_dir():
        print("  (não existe)")
        return
    for item in sorted(pasta.iterdir(), key=lambda p: p.name):
        marca = ""
        if item.is_symlink():
            marca = f"  -> {os.readlink(item)}" + ("" if item.exists() else "  (QUEBRADO)")
        print(f"  {humano(tamanho(item)):>10}  {item.name}{marca}")


def _resolve(tagged, home):
    if tagged.startswith("home:"):
        return str(home / tagged[len("home:"):])
    if tagged.startswith("abs:"):
        return tagged[len("abs:"):]
    return tagged


def declaradas(config, home):
    """Pastas que os escopos e os apelidos declaram: ficam fora da pasta do Koine."""
    achados = []
    escopos = config / "escopos"
    if escopos.is_dir():
        for md in sorted(escopos.glob("*.md")):
            texto = md.read_text(encoding="utf-8", errors="replace")
            m = re.search(r"^pasta-referencias:\s*(.+?)\s*$", texto, re.M)
            if m:
                achados.append(("pasta-referências", md.stem, _resolve(m.group(1).strip("'\""), home)))
    apelidos = config / "aliases.json"
    if apelidos.is_file():
        dados = json.loads(apelidos.read_text(encoding="utf-8"))
        for nome, e in dados.get("pastas", {}).items():
            base = str(home / e["path"]) if e.get("from") == "home" else e["path"]
            achados.append(("pasta de trabalho", nome, base))
    return achados


def medir(home):
    r = raizes(home)
    listar("Configuração do Koine", r["config"])
    listar("Dados do Koine (reinstala sozinho)", r["dados"])
    listar("Cache do Koine", r["cache"])
    for cliente, pasta in r["skills"].items():
        listar(f"Skills do cliente {cliente}", pasta)
    listar("Pasta do cliente Claude Code", home / ".claude")
    for rel in CLAUDE:
        arq = home.joinpath(*rel.split("/"))
        print(f"\nItem {arq}: " + (humano(tamanho(arq)) if arq.exists() else "(não existe)"))
    listar("Paseo", r["paseo"])
    print("\nPastas que o Koine declara e que ficam fora da pasta dele:")
    achados = declaradas(r["config"], home)
    for tipo, nome, caminho in achados:
        print(f"  {tipo}  {nome}  {caminho}")
    if not achados:
        print("  (nenhuma)")
    return 0


def copiar_banco(origem, destino):
    """Cópia consistente do banco do Paseo, mesmo com ele em uso (inclui o log de escrita)."""
    fonte = sqlite3.connect(origem.resolve().as_uri() + "?mode=ro", uri=True)
    alvo = sqlite3.connect(str(destino))
    try:
        fonte.backup(alvo)
    finally:
        alvo.close()
        fonte.close()


def montar(home, destino, tambem):
    destino = Path(destino)
    if destino.exists() and any(destino.iterdir()):
        print(f"erro: {destino} não está vazia", file=sys.stderr)
        return 2
    r = raizes(home)
    print(f"Paseo usado: {r['paseo']}")
    for nome, pasta in (("Paseo", r["paseo"]), ("configuração do Koine", r["config"])):
        if not pasta.is_dir():
            print(f"AVISO: a pasta da {nome} não existe: {pasta}. Se você a mudou por variável de ambiente, "
                  "a rotina agendada precisa da mesma variável.", file=sys.stderr)
    copiados = []
    extras = {}

    def copia(origem, alvo):
        if not origem.exists():
            return
        if origem.is_dir():
            shutil.copytree(origem, alvo, ignore_dangling_symlinks=True)
        else:
            alvo.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(origem, alvo)
        copiados.append(str(alvo.relative_to(destino)))

    copia(r["config"], destino / "koine" / "config")
    for cliente, pasta in r["skills"].items():
        copia(pasta, destino / "skills" / cliente)
    for rel in CLAUDE:
        copia(home.joinpath(*rel.split("/")), destino / "claude" / Path(rel).name)
    for nome in PASEO_ENTRA:
        copia(r["paseo"] / nome, destino / "paseo" / nome)
    if (r["paseo"] / BANCO).is_file():
        (destino / "paseo").mkdir(parents=True, exist_ok=True)
        copiar_banco(r["paseo"] / BANCO, destino / "paseo" / BANCO)
        copiados.append(f"paseo/{BANCO}")
    for i, pasta in enumerate(tambem or []):
        alvo = destino / "extras" / f"{i + 1}-{Path(pasta).name}"
        copia(Path(pasta), alvo)
        extras[str(alvo.relative_to(destino))] = str(Path(pasta).resolve())
    destino.mkdir(parents=True, exist_ok=True)
    (destino / "MANIFESTO.json").write_text(
        json.dumps({"gerado-por": MARCA, "criado": datetime.datetime.now().isoformat(timespec="seconds"),
                    "itens": copiados, "extras": extras}, indent=2), encoding="utf-8")
    print(f"montado em {destino}: {len(copiados)} itens")
    return 0


def _rclone(args, captura=False, tolerar=False):
    try:
        r = subprocess.run([RCLONE, *args], capture_output=captura, text=True,
                           encoding="utf-8", errors="replace", timeout=3600)
    except FileNotFoundError:
        print("erro: não achei o rclone. Informe o caminho completo na variável KOINE_BACKUP_RCLONE "
              "(o agendador do sistema usa um PATH mínimo e não enxerga o que está no seu).", file=sys.stderr)
        raise SystemExit(127)
    except OSError as e:
        print(f"erro: o sistema não deixou executar o rclone ({e}). Se a empresa bloqueia o programa, "
              "use a cópia local do guia (montar numa pasta de disco externo cifrado).", file=sys.stderr)
        raise SystemExit(126)
    if r.returncode != 0:
        if tolerar:
            return None
        print(f"erro: rclone {args[0]} saiu com {r.returncode}", file=sys.stderr)
        raise SystemExit(r.returncode)
    return r.stdout if captura else ""


def _juntar(remoto, nome):
    return remoto + nome if remoto.endswith(("/", ":")) else f"{remoto}/{nome}"


def data_do_nome(nome):
    """Só pasta com nome AAAA-MM-DD é candidata à retenção; qualquer outra fica."""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", nome):
        return None
    try:
        return datetime.date.fromisoformat(nome)
    except ValueError:
        return None


def _e_de_cifra(remoto):
    """True se o remoto é uma camada de cifra do rclone (tipo crypt)."""
    if ":" not in remoto:
        return False
    nome = remoto.split(":", 1)[0]
    for linha in _rclone(["listremotes", "--long"], captura=True).splitlines():
        n, _, tipo = linha.partition(":")
        if n.strip() == nome:
            return tipo.strip() == "crypt"
    return False


def enviar(pasta, remoto, dias, hoje, sem_cifra=False):
    """Envia a pasta montada para REMOTO/AAAA-MM-DD e apaga as pastas datadas mais velhas
    que `dias`, pelo NOME da pasta (a data de modificação dos arquivos não conta) e só se
    a pasta é uma versão deste script (o manifesto dela tem a nossa marca)."""
    if not sem_cifra and not _e_de_cifra(remoto):
        print(f"erro: {remoto} não é uma camada de cifra do rclone (tipo crypt): a configuração e a identidade "
              "iriam em claro. Crie a camada de cifra do guia, ou use --sem-cifra se é isso mesmo que você quer.",
              file=sys.stderr)
        return 5
    _rclone(["copy", str(pasta), _juntar(remoto, hoje.isoformat())])
    for linha in _rclone(["lsf", "--dirs-only", remoto], captura=True).splitlines():
        nome = linha.strip().rstrip("/")
        dia = data_do_nome(nome)
        if dia and (hoje - dia).days > dias:
            manifesto = _rclone(["cat", _juntar(_juntar(remoto, nome), "MANIFESTO.json")], captura=True, tolerar=True)
            try:
                nosso = json.loads(manifesto or "")["gerado-por"] == MARCA
            except (ValueError, KeyError, TypeError):
                nosso = False
            if not nosso:
                print(f"mantida {nome}: o manifesto não é deste script, então não é uma versão dele")
                continue
            _rclone(["purge", _juntar(remoto, nome)])
            print(f"apagada a versão {nome}")
    print(f"enviado: {_juntar(remoto, hoje.isoformat())}")
    return 0


def rotina(home, remoto, dias, tambem, sem_cifra=False):
    """Monta numa pasta temporária, envia e apaga a pasta temporária. É o que se agenda."""
    with tempfile.TemporaryDirectory(prefix="koine-backup-") as tmp:
        pasta = Path(tmp) / "montado"
        codigo = montar(home, pasta, tambem)
        if codigo != 0:
            return codigo
        return enviar(pasta, remoto, dias, datetime.date.today(), sem_cifra)


def _paseo_rodando(paseo):
    pidfile = paseo / "paseo.pid"
    if not pidfile.is_file():
        return False
    try:
        pid = int(json.loads(pidfile.read_text(encoding="utf-8"))["pid"])
    except (ValueError, KeyError, OSError):
        return False
    if os.name == "nt":  # os.kill(pid, 0) no Windows ENCERRA o processo
        try:
            saida = subprocess.run(["tasklist", "/FI", f"PID eq {pid}"], capture_output=True,
                                   text=True, errors="replace", timeout=30).stdout
        except (OSError, subprocess.SubprocessError):
            return True  # não deu para conferir: na dúvida, trata como rodando
        return str(pid) in saida
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _sob_link(alvo, raiz):
    """True se o alvo ou alguma pasta entre ele e a raiz é link: escrever ali gravaria fora da casa."""
    p = alvo
    while True:
        if os.path.islink(p) or (hasattr(os.path, "isjunction") and os.path.isjunction(p)):
            return True
        if p == raiz or p.parent == p:
            return False
        p = p.parent


def copiar_sem_pisar(origem, destino):
    """Copia o que ainda não existe no destino. Devolve (copiados, existentes, por_link),
    onde `por_link` é a lista dos arquivos que ficaram de fora porque o destino é link."""
    raiz = destino if origem.is_dir() else destino.parent
    if origem.is_file():
        pares = [(origem, destino)]
    else:
        pares = [(Path(raiz_) / a, destino / Path(raiz_).relative_to(origem) / a)
                 for raiz_, _, arquivos in os.walk(origem) for a in arquivos]
    copiados, existentes, por_link = 0, 0, []
    for src, dst in pares:
        if _sob_link(dst.parent, raiz):
            por_link.append(dst)
        elif os.path.lexists(dst):
            existentes += 1
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            copiados += 1
    return copiados, existentes, por_link


def _sha(caminho):
    import hashlib
    return hashlib.sha256(Path(caminho).read_bytes()).hexdigest()


IDENTIDADE = ["daemon-keypair.json", "server-id", "local-credential"]
SIGILOSOS = IDENTIDADE + ["config.json"]


def _paseo_divergente(origem, destino):
    """Arquivos de identidade que já existem no destino e diferem do backup."""
    return [n for n in IDENTIDADE
            if (origem / n).is_file() and os.path.lexists(destino / n)
            and (not (destino / n).is_file() or _sha(origem / n) != _sha(destino / n))]


def restaurar(pasta, home, ambiente):
    pasta = Path(pasta)
    if not (pasta / "MANIFESTO.json").is_file():
        print(f"erro: {pasta} não parece uma pasta montada (sem MANIFESTO.json)", file=sys.stderr)
        return 2
    r = raizes(home, ambiente)
    print(f"Paseo usado: {r['paseo']}")
    if _paseo_rodando(r["paseo"]):
        print("erro: o Paseo está rodando. Feche o aplicativo e o serviço e rode de novo.",
              file=sys.stderr)
        return 3
    divergentes = _paseo_divergente(pasta / "paseo", r["paseo"])
    if divergentes:
        print("erro: o Paseo desta máquina já tem uma identidade diferente da do backup: "
              + ", ".join(divergentes) + ".\nNada foi restaurado. Se é isso mesmo que você quer, "
              "mova a pasta do Paseo para outro nome (não apague) e rode de novo.", file=sys.stderr)
        return 4
    banco_do_destino = r["paseo"] / BANCO
    banco_mantido = (pasta / "paseo" / BANCO).is_file() and banco_do_destino.is_file() \
        and _sha(pasta / "paseo" / BANCO) != _sha(banco_do_destino)
    tarefas = [(pasta / "koine" / "config", r["config"])]
    tarefas += [(pasta / "skills" / c, d) for c, d in r["skills"].items()]
    tarefas += [(pasta / "claude" / Path(rel).name, home.joinpath(*rel.split("/"))) for rel in CLAUDE]
    tarefas += [(pasta / "paseo", r["paseo"])]
    total = existentes = 0
    por_link = []
    for origem, destino in tarefas:
        if origem.exists():
            c, e, l = copiar_sem_pisar(origem, destino)
            total, existentes, por_link = total + c, existentes + e, por_link + l
    if os.name != "nt":  # o rclone devolve 644: chaves e credenciais voltam fechadas
        for alvo in [r["paseo"] / n for n in SIGILOSOS] + [home / ".claude.json"]:
            if alvo.is_file() and not os.path.islink(alvo):
                os.chmod(alvo, 0o600)
    print(f"restaurados {total} arquivos; {existentes} já existiam e foram mantidos")
    if banco_mantido:
        print("mantido o banco do Paseo desta máquina (difere do backup, mesma identidade). "
              "Para trocar pelo do backup, mova a pasta do Paseo para outro nome e rode de novo.")
    try:
        extras = json.loads((pasta / "MANIFESTO.json").read_text(encoding="utf-8")).get("extras", {})
    except ValueError:
        extras = {}
    for dentro, origem in extras.items():
        print(f"extra: {pasta / dentro} veio de {origem}; copie de volta para lá à mão")
    if por_link:
        raizes_link = sorted({str(p.parent) for p in por_link})[:5]
        print(f"AVISO: {len(por_link)} arquivos NÃO foram restaurados porque o destino é link (ex.: "
              + ", ".join(raizes_link) + "). Restaure direto na pasta para onde o link aponta.", file=sys.stderr)
        return 6
    return 0


GRAFIA_BAK = re.compile(r"^(?P<base>.+\.md)\.bak(?P<fim>\.\d+|-.+)?$")


def arquivo_do_usuario(config):
    mds = [f for f in config.iterdir() if f.is_file() and f.suffix == ".md" and f.name.lower() != "ambiente.md"]
    return mds[0] if len(mds) == 1 else None


def bak(home, apagar):
    config = raizes(home)["config"]
    usuario = arquivo_do_usuario(config) if config.is_dir() else None
    if usuario is None:
        print("erro: não achei um único arquivo do usuário na pasta de configuração", file=sys.stderr)
        return 2
    numerados, datados = [], []
    for f in config.iterdir():
        m = GRAFIA_BAK.match(f.name)
        if not (f.is_file() and m and m["base"] == usuario.name):
            continue
        fim = m["fim"] or ""
        if fim.startswith("-"):
            datados.append((fim, f))
        else:
            numerados.append((int(fim[1:]) if fim else 0, f))
    # o Koine reaproveita o nome livre (`.bak` volta a ser a cópia mais nova depois de uma limpeza),
    # então nenhuma régua sozinha identifica a mais nova: só sai a que é velha pelas duas
    ficam = {f for _, f in sorted(numerados, key=lambda t: t[0])[-3:]}
    ficam |= {f for _, f in sorted(datados, key=lambda t: t[0])[-3:]}
    todos = [f for _, f in numerados + datados]
    ficam |= set(sorted(todos, key=lambda f: (f.stat().st_mtime, f.name))[-3:])
    sair = sorted(f for f in todos if f not in ficam)
    if not sair:
        print("nada para apagar (ficam as mais recentes pelo número do final e pela data)")
        return 0
    for f in sair:
        print(("apagando " if apagar else "apagaria ") + str(f))
        if apagar:
            f.unlink()
    if not apagar:
        print("nada foi apagado; rode de novo com --apagar depois de um backup concluído")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="koine_backup.py")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("medir")
    m = sub.add_parser("montar"); m.add_argument("destino"); m.add_argument("--tambem", action="append")
    e = sub.add_parser("enviar"); e.add_argument("pasta"); e.add_argument("remoto")
    e.add_argument("--dias", type=int, default=30); e.add_argument("--hoje", help=argparse.SUPPRESS)
    e.add_argument("--sem-cifra", action="store_true")
    o = sub.add_parser("rotina"); o.add_argument("remoto"); o.add_argument("--dias", type=int, default=30); o.add_argument("--tambem", action="append"); o.add_argument("--sem-cifra", action="store_true")
    t = sub.add_parser("restaurar"); t.add_argument("pasta"); t.add_argument("--home")
    b = sub.add_parser("bak"); b.add_argument("--apagar", action="store_true")
    a = p.parse_args(argv)
    home = Path.home()
    if a.cmd == "medir":
        return medir(home)
    if a.cmd == "montar":
        return montar(home, a.destino, a.tambem)
    if a.cmd == "enviar":
        hoje = datetime.date.fromisoformat(a.hoje) if a.hoje else datetime.date.today()
        return enviar(a.pasta, a.remoto, a.dias, hoje, a.sem_cifra)
    if a.cmd == "rotina":
        return rotina(home, a.remoto, a.dias, a.tambem, a.sem_cifra)
    if a.cmd == "restaurar":
        return restaurar(a.pasta, Path(a.home) if a.home else home, a.home is None)
    return bak(home, a.apagar)


if __name__ == "__main__":
    sys.exit(main())
```

## 5. Os casos que enganam

**A skill que só existe no cliente.** O Koine guarda a skill que você cria na pasta de configuração, mas ela pode existir só na pasta do cliente. Quem salva só a pasta do Koine e reinstala **perde** essas skills: a reinstalação traz só as `kn-*`. O script leva a pasta de skills de cada cliente.

**A skill que é link.** Muita skill é um link para uma pasta que fica em outro lugar. Copiar o link não guarda a skill: o `rclone` avisa que não segue o link e pula, e uma cópia que preserva o link devolve um atalho quebrado. O script copia o **conteúdo**. Na restauração ela volta como pasta de verdade, uma cópia que deixa de acompanhar a fonte.

**O banco do Paseo em uso.** O banco tem um log de escrita (`paseo.db-wal`). Copiar só o arquivo `paseo.db` com o Paseo rodando leva menos linhas do que o banco tem: na prova deste guia, 100 de 150. Copiar a pasta inteira, sem ninguém escrevendo, sai boa. Com escrita durante a cópia pode sair torta, e a sorte decide. O script usa a cópia consistente do próprio SQLite e deixa de fora os três arquivos vivos (`paseo.db`, `-wal` e `-shm`), levando só a cópia pronta.

## 6. Segredo

A configuração do cliente e a do Paseo podem trazer credencial. Todo backup que **sai da máquina** vai cifrado.

O exemplo usa o `rclone` com uma camada de cifra sobre uma pasta **própria** do destino. Crie o destino do jeito do seu provedor (o `rclone config` guia). Para um destino em pasta local (como foi medido), a pasta pode ainda não existir:

```bash
rclone config create destino-local alias remote=/CAMINHO/DA/PASTA
```

Depois, a cifra:

```bash
rclone config create koine-cifrado crypt remote=SEU-DESTINO:koine-backup password=SENHA password2=SAL filename_encryption=standard directory_name_encryption=true --obscure
```

`SEU-DESTINO` é o nome do remoto que você criou (`destino-local`, no exemplo acima). Esta forma foi medida com um destino em pasta local; com o Google Drive como destino ela não foi medida.

**A cifra tem dois segredos: a senha e o sal.** Sem o sal o backup não abre (a resposta é `directory not found`). Guarde os **dois**, em duas cópias, uma delas num cofre de senhas **fora da máquina**.

O que isto **não** cobre:

- A rotina diária guarda a senha na configuração local do `rclone`, então quem tem a sua máquina tem a senha. A cópia fora da máquina serve para restaurar, não para esconder.
- A configuração do `rclone` não entra no backup que ela mesma cifra.
- A rotina monta a cópia numa pasta temporária do sistema (a de `TMPDIR`, no Linux e no macOS), **em claro**, até o envio acabar. Ela mora no mesmo disco onde os originais já estão em claro, e some no fim.
- O script **recusa** enviar para um destino que não seja uma camada de cifra (código 5). Para enviar sem cifra de propósito, use `--sem-cifra`.
- Um remoto cifrado ainda vazio responde `directory not found` no `rclone lsd`. É normal.

## 7. Destino, frequência e rotina

- **Destino:** fora da máquina e **fora de pasta espelhada**. Espelho (Syncthing, pasta sincronizada) não é backup: apagar de um lado apaga do outro.
- **Frequência:** uma vez por dia. **Retenção:** 30 dias de versões, cada uma numa pasta com a data no nome (`AAAA-MM-DD`). A retenção apaga pelo **nome** da pasta, nunca pela data dos arquivos, e só apaga pasta que é versão deste script.
- **Volume:** cada versão é uma cópia completa. Trinta versões pesam trinta vezes o tamanho de uma. Só o Paseo passa de 200 MB; confira com `medir`.

Para rodar uma vez:

```bash
python3 koine_backup.py rotina koine-cifrado:diario
```

**Agendamento.** O agendador do sistema não lê o seu perfil de shell, e usa um PATH mínimo. Por isso o exemplo leva tudo por caminho absoluto: o Python, o script, o `rclone`, o arquivo de configuração do `rclone` e as variáveis que você tiver definido (`PASEO_HOME`, `XDG_*`). Antes de agendar, rode o `medir` no mesmo ambiente e confira a linha `Paseo:`.

No Linux, com `cron` (`crontab -e`):

```
15 3 * * * RCLONE_CONFIG=/home/USUARIO/.config/rclone/rclone.conf KOINE_BACKUP_RCLONE=/usr/local/bin/rclone /usr/bin/python3 /home/USUARIO/koine_backup.py rotina koine-cifrado:diario >> /home/USUARIO/koine-backup.log 2>&1
```

Troque `USUARIO` e os caminhos pelos seus (`command -v rclone` e `command -v python3` mostram os do seu sistema). Medimos a linha com o ambiente mínimo e o `/bin/sh -c` que o `cron` usa; o disparo pelo `cron` em si não foi medido.

No macOS, com `launchd`. Use o Python que o Koine já usa: `head -3 ~/.local/bin/kn-claude` mostra o caminho. O `/usr/bin/python3` do sistema também rodou, mas sem as ferramentas de linha de comando ele abre um diálogo, e o agendador não tem quem o responda. O `rclone` do Homebrew fica em `/opt/homebrew/bin/rclone`, fora do PATH do agendador. Salve como `~/Library/LaunchAgents/com.exemplo.koine-backup.plist` e troque `USUARIO` e os caminhos:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>com.exemplo.koine-backup</string>
<key>ProgramArguments</key><array>
  <string>/opt/homebrew/opt/python@3.12/bin/python3.12</string>
  <string>/Users/USUARIO/koine_backup.py</string>
  <string>rotina</string><string>koine-cifrado:diario</string>
</array>
<key>EnvironmentVariables</key><dict>
  <key>HOME</key><string>/Users/USUARIO</string>
  <key>RCLONE_CONFIG</key><string>/Users/USUARIO/.config/rclone/rclone.conf</string>
  <key>KOINE_BACKUP_RCLONE</key><string>/opt/homebrew/bin/rclone</string>
  <key>PATH</key><string>/usr/bin:/bin</string>
</dict>
<key>StartCalendarInterval</key><dict><key>Hour</key><integer>3</integer><key>Minute</key><integer>15</integer></dict>
<key>StandardOutPath</key><string>/Users/USUARIO/koine-backup.log</string>
<key>StandardErrorPath</key><string>/Users/USUARIO/koine-backup.log</string>
</dict></plist>
```

Se você definiu `PASEO_HOME` ou `XDG_*`, acrescente cada uma em `EnvironmentVariables`. Carregue e descarregue assim:

```bash
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.exemplo.koine-backup.plist
launchctl bootout gui/$(id -u)/com.exemplo.koine-backup
```

Medimos o plist rodando ao carregar (`RunAtLoad`): a rotina enviou a cópia cifrada e o `launchd` usou o `HOME` do plist. O horário diário (`StartCalendarInterval`) é o campo padrão do `launchd`, mas o disparo no horário não foi medido.

No Windows, com a tarefa agendada. Crie um arquivo `koine-backup.cmd` com as mesmas peças por caminho absoluto:

```
@echo off
set KOINE_BACKUP_RCLONE=C:\Users\USUARIO\rclone\rclone.exe
set RCLONE_CONFIG=C:\Users\USUARIO\.config\rclone\rclone.conf
"C:\Users\USUARIO\AppData\Local\Programs\Python\Python312\python.exe" C:\Users\USUARIO\koine_backup.py rotina koine-cifrado:diario >> C:\Users\USUARIO\koine-backup.log 2>&1
```

Se você definiu `PASEO_HOME`, acrescente `set PASEO_HOME=...` antes da última linha. Depois:

```
schtasks /create /tn koine-backup /sc daily /st 03:15 /tr "C:\Users\USUARIO\koine-backup.cmd"
```

O `.cmd` rodou direto e funcionou: monta, envia e limpa. A tarefa foi criada e removida, mas o **disparo agendado não foi medido** no Windows: na bancada a conta não tinha o direito de logon em lote, e o `schtasks` avisou "a tarefa está registrada, mas talvez não seja inicializada". Rode `schtasks /run /tn koine-backup` uma vez e confira o `koine-backup.log`. Sem `rclone.exe` o script sai com 127, e com o programa bloqueado por política, com 126 (a cópia local, abaixo, resolve).

**Se o `rclone` não executa.** Algumas empresas bloqueiam o programa (o script sai com 126), e o agendador pode não achá-lo (127). Sem o `rclone`, use a **cópia local**. O script monta a cópia numa pasta com a data no nome. Use um disco externo cifrado pelo sistema (BitLocker, FileVault ou LUKS):

```bash
python3 koine_backup.py montar /CAMINHO/DO/DISCO/koine-AAAA-MM-DD
```

O script **não cifra** (o Python não traz cifra). Sem disco cifrado, essa cópia fica em claro. Apagar versões antigas, nesse caminho, é com você.

## 8. Restaurar, e provar que restaurou

Um backup que nunca foi restaurado não está provado. Faça o teste **uma vez**, numa pasta vazia, antes de precisar.

**Antes de restaurar:** feche o Paseo. O script recusa com o Paseo rodando (código 3).

**Em pasta vazia** (um teste, ou depois de perder a configuração):

```bash
rclone copy koine-cifrado:diario/AAAA-MM-DD ./baixado
python3 koine_backup.py restaurar ./baixado
```

Sem `--home`, o `restaurar` escreve no **seu** HOME e nas variáveis que você tem definidas. **Para testar sem tocar na sua máquina**, restaure numa casa de teste: `python3 koine_backup.py restaurar ./baixado --home ./casa-de-teste`. Com `--home` o script ignora `XDG_*` e `PASEO_HOME` e usa as pastas de dentro dessa casa.

Baixe a pasta do **dia**, a que tem `MANIFESTO.json`, e não a pasta `diario` inteira. Para ver os dias que existem: `rclone lsf --dirs-only koine-cifrado:diario`. O script **não sobrescreve** nada que já exista: o que já estava lá fica, e a contagem aparece no fim.

**Em máquina nova: restaure primeiro e instale depois.** Na ordem inversa, o `koine instalar` cria os apelidos e os domínios dele, a restauração não sobrescreve, e os seus se perdem **com mensagem de sucesso**. Na ordem certa o instalador preserva o que veio da restauração e acrescenta o dele. Ele põe o apelido `koine` no `aliases.json` e a linha `agente-default` no arquivo do usuário, com um `.bak` novo. Isso é esperado. Não é falha da restauração. Os passos:

1. Instale o `rclone` e crie a camada de cifra de novo, com a **senha e o sal** (a configuração da máquina antiga não existe aqui).
2. Baixe a pasta do dia e rode `restaurar`.
3. Instale o Koine pelo [guia de instalação](instalacao.md). O instalador já roda o `koine instalar`; se o Koine já estava na máquina, rode `koine instalar` de novo.
4. Confira.

**Os códigos de saída do `restaurar`:**

| Código | O que houve | O que fazer |
|---|---|---|
| 0 | restaurou | conferir |
| 2 | a pasta não tem `MANIFESTO.json` | baixe a pasta do dia, não a pasta pai |
| 3 | o Paseo está rodando | feche o Paseo |
| 4 | o Paseo desta máquina já tem **outra identidade** | nada foi restaurado. Se é isso que você quer, **mova** a pasta do Paseo para outro nome (não apague) e rode de novo. Só use a identidade do backup se a máquina antiga saiu de uso: duas máquinas com a mesma identidade disputam o pareamento dos aparelhos |
| 6 | parte do destino é link (no Windows, também junção) | o que ficaria atrás do link **não** foi escrito; restaure direto na pasta para onde o link aponta |

Com a mesma identidade e só o banco diferente (o Paseo seguiu gravando), o script **mantém** o banco da máquina, restaura o resto e avisa. Para trocar pelo banco do backup, mova a pasta do Paseo e rode de novo.

O `restaurar` lista, no fim, de onde veio cada pasta passada com `--tambem` (o caminho de origem, inteiro). Em máquina nova, devolva-as à mão. Uma pasta de trabalho com apelido volta para onde o `aliases.json` restaurado a procura: se o apelido é relativo ao HOME (`"from": "home"`), é dentro do HOME da máquina nova, e o caminho que o aviso mostra é o da máquina antiga. Uma pasta sem apelido volta para o caminho de origem. Se esse caminho não existe na máquina nova, crie a pasta e copie o conteúdo para dentro: `mkdir -p DESTINO && cp -R PASTA-BAIXADA/extras/N-nome/. DESTINO/` (o ponto no fim evita que a pasta se aninhe dentro de si mesma). **Num teste com `--home`, não devolva**: o aviso aponta para a origem, e copiar para lá escreveria por cima dela. Para provar que o extra foi levado, confira que a pasta está em `extras/` dentro da cópia baixada, com o conteúdo certo.

**Depois de restaurar, confira:**

- no Linux e no macOS o script fecha em 600 (o `rclone` os devolve abertos) estes cinco arquivos: `daemon-keypair.json`, `server-id`, `local-credential` e `config.json` do Paseo, e o `.claude.json`. O `cli-client-id` e o resto ficam como vieram. Os `hooks` do Claude Code perdem o bit de execução no caminho pelo `rclone`: devolva com `chmod +x` em cada um.
- o banco íntegro: `python3 -c "import sqlite3; c=sqlite3.connect('PASTA-DO-PASEO/paseo.db'); print(c.execute('pragma integrity_check').fetchone()[0])"` deve dizer `ok`.
- os seus arquivos: compare um por um com a origem (`shasum -a 256 arquivo` no Linux e no macOS).
- `koine validar PASTA-DO-PROJETO` (sempre com a pasta): sem achado novo em relação ao que ele já dizia na máquina de origem. **Cuidado:** o `validar` não reclama de uma pasta que não existe. A pasta de trabalho só volta se você a passou com `--tambem`; confira primeiro que ela existe no destino. **Num teste com `--home`, a pasta de trabalho não é devolvida** (seção acima): rode o `validar` na cópia que está em `extras/`, dentro da pasta baixada, e compare com o que ele dizia na origem. O `validar` não tem `--home` e o achado do arquivo do usuário depende do HOME: rode com `HOME` apontando para a casa de teste (`HOME=/caminho/da/casa-de-teste koine validar PASTA`), para ele não ler a sua configuração real. Compare **por achado**, não pelo texto: os caminhos mudam.

No Windows, `certutil -hashfile ARQUIVO SHA256` dá o hash (medido: igual nos dois lados). O script **não mexe em permissão** no Windows: o arquivo restaurado herda a da pasta onde cai. Confira com `icacls ARQUIVO` que só você e o sistema têm acesso à pasta do Paseo.

Reveja também a configuração global do cliente, que carrega estado da máquina (caminhos absolutos, conta).

## 9. Higiene das cópias `.bak`

O Koine deixa cópias `.bak` do arquivo do usuário sempre que o reescreve. Elas crescem sem limite. Rode depois de um backup concluído:

```bash
python3 koine_backup.py bak
```

Sem `--apagar` o comando só **mostra** o que apagaria. O script só toca as cópias do arquivo do usuário, não as de outros arquivos nem as do Paseo.

A regra: sai só a cópia que é velha por **todas** as réguas. Ficam a cópia que estiver entre as 3 de maior número no fim do nome (`.bak.5`, `.bak.4`, ...), ou entre as 3 de maior texto nas de nome `.bak-TEXTO`, ou entre as 3 mais novas pela **data de modificação do arquivo** (não a data que o nome possa ter). O motivo: depois de uma limpeza, o Koine volta a gravar no primeiro nome livre. Pelo número no nome, o `.bak` simples parece a cópia **mais velha** e é, na verdade, a mais nova; só a data o mostra, e a data sozinha se perde quando o arquivo é copiado. Por isso nenhuma régua decide sozinha, e podem sobrar mais de três. Para apagar de fato: `python3 koine_backup.py bak --apagar`.

## 10. Se algo der errado

| Sintoma | Causa | O que fazer |
|---|---|---|
| código 2 no `montar` | a pasta de destino não está vazia | use uma pasta nova |
| código 2 no `restaurar` | pasta sem `MANIFESTO.json` | baixe `diario/AAAA-MM-DD`, não `diario` |
| código 2 no `bak` | não achou um único arquivo do usuário | a pasta de configuração tem mais de um `.md` fora o `ambiente.md`, ou nenhum |
| código 3 | Paseo rodando | feche o Paseo |
| código 4 | outra identidade do Paseo na máquina | seção 8 |
| código 5 | destino que não é camada de cifra | crie a cifra (seção 6) |
| código 6 | destino atrás de link | seção 8 |
| código 126 | o sistema não deixou executar o `rclone` | cópia local (seção 7) |
| código 127 | o script não achou o `rclone` | informe o caminho completo em `KOINE_BACKUP_RCLONE` |
| `rclone … saiu com N` | o código N é do `rclone`, não do script | leia a mensagem do `rclone` |
| `directory not found` ao abrir o backup | senha errada, sal ausente ou pasta errada | confira os **dois** segredos e o nome da pasta |
| `AVISO: a pasta … não existe` | você mudou a pasta por variável de ambiente e o agendador não a recebeu | passe a variável no agendamento |

## Veja também

- [Corrigir uma instalação que usa a memória da ferramenta](corrigir-instalacao-com-memoria-da-ferramenta.md)
- [Onde o agente grava o que aprende](onde-o-agente-grava-o-que-aprende.md)
- [Referência do Paseo](../referencias/paseo.md), sobre a identidade
- [Publicar uma release](publicar-release.md), sobre conferir os caminhos
