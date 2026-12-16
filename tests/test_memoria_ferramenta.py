import os

from koine import memoria_ferramenta as mf


def test_a_chave_troca_todo_caractere_nao_alfanumerico_por_hifen():
    # Medido em 16/12/2026: `/tmp/koine.med_x y` virou `-tmp-koine-med-x-y`.
    assert mf.chave_do_projeto("/tmp/koine.med_x y") == "-tmp-koine-med-x-y"
    assert mf.chave_do_projeto("/home/ana/meu-projeto") == "-home-ana-meu-projeto"


def test_a_chave_no_windows_segue_a_mesma_regra():
    # Derivada da regra medida; o formato no Windows NÃO foi medido — a célula
    # do gate de bancada (critério 7b) é quem confirma.
    assert mf.chave_do_projeto("C:\\Users\\ana\\proj") == "C--Users-ana-proj"


def test_a_raiz_do_projeto_sobe_ate_o_git(tmp_path):
    (tmp_path / ".git").mkdir()
    sub = tmp_path / "a" / "b"
    sub.mkdir(parents=True)
    assert mf.raiz_do_projeto(str(sub)) == os.path.realpath(str(tmp_path))


def test_a_raiz_aceita_git_que_e_arquivo_de_worktree(tmp_path):
    (tmp_path / ".git").write_text("gitdir: /outro/lugar\n", encoding="utf-8")
    sub = tmp_path / "pasta"
    sub.mkdir()
    assert mf.raiz_do_projeto(str(sub)) == os.path.realpath(str(tmp_path))


def test_sem_git_a_raiz_e_a_propria_pasta(tmp_path):
    pasta = tmp_path / "solta"
    pasta.mkdir()
    assert mf.raiz_do_projeto(str(pasta)) == os.path.realpath(str(pasta))


def test_pasta_aberta_por_symlink_usa_o_caminho_real(tmp_path):
    # O processo do cliente enxerga o diretório corrente pelo caminho resolvido
    # (no macOS, /tmp é symlink para /private/tmp). Medir pelo caminho do atalho
    # daria a chave de um diretório que o cliente não usa.
    real = tmp_path / "real"
    real.mkdir()
    atalho = tmp_path / "atalho"
    os.symlink(real, atalho)
    assert mf.raiz_do_projeto(str(atalho)) == os.path.realpath(str(real))


import json


def _base(monkeypatch, tmp_path):
    base = tmp_path / "cliente"
    base.mkdir(exist_ok=True)
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(base))
    return base


def test_o_diretorio_padrao_fica_sob_projects_da_base(tmp_path, monkeypatch):
    base = _base(monkeypatch, tmp_path)
    pasta = tmp_path / "trab"
    pasta.mkdir()
    esperado = base / "projects" / mf.chave_do_projeto(os.path.realpath(str(pasta))) / "memory"
    assert mf.diretorio_da_memoria(str(pasta)) == str(esperado)


def test_subpasta_de_repositorio_usa_o_diretorio_da_raiz(tmp_path, monkeypatch):
    base = _base(monkeypatch, tmp_path)
    (tmp_path / ".git").mkdir()
    sub = tmp_path / "x" / "y"
    sub.mkdir(parents=True)
    esperado = base / "projects" / mf.chave_do_projeto(os.path.realpath(str(tmp_path))) / "memory"
    assert mf.diretorio_da_memoria(str(sub)) == str(esperado)


def test_o_diretorio_configurado_pelo_usuario_substitui_o_caminho_inteiro(tmp_path, monkeypatch):
    # Medido em 16/12/2026: os arquivos caem DIRETO no diretório configurado,
    # sem subpasta de projeto.
    base = _base(monkeypatch, tmp_path)
    alvo = tmp_path / "minha-memoria"
    (base / "settings.json").write_text(
        json.dumps({"autoMemoryDirectory": str(alvo)}), encoding="utf-8")
    pasta = tmp_path / "trab"
    pasta.mkdir()
    assert mf.diretorio_da_memoria(str(pasta)) == str(alvo)


def test_diretorio_configurado_relativo_ou_invalido_e_ignorado(tmp_path, monkeypatch):
    base = _base(monkeypatch, tmp_path)
    pasta = tmp_path / "trab"
    pasta.mkdir()
    padrao = str(base / "projects" / mf.chave_do_projeto(os.path.realpath(str(pasta))) / "memory")
    for valor in ("relativo/x", "", 7, None):
        (base / "settings.json").write_text(
            json.dumps({"autoMemoryDirectory": valor}), encoding="utf-8")
        assert mf.diretorio_da_memoria(str(pasta)) == padrao
    (base / "settings.json").write_text("{ não é json", encoding="utf-8")
    assert mf.diretorio_da_memoria(str(pasta)) == padrao


def test_o_nome_do_projeto_pode_ser_trocado_pela_variavel_do_cliente(tmp_path, monkeypatch):
    base = _base(monkeypatch, tmp_path)
    monkeypatch.setenv("CLAUDE_CODE_PROJECT_DIR_NAME", "nome-fixo")
    pasta = tmp_path / "trab"
    pasta.mkdir()
    assert mf.diretorio_da_memoria(str(pasta)) == str(base / "projects" / "nome-fixo" / "memory")
