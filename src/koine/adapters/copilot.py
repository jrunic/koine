import os

from koine import cache, render, shell
from koine import paseo as _paseo
from koine.contexto import ContextoMontado
from koine.lancamento import Lancamento

# Arquivo do Copilot na pasta do usuário — hoje só no `koine gerar`. No
# launch a pasta não recebe nada: o bundle entrega tudo.
ARQUIVO = os.path.join(".github", "copilot-instructions.md")
MARCADOR = "<!-- gerado por kn-agente -->"

# Medido em 28/08/2026: usa PowerShell e SO PowerShell no Windows, e nao expoe
# chave para trocar. Onde a politica nega o powershell.exe, nao tem shell.
ACEITA_SHELL = (shell.PWSH, shell.POWERSHELL)

# Rota pelo Paseo, medida em 29/08/2026: mesma forma do claude — o Paseo o
# invoca com `--acp`, do cwd do workspace.
PASEO = _paseo.Rota(extends="copilot")

SEM_ALERTA_DE_PESO = "Nenhuma camada do contexto desta sessão passou da referência de tamanho.\n"


def renderizar(cm: ContextoMontado) -> Lancamento:
    """Porta de harness.Copilot.Renderizar (copilot.go).

    Materializa o bundle em ~/.cache/koine/copilot-bundles/<slot>/, com TODAS
    as camadas em .github/instructions/*.instructions.md. Cria symlink
    <pasta>/.github/copilot-instructions.md → CONTEXTO.md e seta
    COPILOT_CUSTOM_INSTRUCTIONS_DIRS. Bootstrap: usuário + agente + env
    (+ bootstrap.instructions.md se houver CONTEXTO.md); sem symlink.

    O KOINE.md entra aqui desde a v0.7.1: o bundle nunca o levou (herança do
    copilot.go), e sem ele o agente sabia quem é o usuário e em que pasta está,
    mas não sabia o que é o Koine — em 3682 bytes, ~3% do input da sessão.

    O bundle NÃO tem AGENTS.md: medido em 27/08 com discriminante na mesma
    execução, o canal COPILOT_CUSTOM_INSTRUCTIONS_DIRS entrega os
    `*.instructions.md` e ignora o AGENTS.md. Usuário e agente moravam nele —
    isto é, não chegavam à sessão. Arquivo que o cliente não lê só engana quem
    for depurar."""
    bundle = cache.caminho_bundle(
        "copilot-bundles", cache.slot_sessao(cm.pasta_abs, render.agente_de(cm)))
    instr = os.path.join(bundle, ".github", "instructions")
    lanc = Lancamento(
        env_vars={"COPILOT_CUSTOM_INSTRUCTIONS_DIRS": bundle},
        # As raízes NÃO vão para o bundle: aqui ele é diretório de instruções, e
        # tudo que cai nele é CARREGADO no contexto de toda sessão. Alcance se
        # resolve por permissão de leitura, não por cópia (a #863 mediu o custo).
        extra_args=[f"--add-dir={r}" for r in render.raizes_alcancaveis(cm)],
    )

    if cm.usuario_path:
        lanc.arquivos_externos[os.path.join(instr, "usuario.instructions.md")] = \
            render.wrapar_instructions(_ler(cm.usuario_path))
    if cm.koine_path:
        lanc.arquivos_externos[os.path.join(instr, "koine.instructions.md")] = \
            render.wrapar_instructions(_ler(cm.koine_path))
    if cm.ambiente_path:
        lanc.arquivos_externos[os.path.join(instr, "ambiente.instructions.md")] = \
            render.wrapar_instructions(_ler(cm.ambiente_path))
    lanc.arquivos_externos[os.path.join(instr, "agente.instructions.md")] = \
        render.wrapar_instructions(_ler(cm.agente_path))

    # O alerta de peso mora em arquivo PRÓPRIO e é reescrito a CADA sessão (a linha
    # neutra ocupa o lugar quando não há alerta): o cliente carrega todo
    # `*.instructions.md` do diretório e o slot nunca é limpo, então um arquivo que
    # só existisse quando há alerta continuaria carregado depois da destilação.
    lanc.arquivos_externos[os.path.join(instr, "peso.instructions.md")] = \
        render.wrapar_instructions(render.alerta_de_peso(cm) or SEM_ALERTA_DE_PESO)

    if cm.instrucao_path:
        lanc.arquivos_externos[os.path.join(instr, "instrucao.instructions.md")] = \
            render.wrapar_instructions(_ler(cm.instrucao_path))

    # O CONTEXTO.md vai por CONTEÚDO, no bundle. Antes chegava por symlink na
    # pasta do usuário — e symlink na pasta é justamente o que sai de cena.
    if cm.contexto_path:
        # A prosa vai DENTRO do mesmo arquivo, colada ao snapshot: ela diz "o
        # conteúdo ACIMA é um snapshot", e num arquivo separado a palavra perde
        # o referente. Sem ela, o agente edita a cópia e o trabalho da sessão se
        # perde no fechamento (jd-task #706 — faltava desde sempre neste bundle,
        # que é o caminho default deste cliente desde a v0.7.0).
        lanc.arquivos_externos[os.path.join(instr, "contexto.instructions.md")] = \
            render.wrapar_instructions(
                _ler(cm.contexto_path) + "\n\n"
                + render.prosa_sessao(cm, "kn-copilot <agente> .", com_alerta=False))
    if cm.bootstrap:
        return lanc

    if cm.escopo_path:
        lanc.arquivos_externos[os.path.join(instr, "escopo.instructions.md")] = \
            render.wrapar_instructions(_ler(cm.escopo_path))
    for parte in render.secoes_de_indice(cm.indice_paths):
        dom = parte.secao.removeprefix("Referências — ")
        lanc.arquivos_externos[os.path.join(instr, f"kn-indice-{dom}.instructions.md")] = \
            render.wrapar_instructions(parte.conteudo)

    return lanc


def renderizar_para_pasta(cm: ContextoMontado) -> tuple[str, str]:
    """Materialização a pedido, pelo `koine gerar`.

    Chega aqui só pelo `koine gerar`. O **modo skills** — o pacote sem
    Python — nunca alcança este código: quem escreve na pasta lá é a
    `/kn-12-prepara-contexto`, por `@path` e não por snapshot. Medido em
    30/08/2026; o docstring afirmava os dois desde o porte (jd-task #706).

    Aqui o conteúdo vai INLINE: sem wrapper não há
    COPILOT_CUSTOM_INSTRUCTIONS_DIRS para apontar o bundle, e o
    `.github/copilot-instructions.md` é a única via que sobra.
    """
    return ARQUIVO, (MARCADOR + "\n"
                     + render.documento_inline("Sessão Koine — Copilot", cm)
                     + "\n\n" + render.prosa_sessao(cm, "kn-copilot <agente> ."))


def _ler(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()
