"""Casas SINTÉTICAS da prova da transferência: origem e destino. Só biblioteca padrão (roda onde não há pytest).
Usado pelos testes (tests/) e pela bancada (cria_casas.py)."""
import json
import os
import re
import subprocess
from pathlib import Path

CPF, EMAIL, CHAVE = "123.456.789-09", "paciente.exemplo@exemplo.com", "sk-SINTETICA1234567890abcdef"


def git(pasta, *args):
    subprocess.run(["git", "-C", str(pasta), "-c", "user.name=t", "-c", "user.email=t@exemplo.com", *args],
                   check=True, capture_output=True)


def chave(caminho):
    return re.sub(r"[^A-Za-z0-9]", "-", str(Path(caminho).resolve()))


def _link(alvo, destino, diretorio=False):
    """Link simbólico; no Windows sem privilégio, junção (diretório) ou, para arquivo, sem link."""
    try:
        Path(destino).symlink_to(alvo, target_is_directory=diretorio)
        return True
    except OSError:
        if os.name != "nt" or not diretorio:
            if os.name != "nt":
                raise
            return False
        subprocess.run(["cmd", "/c", "mklink", "/J", str(destino), str(alvo)], check=True, capture_output=True)
        return True


def cria_origem(base, com_git=True, repo_maior=False, com_links=True):
    """Origem sintética: config completa, um projeto com os controles plantados, skills, memória, rotinas.
    `repo_maior`: o projeto fica dentro de um repositório git maior, com uma pasta irmã que NÃO vai, e a memória é
    a da raiz desse repositório (dividida com a irmã)."""
    base = Path(base)
    h = base / "origem"
    cfg = h / ".config/koine"
    for d in ("escopos", "agentes", "dominios", "ambiente", "habilidades/minha-skill", "habilidades/skill-nao-citada",
              "habilidades/skill-com-chave"):
        (cfg / d).mkdir(parents=True)
    (cfg / "usuario.md").write_text("---\nnome: Fulana\nagente-default: agente-exemplo\n---\npreferência sintética\n")
    (cfg / "ambiente/ambiente.md").write_text("fato sintético do ambiente\n")
    (cfg / "agentes/agente-exemplo.md").write_text("agente sintético\n")
    (cfg / "dominios/dominio-exemplo.md").write_text("domínio sintético\n")
    (cfg / "escopos/exemplo.md").write_text("---\npasta-referencias: home:refs\n---\n")
    (cfg / "habilidades/minha-skill/SKILL.md").write_text("---\nname: minha-skill\ndescription: Arquiva e-mail de notificação e cria tarefa para o que pede resposta\norigem: usuario\n---\nfaz algo\n")
    (cfg / "habilidades/skill-nao-citada/SKILL.md").write_text("outra skill\n")
    (cfg / "habilidades/skill-com-chave/SKILL.md").write_text(f"usa a chave {CHAVE}\n")
    refs = h / "refs"
    refs.mkdir()
    (refs / "nota.md").write_text("referência limpa\n")
    (refs / "paciente.md").write_text(f"paciente CPF {CPF}\n")
    raiz = h / "trabalho"
    proj = raiz / "proj1"
    proj.mkdir(parents=True)
    (proj / "CONTEXTO.md").write_text(
        "---\nescopo: exemplo\ndominios: [dominio-exemplo]\nagente: agente-exemplo\n---\n"
        f"Pasta de trabalho em {proj}. Rotina: roda no cron toda segunda. Use a minha-skill.\n"
        "A conta de serviço é a do financeiro.\n")
    (proj / "limpo.md").write_text("conteúdo limpo\n")
    (proj / "contato.md").write_text(f"contato: {EMAIL}\n")
    (proj / ".env").write_text("X=1\n")
    (proj / "planilha.xlsx").write_bytes(b"PK\x00\x03binario")
    (proj / "rclone.conf").write_text("[remoto]\ntype = crypt\npass = SENHA-SINTETICA-123\n")
    (proj / "CONTEXTO.md.bak").write_text(f"versão anterior com {CPF}\n")
    fora = base / "fora-do-projeto"
    fora.mkdir()
    (fora / "segredo.md").write_text(f"cpf {CPF}\n")
    (fora / "dir-externo").mkdir()
    (fora / "dir-externo/outro.md").write_text(f"cpf {CPF}\n")
    if com_links:
        _link(fora / "segredo.md", proj / "atalho.md")
        _link(fora / "dir-externo", proj / "atalho-dir", diretorio=True)
    if repo_maior:
        (raiz / "irma").mkdir()
        (raiz / "irma/dado.md").write_text("pasta que fica\n")
        (raiz / "irma/CONTEXTO.md").write_text(
            "---\nescopo: exemplo\ndominios: [dominio-exemplo]\nagente: agente-exemplo\n---\ncontexto da pasta irmã\n")
    if com_git:
        dono = raiz if repo_maior else proj
        git(dono, "init", "-q")
        (proj / "antigo.md").write_text(f"CPF antigo {CPF}\n")
        git(dono, "add", str(proj / "antigo.md"))
        git(dono, "commit", "-qm", "antigo")
        (proj / "antigo.md").unlink()
        git(dono, "add", "-A")
        git(dono, "commit", "-qm", "remove")
    mem = h / ".claude/projects" / chave(raiz if (repo_maior and com_git) else proj) / "memory"
    mem.mkdir(parents=True)
    (mem / "MEMORY.md").write_text("- [nota](nota.md)\n")
    (mem / "nota.md").write_text("fato guardado pela ferramenta\n")
    if repo_maior:
        (mem / "irma.md").write_text("fato da pasta irmã, que fica\n")
    paseo = h / ".paseo"
    (paseo / "schedules").mkdir(parents=True)
    (paseo / "schedules/s1.json").write_text(json.dumps({"id": "s1", "cwd": str(proj.resolve())}))
    (paseo / "daemon-keypair.json").write_text("identidade")
    (h / "Library/LaunchAgents").mkdir(parents=True)
    (h / "Library/LaunchAgents/x.plist").write_text(f"<string>{proj.resolve()}</string>")
    cron = base / "crontab.txt"
    cron.write_text(f"0 9 * * 1 cd {proj.resolve()} && ./rotina.sh\n# comentario {proj.resolve()}\n")
    return h, proj, cron


def cria_destino(base, homonimos=False):
    base = Path(base)
    h = base / "destino"
    cfg = h / ".config/koine"
    for d in ("escopos", "agentes", "dominios", "ambiente"):
        (cfg / d).mkdir(parents=True)
    (cfg / "usuario.md").write_text(
        "---\nnome: Ciclana\nagente-default: agente-destino\n---\nprefere respostas curtas\n")
    (cfg / "ambiente/ambiente.md").write_text("ambiente do destino\n")
    (cfg / "agentes/agente-destino.md").write_text("agente do destino\n")
    if homonimos:       # o que colide: uma skill e um escopo do dono do destino com o mesmo nome dos do pacote
        (cfg / "habilidades/minha-skill").mkdir(parents=True)
        (cfg / "habilidades/minha-skill/SKILL.md").write_text("skill do dono do destino, outro assunto\n")
        (cfg / "escopos/exemplo.md").write_text("---\npasta-referencias: home:outras-refs\n---\n")
    return h
