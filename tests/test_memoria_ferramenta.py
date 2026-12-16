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
