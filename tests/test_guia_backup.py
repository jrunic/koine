"""Guia de backup (#1682): o script embutido no guia roda, e as pastas de skills do guia batem com o código."""
import ast
import os
import re
import shutil
import sqlite3
import stat
import subprocess
import sys
import time
from pathlib import Path

import pytest

from koine import skills

ROOT = Path(__file__).resolve().parent.parent
GUIA = ROOT / "docs/guias/fazer-backup-do-koine.md"

posix = pytest.mark.skipif(os.name == "nt", reason="usa link simbólico, shim com shebang e pid de POSIX")


def _guia():
    return GUIA.read_text(encoding="utf-8")


def _bloco(texto):
    m = re.search(r"```python\n(#!/usr/bin/env python3\n.*?)\n```", texto, re.S)
    assert m, "o guia não traz o bloco do script (```python começando por #!/usr/bin/env python3)"
    return m.group(1) + "\n"


def test_pastas_de_skills_do_guia_batem_com_o_codigo():
    texto = _guia()
    no_script = ast.literal_eval(
        re.search(r"^SKILLS = (\{.*?\n\})", _bloco(texto), re.S | re.M).group(1))
    assert no_script == skills.HARNESS_SKILLS
    for rel in skills.HARNESS_SKILLS.values():
        assert rel in texto, f"o guia não cita {rel}"
        assert rel.replace("/", "\\") in texto, f"o guia não cita {rel} com barra invertida (Windows)"
    prosa = re.sub(r"```python.*?```", "", texto, flags=re.S)
    citadas = {c.replace("\\", "/") for c in re.findall(r"[\w.\-]+(?:[/\\][\w.\-]+)*[/\\]skills\b", prosa)}
    assert citadas <= set(skills.HARNESS_SKILLS.values()), \
        f"o guia cita pasta de skills que o produto não tem: {sorted(citadas - set(skills.HARNESS_SKILLS.values()))}"


def _hashes(raiz):
    import hashlib
    saida = {}
    for r, _, arqs in os.walk(raiz):
        for a in arqs:
            p = os.path.join(r, a)
            if os.path.islink(p):
                saida[p] = ("link", os.readlink(p))
            else:
                saida[p] = (hashlib.sha256(open(p, "rb").read()).hexdigest(), os.stat(p).st_mtime_ns)
    return saida


@pytest.fixture
def script(tmp_path):
    p = tmp_path / "koine_backup.py"
    p.write_text(_bloco(_guia()), encoding="utf-8")
    return p


@pytest.fixture
def casa(tmp_path):
    """Casa de usuário sintética: config com escopo e apelido, skill-link, skill só no cliente,
    link quebrado, itens do cliente, Paseo com identidade."""
    h = tmp_path / "casa"
    cfg = h / ".config/koine"
    (cfg / "escopos").mkdir(parents=True)
    (cfg / "ambiente").mkdir()
    (cfg / "ambiente/ambiente.md").write_text("ambiente")
    (cfg / "u.md").write_text("usuario")
    (cfg / "escopos/e.md").write_text("---\npasta-referencias: home:refs\n---\n")
    (cfg / "aliases.json").write_text('{"pastas": {"p": {"from": "home", "path": "trab"}}}')
    fora = tmp_path / "fora" / "skill-link"
    fora.mkdir(parents=True)
    (fora / "SKILL.md").write_text("conteudo da skill linkada")
    sk = h / ".claude/skills"
    sk.mkdir(parents=True)
    (sk / "skill-link").symlink_to(fora)
    (sk / "quebrada").symlink_to(tmp_path / "nao-existe")
    (sk / "so-no-cliente").mkdir()
    (sk / "so-no-cliente/SKILL.md").write_text("so existe aqui")
    (h / ".claude.json").write_text("{}")
    (h / ".claude/CLAUDE.md").write_text("global do usuario")
    (h / ".claude/hooks").mkdir()
    (h / ".claude/hooks/h.sh").write_text("hook do usuario")
    (h / ".claude/settings.json").write_text('{"x": 1}')
    (h / ".claude/agents").mkdir()
    (h / ".claude/agents/a.md").write_text("agente do cliente")
    (h / ".claude/commands").mkdir()
    (h / ".claude/commands/c.md").write_text("comando do cliente")
    (cfg / "escopos/sub").mkdir()
    (cfg / "escopos/sub/deep.md").write_text("fundo")
    pa = h / ".paseo"
    pa.mkdir()
    (pa / "server-id").write_text("srv_sintetico")
    (pa / "daemon-keypair.json").write_text("chaves sinteticas")
    (pa / "local-credential").write_text("credencial sintetica")
    (pa / "schedules").mkdir()
    (pa / "schedules/s1.json").write_text('{"id": "s1"}')
    (pa / "paseo.pid").write_text('{"pid": 999999}')
    (tmp_path / "tmpdir").mkdir()
    return h


def _env(casa, **extra):
    e = {k: v for k, v in os.environ.items()
         if k not in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "PASEO_HOME", "TMPDIR")}
    e.update(HOME=str(casa), USERPROFILE=str(casa), TMPDIR=str(casa.parent / "tmpdir"), **extra)
    return e


def _rodar(script, casa, *args, **env):
    return subprocess.run([sys.executable, str(script), *args], env=_env(casa, **env),
                          capture_output=True, text=True, timeout=60)


def _banco_vivo(casa):
    """Banco em modo WAL com linhas só no log de escrita (sem checkpoint). A conexão fica aberta."""
    c = sqlite3.connect(casa / ".paseo/paseo.db")
    c.execute("pragma journal_mode=wal")
    c.execute("pragma wal_autocheckpoint=0")
    c.execute("create table t(x)")
    c.executemany("insert into t values(?)", [(i,) for i in range(100)])
    c.commit()
    c.execute("pragma wal_checkpoint(truncate)")
    c.executemany("insert into t values(?)", [(i,) for i in range(100, 150)])
    c.commit()
    return c


def _linhas(caminho):
    c = sqlite3.connect(caminho)
    try:
        return c.execute("select count(*) from t").fetchone()[0]
    finally:
        c.close()


# ---- medir -------------------------------------------------------------------------------

@posix
def test_medir_nao_altera_nenhum_arquivo(script, casa):
    antes = _hashes(casa)
    r = _rodar(script, casa, "medir")
    assert r.returncode == 0, r.stderr
    assert _hashes(casa) == antes


@posix
def test_medir_marca_link_quebrado_e_lista_pastas_declaradas(script, casa):
    saida = _rodar(script, casa, "medir").stdout
    assert "skill-link  ->" in saida
    assert "quebrada  ->" in saida and "(QUEBRADO)" in saida
    assert "pasta-referências  e  " + str(casa / "refs") in saida
    assert "pasta de trabalho  p  " + str(casa / "trab") in saida
    assert "hooks" in saida and "CLAUDE.md" in saida


@posix
def test_medir_respeita_xdg(script, casa, tmp_path):
    outra = tmp_path / "xdg"
    (outra / "koine").mkdir(parents=True)
    (outra / "koine/marca.md").write_text("x")
    assert "marca.md" in _rodar(script, casa, "medir", XDG_CONFIG_HOME=str(outra)).stdout


# ---- montar ------------------------------------------------------------------------------

@posix
def test_montar_leva_o_banco_inteiro_e_o_arquivo_isolado_perde_linhas(script, casa, tmp_path):
    vivo = _banco_vivo(casa)
    try:
        isolado = tmp_path / "isolado.db"
        shutil.copy2(casa / ".paseo/paseo.db", isolado)
        assert _linhas(isolado) < 150, "controle positivo: o arquivo do banco sozinho devia perder as linhas do log"
        r = _rodar(script, casa, "montar", str(tmp_path / "m"))
        assert r.returncode == 0, r.stderr
        assert not (set(os.listdir(tmp_path / "m/paseo")) & {"paseo.db-wal", "paseo.db-shm"})
        copia = tmp_path / "m/paseo/paseo.db"
        c = sqlite3.connect(copia)
        try:
            assert c.execute("pragma integrity_check").fetchone()[0] == "ok"
            assert c.execute("select count(*) from t").fetchone()[0] == 150
        finally:
            c.close()
    finally:
        vivo.close()


@posix
def test_montar_segue_o_link_e_leva_a_skill_so_do_cliente_e_os_itens_do_cliente(script, casa, tmp_path):
    assert _rodar(script, casa, "montar", str(tmp_path / "m")).returncode == 0
    base = tmp_path / "m/skills/claude"
    assert not (base / "skill-link").is_symlink()
    assert (base / "skill-link/SKILL.md").read_text() == "conteudo da skill linkada"
    assert (base / "so-no-cliente/SKILL.md").read_text() == "so existe aqui"
    assert not (base / "quebrada").exists()
    assert (tmp_path / "m/paseo/server-id").read_text() == "srv_sintetico"
    assert (tmp_path / "m/koine/config/ambiente/ambiente.md").read_text() == "ambiente"
    assert (tmp_path / "m/claude/CLAUDE.md").read_text() == "global do usuario"
    assert (tmp_path / "m/claude/hooks/h.sh").read_text() == "hook do usuario"
    assert (tmp_path / "m/claude/settings.json").read_text() == '{"x": 1}'
    assert (tmp_path / "m/claude/.claude.json").read_text() == "{}"
    assert (tmp_path / "m/claude/agents/a.md").read_text() == "agente do cliente"
    assert (tmp_path / "m/claude/commands/c.md").read_text() == "comando do cliente"
    for nome in ("daemon-keypair.json", "server-id", "local-credential", "schedules/s1.json"):
        assert (tmp_path / "m/paseo" / nome).exists(), f"a identidade ou o registro do Paseo ficou de fora: {nome}"


@posix
def test_controle_do_criterio_4_copiar_sem_seguir_link_nao_serve(script, casa, tmp_path):
    """O par (a), salvar só a pasta do Koine e reinstalar, é prova viva (precisa do instalador): Plano B."""
    copia = tmp_path / "copia-b"
    shutil.copytree(casa / ".claude/skills", copia, symlinks=True)
    assert (copia / "skill-link").is_symlink()
    shutil.rmtree(tmp_path / "fora")
    assert not (copia / "skill-link/SKILL.md").exists()


@posix
def test_montar_recusa_destino_com_conteudo(script, casa, tmp_path):
    (tmp_path / "m").mkdir()
    (tmp_path / "m/algo").write_text("x")
    assert _rodar(script, casa, "montar", str(tmp_path / "m")).returncode == 2


@posix
def test_tambem_leva_a_pasta_extra_e_o_restaurar_diz_para_onde_voltar(script, casa, tmp_path):
    extra = tmp_path / "referencias-extras"
    extra.mkdir()
    (extra / "nota.md").write_text("fora da pasta do Koine")
    assert _rodar(script, casa, "montar", str(tmp_path / "m"), "--tambem", str(extra)).returncode == 0
    assert (tmp_path / "m/extras/1-referencias-extras/nota.md").read_text() == "fora da pasta do Koine"
    r = _rodar(script, casa, "restaurar", str(tmp_path / "m"), "--home", str(tmp_path / "nova"))
    assert r.returncode == 0, r.stderr
    assert f"veio de {extra.resolve()}" in r.stdout


@posix
def test_montar_avisa_quando_a_pasta_do_paseo_nao_existe(script, casa, tmp_path):
    r = _rodar(script, casa, "montar", str(tmp_path / "m"), PASEO_HOME=str(tmp_path / "nao-existe"))
    assert r.returncode == 0
    assert "AVISO" in r.stderr and str(tmp_path / "nao-existe") in r.stderr


@posix
def test_montar_e_restaurar_dizem_qual_paseo_usam(script, casa, tmp_path):
    outro = tmp_path / "outro-paseo"
    outro.mkdir()
    (outro / "server-id").write_text("x")
    r = _rodar(script, casa, "montar", str(tmp_path / "m"), PASEO_HOME=str(outro))
    assert f"Paseo usado: {outro}" in r.stdout
    assert (tmp_path / "m/paseo/server-id").read_text() == "x"
    nova = tmp_path / "nova"
    r = _rodar(script, casa, "restaurar", str(tmp_path / "m"), "--home", str(nova))
    assert f"Paseo usado: {nova / '.paseo'}" in r.stdout  # com --home, PASEO_HOME do ambiente não vale


# ---- enviar, retenção, rotina ---------------------------------------------------------------

@pytest.fixture
def rclone_falso(tmp_path):
    """Shim do rclone: grava os argumentos, diz quais remotos são de cifra, devolve as pastas que o teste manda
    listar e o manifesto de cada pasta (ausente, de outro programa ou nosso)."""
    log = tmp_path / "rclone.log"
    lista = tmp_path / "rclone.lista"
    remotos = tmp_path / "rclone.remotos"
    remotos.write_text("cifrado: crypt\n")
    sem_manifesto = tmp_path / "rclone.sem-manifesto"
    sem_manifesto.write_text("")
    outro_manifesto = tmp_path / "rclone.outro-manifesto"
    outro_manifesto.write_text("")
    sh = tmp_path / "rclone"
    sh.write_text(
        f'#!{sys.executable}\nimport os, sys\n'
        f'a = sys.argv[1:]\n'
        f'open({str(log)!r}, "a").write(" ".join(a) + "\\n")\n'
        f'if a[0] == "listremotes":\n'
        f'    sys.stdout.write(open({str(remotos)!r}).read())\n'
        f'if a[0] == "lsf" and "--dirs-only" in a:\n'
        f'    sys.stdout.write(open({str(lista)!r}).read())\n'
        f'if a[0] == "cat":\n'
        f'    nome = a[-1].rsplit("/", 2)[-2].rsplit(":", 1)[-1]\n'
        f'    if nome in open({str(sem_manifesto)!r}).read().split():\n'
        f'        sys.exit(3)\n'
        f'    if nome in open({str(outro_manifesto)!r}).read().split():\n'
        f'        sys.stdout.write("{{}}")\n'
        f'    else:\n'
        f'        sys.stdout.write(\'{{"gerado-por": "koine_backup"}}\')\n'
        f'if a[0] == "copy":\n'
        f'    open({str(log.with_suffix(".copia"))!r}, "w").write("manifesto:%s dir:%s" % '
        f'(os.path.exists(os.path.join(a[1], "MANIFESTO.json")), a[1]))\n')
    sh.chmod(sh.stat().st_mode | stat.S_IXUSR)
    return sh, log, lista, sem_manifesto, outro_manifesto


@posix
def test_retencao_apaga_so_pelo_nome_da_pasta_datada(script, casa, tmp_path, rclone_falso):
    sh, log, lista, *_ = rclone_falso
    lista.write_text("2026-01-01/\n2026-01-02/\nnotas/\n2026-02-30/\n")
    pasta = tmp_path / "m"
    pasta.mkdir()
    velho = pasta / "parado.md"
    velho.write_text("x")
    antigo = time.time() - 60 * 86400
    os.utime(velho, (antigo, antigo))  # arquivo parado há 60 dias, na versão mais nova
    r = _rodar(script, casa, "enviar", str(pasta), "cifrado:", "--dias", "1", "--hoje", "2026-01-03",
               KOINE_BACKUP_RCLONE=str(sh))
    assert r.returncode == 0, r.stderr
    chamadas = log.read_text().splitlines()
    assert f"copy {pasta} cifrado:2026-01-03" in chamadas
    assert [c for c in chamadas if c.startswith("purge")] == ["purge cifrado:2026-01-01"]


@posix
def test_retencao_nunca_apaga_a_pasta_de_hoje(script, casa, tmp_path, rclone_falso):
    sh, log, lista, *_ = rclone_falso
    lista.write_text("2026-01-03/\n")
    (tmp_path / "m").mkdir()
    _rodar(script, casa, "enviar", str(tmp_path / "m"), "cifrado:", "--dias", "0", "--hoje", "2026-01-03",
           KOINE_BACKUP_RCLONE=str(sh))
    assert not [c for c in log.read_text().splitlines() if c.startswith("purge")]


@posix
def test_retencao_so_apaga_pasta_que_e_versao_do_script(script, casa, tmp_path, rclone_falso):
    sh, log, lista, sem_manifesto, _outro = rclone_falso
    lista.write_text("2026-01-01/\n2026-01-02/\n")
    sem_manifesto.write_text("2026-01-01\n")  # uma pasta datada que não é nossa (por exemplo, da raiz do Drive)
    (tmp_path / "m").mkdir()
    r = _rodar(script, casa, "enviar", str(tmp_path / "m"), "cifrado:", "--dias", "0", "--hoje", "2026-01-05",
               KOINE_BACKUP_RCLONE=str(sh))
    assert r.returncode == 0, r.stderr
    assert "mantida 2026-01-01" in r.stdout
    assert [c for c in log.read_text().splitlines() if c.startswith("purge")] == ["purge cifrado:2026-01-02"]


@posix
def test_retencao_nao_apaga_pasta_datada_com_manifesto_de_outro_programa(script, casa, tmp_path, rclone_falso):
    sh, log, lista, _sem, outro = rclone_falso
    lista.write_text("2026-01-01/\n")
    outro.write_text("2026-01-01\n")  # tem um MANIFESTO.json, mas não é o nosso
    (tmp_path / "m").mkdir()
    r = _rodar(script, casa, "enviar", str(tmp_path / "m"), "cifrado:", "--dias", "0", "--hoje", "2026-01-05",
               KOINE_BACKUP_RCLONE=str(sh))
    assert r.returncode == 0, r.stderr
    assert "mantida 2026-01-01" in r.stdout
    assert not [c for c in log.read_text().splitlines() if c.startswith("purge")]


@posix
def test_enviar_para_remoto_com_subpasta_junta_com_barra(script, casa, tmp_path, rclone_falso):
    sh, log, lista, *_ = rclone_falso
    lista.write_text("")
    (tmp_path / "m").mkdir()
    r = _rodar(script, casa, "enviar", str(tmp_path / "m"), "cifrado:sub", "--hoje", "2026-01-03", KOINE_BACKUP_RCLONE=str(sh))
    assert r.returncode == 0, r.stderr
    assert f"copy {tmp_path / 'm'} cifrado:sub/2026-01-03" in log.read_text().splitlines()


@posix
def test_enviar_recusa_remoto_que_nao_e_de_cifra_e_so_manda_com_sem_cifra(script, casa, tmp_path, rclone_falso):
    sh, log, lista, *_ = rclone_falso
    (tmp_path / "rclone.remotos").write_text("gdrive: drive\ncifrado: crypt\n")
    lista.write_text("")
    (tmp_path / "m").mkdir()
    r = _rodar(script, casa, "enviar", str(tmp_path / "m"), "gdrive:", KOINE_BACKUP_RCLONE=str(sh))
    assert r.returncode == 5 and "não é uma camada de cifra" in r.stderr
    assert not [c for c in log.read_text().splitlines() if c.startswith("copy")]
    r = _rodar(script, casa, "enviar", str(tmp_path / "m"), "gdrive:", "--sem-cifra", KOINE_BACKUP_RCLONE=str(sh))
    assert r.returncode == 0, r.stderr
    assert [c for c in log.read_text().splitlines() if c.startswith("copy")]
    assert _rodar(script, casa, "enviar", str(tmp_path / "m"), "/pasta/local", KOINE_BACKUP_RCLONE=str(sh)).returncode == 5


@posix
def test_variavel_do_rclone_vazia_vale_como_nao_definida(script, casa, tmp_path):
    (tmp_path / "vazio").mkdir()
    (tmp_path / "m").mkdir()
    r = _rodar(script, casa, "enviar", str(tmp_path / "m"), "x:", KOINE_BACKUP_RCLONE="", PATH=str(tmp_path / "vazio"))
    assert r.returncode == 127 and "não achei o rclone" in r.stderr


@posix
def test_enviar_para_se_o_rclone_falha(script, casa, tmp_path):
    ruim = tmp_path / "rclone"
    ruim.write_text(f"#!{sys.executable}\nimport sys\nsys.exit(7)\n")
    ruim.chmod(ruim.stat().st_mode | stat.S_IXUSR)
    (tmp_path / "m").mkdir()
    r = _rodar(script, casa, "enviar", str(tmp_path / "m"), "x:", KOINE_BACKUP_RCLONE=str(ruim))
    assert r.returncode == 7


@posix
def test_rclone_ausente_diz_que_nao_achou_e_aponta_a_variavel(script, casa, tmp_path):
    (tmp_path / "m").mkdir()
    r = _rodar(script, casa, "enviar", str(tmp_path / "m"), "x:", KOINE_BACKUP_RCLONE=str(tmp_path / "nao-existe"))
    assert r.returncode == 127
    assert "não achei o rclone" in r.stderr and "KOINE_BACKUP_RCLONE" in r.stderr
    assert "Traceback" not in r.stderr


@posix
def test_rclone_sem_permissao_culpa_a_politica_e_aponta_a_copia_local(script, casa, tmp_path):
    bloqueado = tmp_path / "rclone"
    bloqueado.write_text("#!/bin/sh\n")  # sem bit de execução
    (tmp_path / "m").mkdir()
    r = _rodar(script, casa, "enviar", str(tmp_path / "m"), "x:", KOINE_BACKUP_RCLONE=str(bloqueado))
    assert r.returncode == 126
    assert "não deixou executar" in r.stderr and "cópia local" in r.stderr


@posix
def test_rotina_monta_envia_e_nao_deixa_a_pasta_temporaria(script, casa, tmp_path, rclone_falso):
    sh, log, lista, *_ = rclone_falso
    lista.write_text("")
    r = _rodar(script, casa, "rotina", "cifrado:", KOINE_BACKUP_RCLONE=str(sh))
    assert r.returncode == 0, r.stderr
    registro = log.with_suffix(".copia").read_text()
    assert registro.startswith("manifesto:True")
    pasta_temporaria = Path(registro.split("dir:", 1)[1])
    assert not pasta_temporaria.exists()
    assert not pasta_temporaria.parent.exists()


# ---- restaurar ---------------------------------------------------------------------------

@posix
def test_restaurar_recusa_pasta_que_nao_foi_montada(script, casa, tmp_path):
    (tmp_path / "qualquer").mkdir()
    assert _rodar(script, casa, "restaurar", str(tmp_path / "qualquer"), "--home", str(tmp_path / "n")).returncode == 2


@posix
def test_restaurar_recusa_com_paseo_rodando(script, casa, tmp_path):
    assert _rodar(script, casa, "montar", str(tmp_path / "m")).returncode == 0
    nova = tmp_path / "nova"
    (nova / ".paseo").mkdir(parents=True)
    (nova / ".paseo/paseo.pid").write_text('{"pid": %d}' % os.getpid())  # processo vivo: o próprio teste
    r = _rodar(script, casa, "restaurar", str(tmp_path / "m"), "--home", str(nova))
    assert r.returncode == 3 and "Paseo está rodando" in r.stderr
    assert not (nova / ".paseo/server-id").exists()


@posix
def test_restaurar_devolve_o_que_havia_e_nao_pisa_no_que_existe(script, casa, tmp_path):
    vivo = _banco_vivo(casa)
    try:
        assert _rodar(script, casa, "montar", str(tmp_path / "m")).returncode == 0
    finally:
        vivo.close()
    nova = tmp_path / "nova"
    (nova / ".config/koine").mkdir(parents=True)
    (nova / ".config/koine/u.md").write_text("MEU NOVO")  # já existe: não pode ser sobrescrito
    r = _rodar(script, casa, "restaurar", str(tmp_path / "m"), "--home", str(nova))
    assert r.returncode == 0, r.stderr
    assert (nova / ".config/koine/u.md").read_text() == "MEU NOVO"
    assert (nova / ".config/koine/ambiente/ambiente.md").read_text() == "ambiente"
    assert (nova / ".paseo/server-id").read_text() == "srv_sintetico"
    assert _linhas(nova / ".paseo/paseo.db") == 150
    assert (nova / ".claude/skills/skill-link/SKILL.md").read_text() == "conteudo da skill linkada"
    assert not (nova / ".claude/skills/skill-link").is_symlink()
    assert (nova / ".claude/hooks/h.sh").read_text() == "hook do usuario"


@posix
def test_restaurar_recusa_identidade_do_paseo_diferente_e_nao_restaura_nada(script, casa, tmp_path):
    assert _rodar(script, casa, "montar", str(tmp_path / "m")).returncode == 0
    nova = tmp_path / "nova"
    (nova / ".paseo").mkdir(parents=True)
    (nova / ".paseo/server-id").write_text("srv_OUTRO_gerado_pela_maquina_nova")
    r = _rodar(script, casa, "restaurar", str(tmp_path / "m"), "--home", str(nova))
    assert r.returncode == 4
    assert "server-id" in r.stderr and "Nada foi restaurado" in r.stderr
    assert (nova / ".paseo/server-id").read_text() == "srv_OUTRO_gerado_pela_maquina_nova"
    assert not (nova / ".config").exists()


@posix
def test_restaurar_duas_vezes_e_idempotente(script, casa, tmp_path):
    vivo = _banco_vivo(casa)
    try:
        assert _rodar(script, casa, "montar", str(tmp_path / "m")).returncode == 0
    finally:
        vivo.close()
    nova = tmp_path / "nova"
    assert _rodar(script, casa, "restaurar", str(tmp_path / "m"), "--home", str(nova)).returncode == 0
    r = _rodar(script, casa, "restaurar", str(tmp_path / "m"), "--home", str(nova))
    assert r.returncode == 0, r.stderr
    assert "restaurados 0 arquivos" in r.stdout


@posix
def test_restaurar_nao_escreve_atraves_de_link_e_avisa_com_codigo_6(script, casa, tmp_path):
    assert _rodar(script, casa, "montar", str(tmp_path / "m")).returncode == 0
    nova = tmp_path / "nova"
    externo = tmp_path / "externo"
    externo.mkdir()
    (nova / ".claude/skills").mkdir(parents=True)
    (nova / ".claude/skills/skill-link").symlink_to(externo)   # pasta da skill é link para fora
    (nova / ".config/koine").mkdir(parents=True)
    (nova / ".config/koine/u.md").symlink_to(tmp_path / "fantasma")  # link quebrado ocupa o nome
    r = _rodar(script, casa, "restaurar", str(tmp_path / "m"), "--home", str(nova))
    assert r.returncode == 6 and "NÃO foram restaurados" in r.stderr
    assert not (externo / "SKILL.md").exists()
    assert not (tmp_path / "fantasma").exists()
    assert (nova / ".claude/skills/so-no-cliente/SKILL.md").read_text() == "so existe aqui"


@posix
def test_restaurar_com_a_raiz_da_configuracao_sendo_link_nao_escreve_nada_e_avisa(script, casa, tmp_path):
    assert _rodar(script, casa, "montar", str(tmp_path / "m")).returncode == 0
    nova = tmp_path / "nova"
    dotfiles = tmp_path / "dotfiles"
    dotfiles.mkdir()
    (nova / ".config").mkdir(parents=True)
    (nova / ".config/koine").symlink_to(dotfiles)
    r = _rodar(script, casa, "restaurar", str(tmp_path / "m"), "--home", str(nova))
    assert r.returncode == 6, r.stdout
    assert list(dotfiles.iterdir()) == []


@posix
def test_restaurar_olha_os_ancestrais_e_nao_so_o_proprio_destino(script, casa, tmp_path):
    assert _rodar(script, casa, "montar", str(tmp_path / "m")).returncode == 0
    nova = tmp_path / "nova"
    externo = tmp_path / "externo-escopos"
    externo.mkdir()
    (nova / ".config/koine").mkdir(parents=True)
    (nova / ".config/koine/escopos").symlink_to(externo)  # escopos/sub/deep.md passa por este link
    r = _rodar(script, casa, "restaurar", str(tmp_path / "m"), "--home", str(nova))
    assert r.returncode == 6
    assert list(externo.iterdir()) == []


@posix
@pytest.mark.parametrize("nome", ["daemon-keypair.json", "server-id", "local-credential"])
def test_restaurar_recusa_se_qualquer_arquivo_de_identidade_difere(script, casa, tmp_path, nome):
    assert _rodar(script, casa, "montar", str(tmp_path / "m")).returncode == 0
    nova = tmp_path / "nova"
    (nova / ".paseo").mkdir(parents=True)
    (nova / ".paseo" / nome).write_text("OUTRO")
    r = _rodar(script, casa, "restaurar", str(tmp_path / "m"), "--home", str(nova))
    assert r.returncode == 4 and nome in r.stderr
    assert not (nova / ".config").exists()


@posix
def test_restaurar_mantem_o_banco_do_paseo_quando_a_identidade_e_a_mesma(script, casa, tmp_path):
    vivo = _banco_vivo(casa)
    try:
        assert _rodar(script, casa, "montar", str(tmp_path / "m")).returncode == 0
    finally:
        vivo.close()
    nova = tmp_path / "nova"
    assert _rodar(script, casa, "restaurar", str(tmp_path / "m"), "--home", str(nova)).returncode == 0
    c = sqlite3.connect(nova / ".paseo/paseo.db")
    c.execute("insert into t values(999)")
    c.commit()
    c.close()  # o Paseo desta máquina seguiu gravando: o banco dela difere do backup
    (nova / ".config/koine/u.md").unlink()  # e a pessoa perdeu a configuração do Koine
    r = _rodar(script, casa, "restaurar", str(tmp_path / "m"), "--home", str(nova))
    assert r.returncode == 0, r.stderr
    assert "mantido o banco do Paseo desta máquina" in r.stdout
    assert _linhas(nova / ".paseo/paseo.db") == 151
    assert (nova / ".config/koine/u.md").read_text() == "usuario"


@posix
def test_restaurar_sem_home_usa_o_paseo_home_do_ambiente(script, casa, tmp_path):
    assert _rodar(script, casa, "montar", str(tmp_path / "m")).returncode == 0
    nova = tmp_path / "nova"
    nova.mkdir()
    deslocado = tmp_path / "paseo-deslocado"
    r = _rodar(script, nova, "restaurar", str(tmp_path / "m"), PASEO_HOME=str(deslocado))
    assert r.returncode == 0, r.stderr
    assert (deslocado / "server-id").read_text() == "srv_sintetico"
    assert not (nova / ".paseo").exists()


@posix
def test_restaurar_fecha_a_permissao_da_identidade(script, casa, tmp_path):
    assert _rodar(script, casa, "montar", str(tmp_path / "m")).returncode == 0
    for nome in ("daemon-keypair.json", "server-id", "local-credential"):
        os.chmod(tmp_path / "m/paseo" / nome, 0o644)  # como o rclone devolve
    nova = tmp_path / "nova"
    assert _rodar(script, casa, "restaurar", str(tmp_path / "m"), "--home", str(nova)).returncode == 0
    for nome in ("daemon-keypair.json", "server-id", "local-credential"):
        assert stat.S_IMODE(os.stat(nova / ".paseo" / nome).st_mode) == 0o600


# ---- bak ---------------------------------------------------------------------------------

def _baks(casa):
    """Estado em que as duas réguas discordam: `.bak` é a mais nova pela data e a mais antiga pelo
    sufixo; `.bak.5` é o contrário."""
    cfg = casa / ".config/koine"
    base = time.time()
    for i, suf in enumerate(["", ".1", ".2", ".3", ".4", ".5"]):
        p = cfg / f"u.md.bak{suf}"
        p.write_text(f"bak{suf}")
        os.utime(p, (base - 10 * 86400 + i * 3600,) * 2)
    os.utime(cfg / "u.md.bak", (base,) * 2)
    os.utime(cfg / "u.md.bak.5", (base - 90 * 86400,) * 2)
    for dia in ["-20260101", "-20260102", "-20260103", "-20260104"]:
        p = cfg / f"u.md.bak{dia}"
        p.write_text("datado")
        os.utime(p, (base - 200 * 86400,) * 2)
    (cfg / "ambiente.md.bak").write_text("de outro arquivo")
    os.utime(cfg / "ambiente.md.bak", (base - 300 * 86400,) * 2)  # velha: se o script a confundir com a do usuário, apaga
    (cfg / "aliases.json.bak").write_text("de outro arquivo")
    (casa / ".paseo/config.json.bak-20261018").write_text("do paseo")
    return cfg


def _restam(cfg):
    return sorted(p.name for p in cfg.iterdir() if ".bak" in p.name)


@posix
def test_bak_sem_apagar_so_simula(script, casa):
    cfg = _baks(casa)
    antes = _restam(cfg)
    r = _rodar(script, casa, "bak")
    assert r.returncode == 0 and "apagaria" in r.stdout and "apagando" not in r.stdout
    assert _restam(cfg) == antes


@posix
def test_bak_so_apaga_o_que_e_velho_pelas_duas_reguas_e_so_do_arquivo_do_usuario(script, casa):
    cfg = _baks(casa)
    r = _rodar(script, casa, "bak", "--apagar")
    assert r.returncode == 0, r.stderr
    assert _restam(cfg) == sorted([
        "u.md.bak", "u.md.bak.3", "u.md.bak.4", "u.md.bak.5",     # 3 maiores sufixos, mais as 3 mais novas pela data
        "u.md.bak-20260102", "u.md.bak-20260103", "u.md.bak-20260104",
        "ambiente.md.bak", "aliases.json.bak",                      # de outros arquivos: intocados
    ])
    assert (casa / ".paseo/config.json.bak-20261018").exists()     # do Paseo: fora do alcance
    assert (cfg / "u.md").read_text() == "usuario"


@posix
def test_bak_segunda_limpeza_nao_apaga_a_copia_nova_que_reaproveitou_o_nome(script, casa):
    cfg = _baks(casa)
    assert _rodar(script, casa, "bak", "--apagar").returncode == 0
    (cfg / "u.md.bak.1").write_text("NOVA")  # o Koine grava no primeiro nome livre, que a limpeza liberou
    assert _rodar(script, casa, "bak", "--apagar").returncode == 0
    assert (cfg / "u.md.bak.1").read_text() == "NOVA"


@posix
def test_bak_com_datas_empatadas_desempata_pelo_nome(script, casa):
    cfg = casa / ".config/koine"
    base = time.time()
    for i in range(12):
        p = cfg / ("u.md.bak" + ("" if i == 0 else f".{i}"))
        p.write_text(f"bak{i}")
        os.utime(p, (base,) * 2)  # todas na mesma data
    assert _rodar(script, casa, "bak", "--apagar").returncode == 0
    assert _restam(cfg) == sorted(f"u.md.bak.{i}" for i in (7, 8, 9, 10, 11))


@posix
def test_bak_recusa_quando_nao_ha_um_unico_arquivo_do_usuario(script, casa):
    (casa / ".config/koine/outro.md").write_text("x")
    assert _rodar(script, casa, "bak", "--apagar").returncode == 2
