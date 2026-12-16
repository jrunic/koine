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


def _plantar(monkeypatch, tmp_path, arquivos):
    """Planta `arquivos` ({nome: conteúdo}) no diretório de memória de `trab`."""
    _base(monkeypatch, tmp_path)
    pasta = tmp_path / "trab"
    pasta.mkdir(exist_ok=True)
    diretorio = mf.diretorio_da_memoria(str(pasta))
    os.makedirs(diretorio, exist_ok=True)
    for nome, texto in arquivos.items():
        with open(os.path.join(diretorio, nome), "w", encoding="utf-8") as f:
            f.write(texto)
    mf.detectar.cache_clear()
    return str(pasta)


def test_diretorio_ausente_nao_tem_memoria(tmp_path, monkeypatch):
    _base(monkeypatch, tmp_path)
    pasta = tmp_path / "trab"
    pasta.mkdir()
    assert mf.detectar(str(pasta)).existe is False


def test_diretorio_vazio_ou_so_com_indice_vazio_nao_tem_memoria(tmp_path, monkeypatch):
    pasta = _plantar(monkeypatch, tmp_path, {})
    assert mf.detectar(pasta).existe is False
    pasta = _plantar(monkeypatch, tmp_path, {"MEMORY.md": "  \n"})
    assert mf.detectar(pasta).existe is False


def test_um_arquivo_de_topico_e_memoria(tmp_path, monkeypatch):
    pasta = _plantar(monkeypatch, tmp_path, {"codinome.md": "O codinome é ARARA-77."})
    m = mf.detectar(pasta)
    assert m.existe is True
    assert [n for n, _ in m.arquivos] == ["codinome.md"]


def test_indice_com_conteudo_conta_mesmo_sem_topicos(tmp_path, monkeypatch):
    pasta = _plantar(monkeypatch, tmp_path, {"MEMORY.md": "- [x](x.md) — algo\n"})
    assert mf.detectar(pasta).existe is True


def test_so_arquivos_markdown_contam(tmp_path, monkeypatch):
    pasta = _plantar(monkeypatch, tmp_path, {"anotacao.txt": "x"})
    assert mf.detectar(pasta).existe is False


def test_a_deteccao_e_memoizada_por_pasta(tmp_path, monkeypatch):
    pasta = _plantar(monkeypatch, tmp_path, {"a.md": "x"})
    primeira = mf.detectar(pasta)
    os.remove(os.path.join(mf.diretorio_da_memoria(pasta), "a.md"))
    # O aviso do lançamento e a trava consultam no mesmo processo e não podem
    # divergir: a segunda consulta devolve o MESMO resultado.
    assert mf.detectar(pasta) is primeira


def _usuario(tmp_path, texto):
    p = tmp_path / "usuario.md"
    p.write_text(texto, encoding="utf-8")
    return str(p)


def test_sem_memoria_e_sem_opt_out_trava_e_nao_avisa(tmp_path, monkeypatch):
    _base(monkeypatch, tmp_path)
    pasta = tmp_path / "trab"
    pasta.mkdir()
    d = mf.avaliar(str(pasta), "")
    assert (d.travar, d.avisar) == (True, False)


def test_com_memoria_nao_trava_e_avisa(tmp_path, monkeypatch):
    pasta = _plantar(monkeypatch, tmp_path, {"a.md": "x"})
    d = mf.avaliar(pasta, "")
    assert (d.travar, d.avisar) == (False, True)
    assert d.memoria.existe is True


def test_usuario_com_a_trava_desligada_nao_trava_e_nao_avisa(tmp_path, monkeypatch):
    # Escolha 1B: o usuário desliga a trava por configuração dele.
    pasta = _plantar(monkeypatch, tmp_path, {"a.md": "x"})
    usuario = _usuario(tmp_path, "---\ntype: usuario\nmemoria-da-ferramenta: livre\n---\n\n# U\n")
    d = mf.avaliar(pasta, usuario)
    assert (d.travar, d.avisar) == (False, False)


def test_valor_desconhecido_no_campo_nao_desliga_a_trava(tmp_path, monkeypatch):
    _base(monkeypatch, tmp_path)
    pasta = tmp_path / "trab"
    pasta.mkdir()
    usuario = _usuario(tmp_path, "---\ntype: usuario\nmemoria-da-ferramenta: talvez\n---\n\n# U\n")
    assert mf.avaliar(str(pasta), usuario).travar is True


def test_arquivo_de_usuario_sem_frontmatter_ou_ausente_nao_quebra(tmp_path, monkeypatch):
    _base(monkeypatch, tmp_path)
    pasta = tmp_path / "trab"
    pasta.mkdir()
    sem_fm = _usuario(tmp_path, "# só texto\n")
    assert mf.avaliar(str(pasta), sem_fm).travar is True
    assert mf.avaliar(str(pasta), str(tmp_path / "nao-existe.md")).travar is True


def test_sem_pasta_trava_sem_detectar(tmp_path, monkeypatch):
    # `ContextoMontado` montado à mão (teste, chamador futuro) não tem pasta; a
    # detecção a partir de "" olharia o diretório corrente, que não é do usuário.
    _base(monkeypatch, tmp_path)
    d = mf.avaliar("", "")
    assert (d.travar, d.avisar, d.memoria) == (True, False, None)


def test_a_chave_conta_unidades_utf16_como_o_cliente():
    # Medido no Windows em 16/12/2026 com o cliente real: letra acentuada e CJK
    # viram um hífen cada, mas um emoji (fora do plano básico do Unicode, par
    # substituto em UTF-16) vira DOIS. A regra do cliente é por unidade UTF-16.
    assert mf.chave_do_projeto("/x/ação") == "-x-a--o"
    assert mf.chave_do_projeto("/x/中文") == "-x---"
    assert mf.chave_do_projeto("/x/\U0001F600") == "-x---"
