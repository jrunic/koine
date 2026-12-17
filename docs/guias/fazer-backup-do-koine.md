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

## As pastas de skills de cada cliente

| Cliente | Linux e macOS | Windows |
|---|---|---|
| Claude Code | `.claude/skills` | `.claude\skills` |
| Antigravity | `.gemini/antigravity-cli/skills` | `.gemini\antigravity-cli\skills` |
| Copilot | `.copilot/skills` | `.copilot\skills` |
| OpenCode | `.config/opencode/skills` | `.config\opencode\skills` |
| Codex (pasta compartilhada) | `.agents/skills` | `.agents\skills` |

## O script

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
