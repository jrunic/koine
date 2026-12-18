import sys

from koine import shell
from koine.adapters import claude
from koine.contexto import ContextoMontado


def _isolar_home(monkeypatch, home):
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.delenv("XDG_CACHE_HOME", raising=False)


def _cm(tmp_path, **kw):
    def w(n, t):
        p = str(tmp_path / n)
        with open(p, "w", encoding="utf-8") as f:
            f.write(t)
        return p
    base = dict(usuario_path=w("u.md", "# U\nx"), koine_path=w("k.md", "# K\nx"),
                agente_path=w("hermes.md", "# H\nx"), escopo_path=w("e.md", "# E\nx"),
                indice_paths=[w("kn-indice-tecnologia.md", "# I\nx")],
                contexto_path=w("CONTEXTO.md", "# C\nx"), pasta_abs=str(tmp_path))
    base.update(kw)
    return ContextoMontado(**base)


def _sonda(mapa):
    def s(nome):
        return nome, mapa.get(nome, shell.AUSENTE)
    return s


def test_claude_desliga_o_powershell_tool_quando_a_politica_nega(tmp_path, monkeypatch):
    _isolar_home(monkeypatch, tmp_path / "home")
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(shell, "sondar", _sonda({shell.PWSH: shell.RECUSADO,
                                                 shell.POWERSHELL: shell.RECUSADO,
                                                 shell.BASH: shell.EXECUTOU}))
    lanc = claude.renderizar(_cm(tmp_path))
    assert lanc.env_vars["CLAUDE_CODE_USE_POWERSHELL_TOOL"] == "0"


def test_claude_nao_grava_a_variavel_quando_o_powershell_executa(tmp_path, monkeypatch):
    # O Koine não liga o que está desligado nem opina onde não há problema.
    _isolar_home(monkeypatch, tmp_path / "home")
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(shell, "sondar", _sonda({shell.PWSH: shell.EXECUTOU}))
    lanc = claude.renderizar(_cm(tmp_path))
    assert "CLAUDE_CODE_USE_POWERSHELL_TOOL" not in lanc.env_vars


def test_claude_fora_do_windows_nao_grava_a_variavel(tmp_path, monkeypatch):
    _isolar_home(monkeypatch, tmp_path / "home")
    monkeypatch.setattr(sys, "platform", "darwin")
    lanc = claude.renderizar(_cm(tmp_path))
    assert "CLAUDE_CODE_USE_POWERSHELL_TOOL" not in lanc.env_vars


def test_claude_mantem_a_variavel_que_ja_existia(tmp_path, monkeypatch):
    _isolar_home(monkeypatch, tmp_path / "home")
    monkeypatch.setattr(sys, "platform", "darwin")
    lanc = claude.renderizar(_cm(tmp_path))
    assert lanc.env_vars["CLAUDE_CODE_ADDITIONAL_DIRECTORIES_CLAUDE_MD"] == "1"


import os  # noqa: E402

from koine import memoria_ferramenta  # noqa: E402


def _plantar_memoria(tmp_path):
    d = memoria_ferramenta.diretorio_da_memoria(str(tmp_path))
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "fato.md"), "w", encoding="utf-8") as f:
        f.write("O codinome é ARARA-77.")
    memoria_ferramenta.detectar.cache_clear()


def test_claude_trava_a_memoria_quando_o_projeto_nao_tem(tmp_path, monkeypatch):
    _isolar_home(monkeypatch, tmp_path / "home")
    lanc = claude.renderizar(_cm(tmp_path))
    assert lanc.env_vars["CLAUDE_CODE_DISABLE_AUTO_MEMORY"] == "1"


def test_claude_nao_trava_quando_o_projeto_ja_tem_memoria(tmp_path, monkeypatch):
    # O par do teste acima: mesma pasta, mesmo adapter, só a memória muda.
    _isolar_home(monkeypatch, tmp_path / "home")
    _plantar_memoria(tmp_path)
    lanc = claude.renderizar(_cm(tmp_path))
    assert "CLAUDE_CODE_DISABLE_AUTO_MEMORY" not in lanc.env_vars


def test_claude_nao_trava_quando_o_usuario_desligou_a_trava(tmp_path, monkeypatch):
    _isolar_home(monkeypatch, tmp_path / "home")
    # Nome próprio: o helper `_cm` escreve `u.md` ANTES de aplicar o
    # `usuario_path` recebido, e apagaria o campo se o arquivo se chamasse assim.
    usuario = tmp_path / "usuario-livre.md"
    usuario.write_text("---\ntype: usuario\nmemoria-da-ferramenta: livre\n---\n\n# U\n",
                       encoding="utf-8")
    lanc = claude.renderizar(_cm(tmp_path, usuario_path=str(usuario)))
    assert "CLAUDE_CODE_DISABLE_AUTO_MEMORY" not in lanc.env_vars


def test_a_trava_convive_com_as_outras_variaveis_do_adapter(tmp_path, monkeypatch):
    _isolar_home(monkeypatch, tmp_path / "home")
    lanc = claude.renderizar(_cm(tmp_path))
    assert lanc.env_vars["CLAUDE_CODE_ADDITIONAL_DIRECTORIES_CLAUDE_MD"] == "1"
    assert lanc.env_vars["CLAUDE_CODE_DISABLE_AUTO_MEMORY"] == "1"
