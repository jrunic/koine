import argparse
import os
import pathlib
import platform
import shutil
import subprocess
import sys

from koine import (
    adapters,
    agente as _agente,
    atualizar as _atualizar,
    bootstrap as _bootstrap,
    canonica,
    conflito,
    contexto,
    escrita,
    estoque,
    ficha,
    frontmatter,
    habilidade_usuario as _habilidade_usuario,
    indice,
    instantaneo as _instantaneo,
    instalar as _instalar,
    launch,
    memoria_ferramenta,
    mensagens,
    paseo,
    paseo_diagnostico,
    pasta as pasta_mod,
    pathenv,
    paths,
    prerequisitos,
    saida as _saida,
    schema,
    skills,
    validar as _validar,
    wrappers,
)
from koine._version import __version__

SUBCOMANDOS = {"versao", "instalar", "instalar-habilidades", "instalar-wrappers",
               "gerar", "mostrar", "validar", "atualizar", "definir-agente",
               "criar-habilidade", "trocar",
               "paseo-info", "paseo-doctor", "paseo-configurar",
               "paseo-provider", "paseo-workspace"}


def main(argv: list[str] | None = None) -> int:
    # Antes de qualquer print: num stdout não-console do Windows o encoding é
    # cp1252, e o primeiro símbolo das mensagens abortaria o comando.
    _saida.preparar(sys.stdout, sys.stderr)
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        print("uso: koine <cliente|subcomando> ...\n"
              "subcomandos: instalar, instalar-habilidades, gerar, mostrar, "
              "validar, atualizar, trocar, paseo-info, paseo-doctor, "
              "paseo-configurar, paseo-provider, paseo-workspace, versao",
              file=sys.stderr)
        return 2

    primeiro = argv[0]
    if primeiro in SUBCOMANDOS:
        if primeiro == "versao":
            print(f"koine {__version__}")
            return 0
        if primeiro == "instalar":
            return _cmd_instalar(argv[1:])
        if primeiro == "instalar-habilidades":
            return _cmd_instalar_habilidades(argv[1:])
        if primeiro == "instalar-wrappers":
            return _cmd_instalar_wrappers(argv[1:])
        if primeiro == "gerar":
            return _cmd_gerar(argv[1:])
        if primeiro == "mostrar":
            return _cmd_mostrar(argv[1:])
        if primeiro == "validar":
            return _cmd_validar(argv[1:])
        if primeiro == "atualizar":
            return _cmd_atualizar(argv[1:])
        if primeiro == "definir-agente":
            return _cmd_definir_agente(argv[1:])
        if primeiro == "criar-habilidade":
            return _cmd_criar_habilidade(argv[1:])
        if primeiro == "trocar":
            return _cmd_trocar(argv[1:])
        if primeiro == "paseo-info":
            return _cmd_paseo_info(argv[1:])
        if primeiro == "paseo-doctor":
            return _cmd_paseo_doctor(argv[1:])
        if primeiro == "paseo-configurar":
            return _cmd_paseo_configurar(argv[1:])
        if primeiro == "paseo-provider":
            return _cmd_paseo_provider(argv[1:])
        if primeiro == "paseo-workspace":
            return _cmd_paseo_workspace(argv[1:])
    if primeiro in adapters.REGISTRY:
        return _rodar_cliente(primeiro, argv[1:])

    print(f"desconhecido: {primeiro}", file=sys.stderr)
    return 2


def _cmd_instalar(args: list[str]) -> int:
    p = argparse.ArgumentParser(prog="koine instalar")
    p.add_argument("--vault", default=None)
    p.add_argument("--bin", default=None)
    p.add_argument("--pyz", default=None)
    p.add_argument("--force", action="store_true")
    p.add_argument("--para", default=None,
                   help="harness para instalar as skills; `todos` instala em "
                        "todos os detectados e `nenhum` pula a etapa")
    # O modo era INFERIDO por isatty. Inferência é o que trava automação rodada
    # de dentro de um terminal: o comando para num prompt e fica pendurado sem
    # erro. A flag decide, o terminal não.
    p.add_argument("--nao-interativo", action="store_true",
                   help="não pergunta nada; usa os defaults de cada decisão")
    p.add_argument("--pasta-canonica", default=None,
                   help="pasta canônica para as sessões com o Hermes (default: ~/koine)")
    p.add_argument("--contexto-canonico", choices=("preservar", "sobrescrever"),
                   default=None,
                   help="o que fazer com um CONTEXTO.md divergente na pasta canônica")
    ns = p.parse_args(args)

    if ns.para and ns.para not in ("todos", "nenhum") and ns.para not in skills.HARNESS_SKILLS:
        print(mensagens.harness_desconhecido(ns.para, sorted(skills.HARNESS_SKILLS)),
              file=sys.stderr)
        return 1

    vault_src = ns.vault or _localizar_vault()
    trocas, preservados = _instalar.extrair(vault_src, __version__, force=ns.force)
    for dest, bak in trocas:
        print(f"~ {os.path.basename(dest)} atualizado — sua versão anterior em {bak}")
    if preservados and not ns.force:
        print("Arquivos seus preservados (use --force para sobrescrever):")
        for d in preservados:
            print("  !", d)
    bindir = ns.bin or _bin_padrao()
    pyz = ns.pyz or _pyz_padrao()
    # sys.executable = interpretador que rodou `instalar` (>=3.10 garantido);
    # bakear absoluto no wrapper evita `python3` puro pegar um Python antigo.
    wrappers.gerar(bindir, pyz, sys.executable)
    if sys.platform == "win32":
        # A pasta entra no PATH DEPOIS de existir e ter os wrappers: PATH
        # apontando para pasta vazia é pior que PATH sem a pasta.
        _status_path = pathenv.garantir(bindir)
        print(mensagens.path_resultado(_status_path, bindir, pathenv.na_sessao(bindir)),
              end="")
    # espelha term.IsTerminal(stdin) do Go (instalar.go:61) — e a flag vence
    interativo = sys.stdin.isatty() and not ns.nao_interativo
    pasta_canonica = canonica.configurar(vault_src, interativo=interativo,
                                         pasta_escolhida=ns.pasta_canonica or "",
                                         contexto=ns.contexto_canonico or "")
    try:
        _instalar_com_deteccao(ns.para, interativo)
    except (OSError, ValueError) as e:
        # degradação graciosa, instalar.go:68-70 — skills falhando não aborta
        print(f"aviso: skills: {e}", file=sys.stderr)
    nome = _agente.migrar_default_inequivoco(paths.config_dir())
    if nome:
        print(f"✓ agente-default: {nome} (o único agente que você tem — gravado automaticamente)")
    print("Instalação concluída.")
    _onboarding_paseo_se_aplicavel(pasta_canonica)
    if sys.platform == "win32":
        # Informacional, sempre: o problema aparece na primeira sessão, e a
        # instalação é onde o usuário ainda está prestando atenção. Não bloqueia
        # e não pergunta — relatório que trava o install é pior que nenhum.
        achados = prerequisitos.avaliar(skills.detectar_harnesses(),
                                        arquitetura=platform.machine(),
                                        pasta_codex=prerequisitos.codex_dir())
        print(mensagens.relatorio_prerequisitos(achados, platform.machine()), end="")
    # mensagem final SEMPRE imprime, mesmo com skills falhando (instalar.go:72-83)
    print(mensagens.final_instalar(), end="")
    return 0


def _modulo_app_desktop():
    """Módulo de controle do app desktop do Paseo, escolhido pela
    plataforma — None em qualquer SO sem mecanismo medido (ex.: Linux), e
    o chamador decide não seguir com a etapa. Os dois módulos expõem a
    MESMA interface pública (esta_rodando/encerrar/abrir); só `paseo_app.
    aguardar_daemon` é compartilhado direto, por já ser agnóstico de
    plataforma (spec 20260925-spec-koine-onboarding-paseo-windows.md)."""
    if sys.platform == "darwin":
        from koine import paseo_app
        return paseo_app
    if sys.platform == "win32":
        from koine import paseo_app_windows
        return paseo_app_windows
    return None


def _onboarding_paseo_se_aplicavel(pasta_canonica: str) -> None:
    """Conduz a sequência de onboarding via Paseo quando a máquina tem
    harness Paseo-compatível, o binário do Paseo presente, e a plataforma
    tem mecanismo medido de controle do app desktop. Silenciosa e sem
    efeito quando não se aplica — koine instalar continua idêntico ao de
    hoje para quem não usa Paseo.

    Ordem fixada pela revisão dev-10 da spec (22/09/2026): escrever config
    (arquivo, sem exigir o daemon) → checagem ISOLADA de PATH (não o doctor
    completo, que reprova por depender do daemon antes de ele subir) →
    encerrar/reabrir só se a config mudou de fato → abrir → esperar o
    daemon → criar projeto/workspace canônico (só agora, com o daemon de
    pé) → doctor completo, informacional.

    Despacho por plataforma (spec 20260925-spec-koine-onboarding-paseo-
    windows.md, superando o gate `darwin`-only original): `_modulo_app_
    desktop()` escolhe o módulo certo (macOS ou Windows) por `sys.
    platform`; qualquer outro SO (ex.: Linux) sai sem efeito, como sempre.

    Desfecho da recusa Windows (spec, corrigido pela revisão dev-10 do
    PLANO, achado 1, 25/09/2026): no ramo Windows, o campo `desktopManaged`
    é lido AQUI, antes de sequer chamar `encerrar()` — se não vier `True`,
    a sequência AVISA E SEGUE (não aborta): o app permanece rodando
    intocado, `esta_rodando()` já é True logo adiante (pula `abrir()`), e o
    resto da sequência (aguardar daemon, criar workspace, doctor) continua
    normalmente. Só um `encerrar()` chamado de fato e que falha em
    CONFIRMAR o fechamento (estado ambíguo) aborta — esse caso já era
    tratado assim para o macOS e continua sendo.
    """
    app_mod = _modulo_app_desktop()
    if app_mod is None:
        return

    from koine import paseo, paseo_app, paseo_configurar, paseo_diagnostico as pd
    from koine import paseo_provider, paseo_workspace, skills as _skills

    harness_paseo = set(_skills.detectar_harnesses()) & set(paseo.com_rota())
    if not harness_paseo:
        return
    v_path = pd.verificar_executaveis()
    if v_path.situacao == pd.ERRO:
        return  # Paseo não instalado nesta máquina — nada a fazer

    print("\nPaseo detectado — configurando acesso remoto:")
    r_config = paseo_configurar.aplicar()
    r_provider = paseo_provider.aplicar()
    config_mudou = bool(r_config.alteracoes) or any(
        e.acao != "inalterado" for e in r_provider.entries)

    if v_path.situacao == pd.AVISO:
        print(f"aviso: {v_path.mensagem}", file=sys.stderr)

    if config_mudou and app_mod.esta_rodando():
        if sys.platform == "win32" and pd.desktop_managed() is not True:
            print("  aviso: o Paseo está aberto e não afirma gerenciar o "
                 "daemon sozinho (desktopManaged=false) — não vou fechá-lo "
                 "automaticamente. A configuração nova só entra em vigor "
                 "no próximo fechamento manual do Paseo.", file=sys.stderr)
        else:
            print("  Reiniciando o Paseo para aplicar a configuração nova...")
            if not app_mod.encerrar():
                print("  aviso: não consegui confirmar o encerramento do "
                     "Paseo — feche manualmente e abra de novo.",
                     file=sys.stderr)
                return

    if not app_mod.esta_rodando():
        if not app_mod.abrir():
            print("  aviso: não consegui abrir o Paseo — abra manualmente.",
                 file=sys.stderr)
            return
    if not paseo_app.aguardar_daemon():
        print("  aviso: o Paseo não respondeu a tempo — abra manualmente e "
             "rode `koine paseo-doctor`.", file=sys.stderr)
        return

    try:
        resultado = paseo_workspace.garantir(pasta_canonica, titulo="Koine")
    except paseo_workspace.PaseoIndisponivel as e:
        print(f"  aviso: {e} — rode `koine paseo-workspace {pasta_canonica} "
             f"--titulo Koine` manualmente depois.", file=sys.stderr)
        return
    print(f"  ✓ workspace do Paseo pronto ({resultado['acao']}) — "
         f"abra o app e continue por lá com /kn-01.")

    verificacoes = pd.diagnosticar()
    erros = [v for v in verificacoes if v.situacao == pd.ERRO]
    if erros:
        print(f"  aviso: `koine paseo-doctor` achou {len(erros)} problema(s) — "
             "rode `koine paseo-doctor` para o detalhe.", file=sys.stderr)


def _instalar_com_deteccao(para: str | None, interativo: bool) -> None:
    """Porta de instalarComDeteccao (instalar.go:91-124): detecta harnesses no
    PATH e instala skills com confirmação. `para` dado → instala sem prompt;
    não-interativo → apenas informa."""
    print("\nInstalando skills de harness:")
    if para == "nenhum":
        print("  → Pulado por --para nenhum.")
        return
    if para and para != "todos":
        _instalar_skills_e_imprimir(para, __version__)
        return
    detectados = skills.detectar_harnesses()
    if para == "todos":
        if not detectados:
            print(mensagens.orientativa_sem_harness(), end="")
            return
        for h in detectados:
            try:
                _instalar_skills_e_imprimir(h, __version__)
            except (OSError, ValueError) as e:
                print(f"  aviso: {e}", file=sys.stderr)
        return
    if not detectados:
        print(mensagens.orientativa_sem_harness(), end="")
        return
    if not interativo:
        print("  Detectados:", ", ".join(detectados))
        print("  → Modo não-interativo. Para instalar skills: koine instalar-habilidades --para=<harness>")
        return
    for h in detectados:
        print(f"  {h} detectado → instalar skills kn-*? [S/n]: ", end="", flush=True)
        resp = sys.stdin.readline().strip().lower()
        if resp in ("", "s"):
            try:
                _instalar_skills_e_imprimir(h, __version__)
            except (OSError, ValueError) as e:
                print(f"  aviso: {e}", file=sys.stderr)  # instalar.go:116-118
        else:
            print(f"  → Pulado. Para instalar depois: koine instalar-habilidades --para={h}")


def _instalar_skills_e_imprimir(h: str, versao: str) -> None:
    # espelha instalarEImprimir (instalar_habilidades.go:150-167), com a
    # política nova: divergente é atualizado e o backup é anunciado.
    criadas, existentes, atualizadas = skills.instalar_habilidades_detalhado(h, versao)
    home = str(pathlib.Path.home())
    print(f"  Skills para {h} ({os.path.join(home, *skills.HARNESS_SKILLS[h].split('/'))}):")
    for n in criadas:
        print(f"    + {n}")
    for n in existentes:
        print(f"    = {n}")
    for n, bak in atualizadas:
        print(f"    ~ {n} atualizada — sua versão anterior em {bak}")
    if not criadas and not existentes and not atualizadas:
        print("    (nenhuma skill kn-* encontrada em vault)")


def _cmd_trocar(args: list[str]) -> int:
    """`koine trocar preparar ALVO PASTA --tipo T` e `koine trocar aplicar PASTA`:
    a troca de um arquivo de contexto pelo destilado, com cópia do original."""
    from koine import troca
    if not args or args[0] not in ("preparar", "aplicar"):
        print("uso: koine trocar preparar <arquivo> <pasta-de-auditoria> --tipo "
              "<contexto|usuario|agente|ambiente>\n     koine trocar aplicar <pasta-de-auditoria>",
              file=sys.stderr)
        return 2
    p = argparse.ArgumentParser(prog=f"koine trocar {args[0]}")
    if args[0] == "preparar":
        p.add_argument("arquivo")
        p.add_argument("pasta")
        p.add_argument("--tipo", required=True, choices=troca.TIPOS)
        ns = p.parse_args(args[1:])
        return troca.preparar(ns.arquivo, ns.pasta, ns.tipo)
    p.add_argument("pasta")
    ns = p.parse_args(args[1:])
    return troca.aplicar(ns.pasta)


def _cmd_definir_agente(args: list[str]) -> int:
    p = argparse.ArgumentParser(prog="koine definir-agente")
    p.add_argument("nome")
    p.add_argument("pasta", nargs="?", default="")
    p.add_argument("--default", action="store_true",
                   help="grava como agente default do usuário, em vez da pasta")
    ns = p.parse_args(args)

    if ns.default:
        alvo = contexto._achar_usuario_opcional(paths.config_dir())
        campo = _agente.CAMPO_DEFAULT
        if not alvo:
            print("Erro: não encontrei o seu arquivo de usuário em "
                  f"{paths.config_dir()} — rode `koine instalar` e "
                  "`/kn-01-recebe-usuario` primeiro.", file=sys.stderr)
            return 1
    else:
        try:
            alvo = os.path.join(pasta_mod.resolver(ns.pasta), "CONTEXTO.md")
        except pasta_mod.ResolucaoErro as e:   # o launch já captura; herdar
            print(str(e), file=sys.stderr)
            return 1
        campo = _agente.CAMPO_PASTA

    if ficha.definir_campo_arquivo(alvo, campo, ns.nome):
        print(f"{campo}: {ns.nome} → {alvo}")
        return 0
    # o mecanismo não escreve em três casos, e cada um tem conselho próprio
    print(f"Nada a gravar em {alvo}. Ou o valor já era esse, ou o arquivo não "
          "tem ficha (o bloco `---` no topo), ou está somente-leitura.",
          file=sys.stderr)
    return 1


def _cmd_criar_habilidade(args: list[str]) -> int:
    p = argparse.ArgumentParser(prog="koine criar-habilidade")
    p.add_argument("nome")
    p.add_argument("--descricao", required=True)
    p.add_argument("--corpo", required=True,
                   help="caminho de um arquivo com o corpo (sem frontmatter) da skill")
    ns = p.parse_args(args)

    try:
        with open(ns.corpo, encoding="utf-8") as f:
            corpo = f.read()
    except OSError as e:
        print(f"Erro: não consegui ler {ns.corpo!r}: {e}", file=sys.stderr)
        return 1

    try:
        caminho = _habilidade_usuario.criar(ns.nome, ns.descricao, corpo)
    except ValueError as e:
        print(f"Erro: {e}", file=sys.stderr)
        return 1

    print(f"Skill criada em {caminho}")
    harnesses = skills.detectar_harnesses()
    if not harnesses:
        print("  (nenhum harness detectado nesta máquina — a skill fica "
              "disponível quando um cliente IA compatível for instalado)")
        return 0
    criadas, atualizadas, ignoradas = _habilidade_usuario.distribuir(ns.nome, harnesses)
    for h in criadas:
        print(f"  + {h}")
    for h in atualizadas:
        print(f"  ~ {h} (versão anterior guardada em cache)")
    for h in ignoradas:
        print(f"  aviso: {h} já tem uma skill '{ns.nome}' que não é do Koine "
              "— não sobrescrita", file=sys.stderr)
    return 0


def _cmd_instalar_wrappers(args: list[str]) -> int:
    """Só os wrappers, nada mais — irmão do `instalar-habilidades`.

    Existe para o `atualizar` poder DELEGAR a geração ao artefato que está
    entrando. A lista de wrappers é a do código que a monta, e o `aplicar` roda
    no processo do pyz ANTIGO: sem esta porta, wrapper introduzido por uma
    release nunca nasce num upgrade (jd-task #749).

    Chamar `instalar` inteiro no lugar seria errado: ele aplica a política
    não-destrutiva sobre o vault que o `atualizar` acabou de escrever com a
    política dele, e faria perguntas.
    """
    p = argparse.ArgumentParser(prog="koine instalar-wrappers")
    p.add_argument("--bin", default=None)
    p.add_argument("--pyz", default=None)
    ns = p.parse_args(args)
    criados = wrappers.gerar(ns.bin or _bin_padrao(), ns.pyz or _pyz_padrao(),
                             sys.executable)
    for c in criados:
        print(f"  + {os.path.basename(c)}")
    return 0


def _cmd_instalar_habilidades(args: list[str]) -> int:
    p = argparse.ArgumentParser(prog="koine instalar-habilidades")
    p.add_argument("--para", required=True)
    p.add_argument("--force", action="store_true",
                   help="não é mais necessário: skill divergente já é atualizada")
    ns = p.parse_args(args)
    if ns.force:
        # aceita em vez de recusar: era o único jeito de atualizar skill, e
        # quem a tem no dedo receberia `unrecognized arguments` justamente no
        # comando que roda para se atualizar. Avisa — não é no-op silencioso.
        print("aviso: --force não é mais necessário — skill divergente já é "
              "atualizada, com a sua versão guardada no cache.", file=sys.stderr)
    atualizadas = skills.instalar_habilidades(ns.para, __version__)
    for n, bak in atualizadas:
        print(f"~ {n} atualizada — sua versão anterior em {bak}")
    print(f"Skills instaladas para {ns.para}.")
    return 0


def _localizar_vault() -> str:
    # 1. ao lado do argv0/pyz (payload de distribuição)
    base = os.path.dirname(os.path.abspath(sys.argv[0]))
    for cand in (os.path.join(base, "vault"), os.path.join(base, ".koine-bootstrap")):
        if os.path.isdir(cand):
            return cand
    # 2. dev: repo vault/ relativo a este arquivo (src/koine/cli.py → ../../vault)
    repo_vault = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "vault"))
    if os.path.isdir(repo_vault):
        return repo_vault
    raise SystemExit("vault não encontrado; use --vault <path>")


def _bin_padrao() -> str:
    return os.path.join(str(pathlib.Path.home()), ".local", "bin")


def _pyz_padrao() -> str:
    return os.path.abspath(sys.argv[0])


def _montar_cm(agente: str, pasta: str,
               canal: bool = False) -> contexto.ContextoMontado:
    ctx_path = os.path.join(pasta, "CONTEXTO.md")
    fm, _ = frontmatter.ler_arquivo(ctx_path, normalizar_disco=True)
    # bootstrap e pasta incompleta não têm escopo nem índices; resolver trata os ramos.
    if not fm.get("bootstrap") and fm.get("escopo"):
        try:
            # índices antes do render (o adapter os referencia)
            escopo_fm, _ = frontmatter.ler_arquivo(
                contexto.resolver_escopo_path(paths.config_dir(), fm["escopo"]),
                normalizar_disco=True)
        except contexto.EscopoNaoEncontrado:
            # Sem cadastro não há pasta de referências, e portanto não há índice
            # a gerar. Quem decide a política é `resolver`, logo abaixo: no
            # terminal ele levanta de novo, com a lista; no canal devolve a
            # sessão de bootstrap. Engolir aqui sem reencaminhar seria o silêncio.
            if not canal:
                raise
        else:
            _res = paths.resolver_tagged_detalhado(
                schema.Escopo.from_fm(escopo_fm).pasta_referencias)
            refs = _res.caminho
            if _res.divergiu:
                # Ponto único de aviso: `contexto.resolver` também resolve, e
                # avisar nos dois daria a linha em dobro na mesma sessão.
                print(mensagens.known_folder_redirecionada(_res.concatenado, refs),
                      file=sys.stderr)
            try:
                indice.gerar(refs, fm.get("dominios", []))
            except OSError as e:
                # `indice.gerar` ESCREVE na pasta-referências a cada launch, e
                # ela pode estar num lugar que este processo não alcança:
                # OneDrive com Known Folder Move, unidade virtual por sessão,
                # arquivo em nuvem sem hidratar. Antes isso subia como traceback
                # e a sessão não abria (jd-task #761, medido em produção).
                #
                # Degrada: perder o índice atrapalha, traceback impede de
                # trabalhar. E vale nos DOIS canais — no terminal também há
                # alguém que prefere sessão sem índice a um stack trace.
                #
                # Os `indice_paths` do `cm` seguem apontando para o disco: se
                # houver índice de uma sessão anterior, ele é usado, VELHO. É
                # deliberado — existente-mas-velho é melhor que nada, e o aviso
                # abaixo é o que impede que passe despercebido.
                print(mensagens.indice_nao_gerado(refs, e), file=sys.stderr)
    cm = contexto.resolver(agente, pasta, canal=canal)
    cm.pasta_abs = pasta
    return cm


def _materializar(lanc, pasta: str) -> None:
    """Materializa um Lancamento: working dir → externos → symlinks."""
    for rel, conteudo in lanc.arquivos_working_dir.items():
        p = os.path.join(pasta, rel)
        os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
        conflito.resolver_arquivo_conflito(p)  # symlink/diretório → ConflitoErro
        with open(p, "w", encoding="utf-8") as f:
            f.write(conteudo)
    for absp, conteudo in lanc.arquivos_externos.items():
        os.makedirs(os.path.dirname(absp), exist_ok=True)
        with open(absp, "w", encoding="utf-8") as f:
            f.write(conteudo)
    for link, alvo in lanc.symlinks.items():
        os.makedirs(os.path.dirname(link), exist_ok=True)
        conflito.resolver_symlink_conflito(link, alvo)  # no-op/backup/ConflitoErro
        if os.path.islink(link):
            os.remove(link)  # só chega aqui se alvo correto (no-op) — recriar é idempotente
        _criar_symlink(link, alvo)


def _criar_symlink(link: str, alvo: str) -> None:
    try:
        os.symlink(alvo, link)
    except OSError:
        if sys.platform != "win32":
            raise
        shutil.copyfile(alvo, link)  # Windows sem Developer Mode: cópia regenerada por sessão


def _e_pasta_referencias(alvo: str) -> bool:
    """A pasta tem índice gerado por nós, logo é pasta-referências de algum escopo."""
    try:
        return any(f.startswith("kn-indice-") and f.endswith(".md")
                   for f in os.listdir(alvo))
    except OSError:
        return False


def _cmd_validar(args: list[str]) -> int:
    """Varre o frontmatter da config do usuário e da pasta dada (default: a
    atual). Sem `--corrigir`, não escreve nada. Sai 1 quando sobra algo a
    corrigir — serve de gate em script.

    `--todas` desliga o resumo das `description` longas: num catálogo maduro elas
    são a maioria dos achados, e o relatório resume para continuar acionável."""
    cfg = paths.config_dir()
    alvos = [a for a in args if not a.startswith("-")] or [os.getcwd()]
    # a pasta-referências do escopo mora fora da config e é onde vivem as
    # referências da /kn-11 — varrer só a config deixaria de fora justo elas
    resolvidas = [(a, ) + _validar.refs_do_escopo(a, cfg) for a in alvos]
    refs = [r for _, r, existe in resolvidas if r and existe]
    # Alvo apontado à mão que JÁ é uma pasta-referências conta como indexado: ele
    # se reconhece pelos próprios `kn-indice-*.md`. Sem isso, `koine validar
    # <pasta-referencias>` não acusaria description longa nenhuma, porque a lista
    # do escopo só se resolve a partir de uma pasta de TRABALHO.
    indexadas = tuple(refs) + tuple(a for a in alvos if _e_pasta_referencias(a))
    achados = _validar.varrer([cfg] + alvos + refs, refs_indexadas=indexadas)
    # Pasta-referências que resolve e não existe é achado, não silêncio: é o
    # estado que faz o launch abrir sem índice, e o que ele mostra — o caminho
    # resolvido — é o diagnóstico inteiro num Windows com pasta redirecionada.
    achados += [_validar.Achado(os.path.join(alvo, "CONTEXTO.md"),
                                _validar.REFS_AUSENTE, motivo=r)
                for alvo, r, existe in resolvidas if r and not existe]
    achado_agente = _validar.achado_agente_default(cfg)
    if achado_agente:
        achados.append(achado_agente)
    memoria = _validar.relatorio_memoria(_validar.memorias_dos_alvos(alvos, cfg))
    peso_pastas = _validar.relatorio_peso(alvos)
    if "--corrigir" not in args:
        print(_validar.relatorio(achados, todas="--todas" in args), end="")
        print(memoria, end="")
        print(peso_pastas, end="")
        return 1 if achados else 0
    corrigidos, pendentes = _validar.corrigir(achados)
    print(_validar.relatorio_correcao(corrigidos, pendentes), end="")
    print(memoria, end="")
    print(peso_pastas, end="")
    return 1 if pendentes else 0


def _cmd_gerar(args: list[str]) -> int:
    # `--para` é consumido AQUI, não por _separar_args: aquela gramática é a do
    # launch, onde o token sem hífen depois de uma flag é posicional do koine —
    # o valor de `--para` seria lido como pasta.
    cliente = "claude"
    if "--para" in args:
        i = args.index("--para")
        if i + 1 >= len(args):
            print("uso: koine gerar <agente> [pasta] [--para <cliente>]", file=sys.stderr)
            return 1
        cliente = args[i + 1]
        args = args[:i] + args[i + 2:]
    posicionais = [a for a in args if not a.startswith("-")]
    if cliente not in adapters.REGISTRY:
        print(mensagens.cliente_desconhecido(cliente, sorted(adapters.REGISTRY)),
              file=sys.stderr)
        return 1
    agente = posicionais[0] if posicionais else ""
    args = posicionais
    try:
        pasta = pasta_mod.resolver(args[1] if len(args) >= 2 else "")
    except pasta_mod.ResolucaoErro as e:
        print(str(e), file=sys.stderr)
        return 1
    if _bootstrap.classificar(pasta) in (
            _bootstrap.AUSENTE, _bootstrap.VAZIO, _bootstrap.INCOMPLETO,
            _bootstrap.MALFORMADO):
        erro = _bootstrap.erro_frontmatter(pasta)
        print(mensagens.frontmatter_invalido(erro) if erro
              else mensagens.pasta_sem_contexto_admin(pasta), file=sys.stderr)
        return 1
    try:
        cm = _montar_cm(agente, pasta)
    except contexto.AgenteNaoEncontrado as e:
        print(mensagens.agente_nao_encontrado(e.agente, e.disponiveis), file=sys.stderr)
        return 1
    except frontmatter.FrontmatterInvalido as e:
        print(mensagens.frontmatter_invalido(e), file=sys.stderr)
        return 1
    except contexto.EscopoNaoEncontrado as e:
        print(mensagens.escopo_nao_encontrado(e.escopo, e.disponiveis), file=sys.stderr)
        return 1
    arquivo, conteudo = adapters.get(cliente).renderizar_para_pasta(cm)
    # marca de INTENÇÃO: o usuário PEDIU este arquivo, e um launch na mesma
    # pasta não pode apagar o que ele mandou gerar
    conteudo = escrita.marcar_a_pedido(conteudo)
    destino = os.path.join(pasta, arquivo)
    try:
        # MESMA política do launch: arquivo do usuário no caminho vira .bak, e
        # symlink/diretório abortam. O `gerar` escrevia direto — em 27/08/2026
        # substituiu um CLAUDE.md pessoal sem backup e ainda imprimiu os bytes.
        escrita.gravar(destino, conteudo)
    except escrita.ConflitoErro as e:
        print(str(e), file=sys.stderr)
        return 1
    print(f"Escrito {destino} ({len(conteudo.encode('utf-8'))} bytes)")
    return 0


def _cmd_mostrar(args: list[str]) -> int:
    # Agente opcional, como no launch: `mostrar` sem posicional descobre o que a
    # pasta atual vai abrir. A pasta segue sendo o segundo posicional (arg cru,
    # sem alias) — gramática igual à do launch, de propósito: duas gramáticas de
    # pasta lado a lado é o tipo de divergência que este comando existe para
    # não ter.
    agente = args[0] if args else ""
    alvo = args[1] if len(args) >= 2 else os.getcwd()
    # Pasta incompleta COM foto: o launch vai curar. Verificação não escreve,
    # então aqui só se anuncia — recusar daria a entender que a sessão não abre.
    if _bootstrap.classificar(alvo) == _bootstrap.INCOMPLETO:
        foto = _instantaneo.recuperar(alvo)
        if foto:
            print(mensagens.ficha_sera_reposta(alvo, foto.quando))
            return 0
    # alvo NÃO resolve alias — comportamento congelado de `mostrar` (arg cru)
    if _bootstrap.classificar(alvo) in (
            _bootstrap.AUSENTE, _bootstrap.VAZIO, _bootstrap.INCOMPLETO,
            _bootstrap.MALFORMADO):
        erro = _bootstrap.erro_frontmatter(alvo)
        print(mensagens.frontmatter_invalido(erro) if erro
              else mensagens.pasta_sem_contexto_admin(alvo), file=sys.stderr)
        return 1
    try:
        cm = _montar_cm(agente, alvo)
    except contexto.AgenteNaoEncontrado as e:
        print(mensagens.agente_nao_encontrado(e.agente, e.disponiveis), file=sys.stderr)
        return 1
    except frontmatter.FrontmatterInvalido as e:
        print(mensagens.frontmatter_invalido(e), file=sys.stderr)
        return 1
    except contexto.EscopoNaoEncontrado as e:
        print(mensagens.escopo_nao_encontrado(e.escopo, e.disponiveis), file=sys.stderr)
        return 1
    _, conteudo = adapters.get("claude").renderizar_para_pasta(cm)
    # A linha do agente vem antes do conteúdo: é a resposta de "qual agente esta
    # pasta abre?", e sai do MESMO cm que o launch monta — é o que impede a
    # ferramenta que avisa de divergir da que abre.
    print(f"Agente: {os.path.basename(cm.agente_path)[:-3]}")
    if cm.agente_ausente:
        print(f"  (a pasta declara '{cm.agente_ausente}', que não existe — "
              f"a sessão abriria com o Hermes)")
    print(conteudo, end="")
    return 0


def _cmd_atualizar(args: list[str]) -> int:
    p = argparse.ArgumentParser(prog="koine atualizar")
    p.add_argument("--force", action="store_true")
    # ramo interno de finalização no Windows (pai destacado já saiu):
    p.add_argument("--finalizar", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--staging", default=None, help=argparse.SUPPRESS)
    p.add_argument("--alvo-pyz", dest="alvo_pyz", default=None, help=argparse.SUPPRESS)
    p.add_argument("--bin", default=None, help=argparse.SUPPRESS)
    p.add_argument("--versao", default=None, help=argparse.SUPPRESS)
    ns = p.parse_args(args)

    alvo_pyz = ns.alvo_pyz or _pyz_padrao()
    bindir = ns.bin or _bin_padrao()

    # Fase 2 (Windows): roda do pyz staged; aplica após o pai liberar o alvo.
    if ns.finalizar:
        try:
            _atualizar.aplicar(ns.staging, alvo_pyz, bindir, ns.versao, force=ns.force)
        except _atualizar.AtualizarErro as e:
            print(str(e), file=sys.stderr)
            return 1
        return 0

    # Fase 1: resolve + baixa para staging (no-op sai aqui).
    try:
        staging, versao = _atualizar.preparar(force=ns.force)
    except _atualizar.AtualizarErro as e:
        print(str(e), file=sys.stderr)
        return 1
    if staging is None:
        return 0

    if sys.platform == "win32":
        # Pai segura o alvo_pyz; delega ao filho DESTACADO. O finalizador roda o
        # CÓDIGO ATUAL (cópia do pyz vigente), NÃO o alvo baixado — o alvo pode não
        # ter `atualizar --finalizar` (ex.: downgrade para versão sem a feature).
        # Rodando de uma cópia neutra, o filho não segura nem o staged nem o dist,
        # então o os.replace(staged → dist) funciona. stdio para log: processo
        # destacado não tem console e print() lançaria WinError 6.
        finalizador = os.path.join(staging, "finalizador.pyz")
        shutil.copyfile(alvo_pyz, finalizador)
        logpath = os.path.join(paths.cache_dir(), "atualizar.log")
        os.makedirs(os.path.dirname(logpath), exist_ok=True)
        logf = open(logpath, "w", encoding="utf-8")
        DETACHED = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
        subprocess.Popen(
            [sys.executable, finalizador, "atualizar", "--finalizar",
             "--staging", staging, "--alvo-pyz", alvo_pyz, "--bin", bindir,
             "--versao", versao] + (["--force"] if ns.force else []),
            stdout=logf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
            creationflags=DETACHED, close_fds=True)
        print(f"Baixado {versao}. Aplicando em segundo plano — confirme com "
              f"`koine versao` em alguns segundos (log: {logpath}).")
        return 0

    # POSIX: sem lock, aplica in-process.
    try:
        _atualizar.aplicar(staging, alvo_pyz, bindir, versao, force=ns.force)
    except _atualizar.AtualizarErro as e:
        print(str(e), file=sys.stderr)
        return 1
    return 0


def _separar_args(args: list[str]) -> tuple[list[str], list[str]]:
    """Separa os posicionais do koine (agente, pasta) dos args repassados ao
    cliente IA. Tudo após `--` é repassado literal (útil p/ flags com valor,
    ex.: `-- --model sonnet`). Antes de `--`, tokens com prefixo `-` são flags
    do cliente (ex.: `kn-claude hermes . --chrome`); os demais são posicionais.
    O usuário escolhe quando ligar cada flag — a lib só repassa."""
    if "--" in args:
        i = args.index("--")
        antes, passa = args[:i], args[i + 1:]
    else:
        antes, passa = args, []
    posicionais = [a for a in antes if not a.startswith("-")]
    flags = [a for a in antes if a.startswith("-")]
    return posicionais, flags + passa


def _cmd_paseo_info(args: list[str]) -> int:
    """Matriz de rotas pelo orquestrador, em formato de máquina.

    É o contrato com a skill que escreve os providers: ela lê daqui o nome do
    wrapper e o `extends` do entry, em vez de carregar uma cópia da tabela —
    que envelheceria sozinha quando entrasse cliente novo, e cujo sintoma seria
    um provider que abre sessão sem contexto e sem erro.
    """
    import json
    dados = paseo.matriz()
    ausentes = [i["wrapper"] for i in dados.values() if not i["existe"]]
    if ausentes:
        # stderr, nunca stdout: o `--json` é consumido por ferramenta, e sujar a
        # saída seria corrigir um defeito criando outro.
        print(f"aviso: {len(ausentes)} wrapper(s) que este comando prescreve não "
              f"existem no PATH — {', '.join(ausentes)}.\n"
              "       Rode `koine instalar` antes de escrever os providers: "
              "quem chegou nesta versão por `koine atualizar` a partir de uma\n"
              "       anterior à 0.11 pode não tê-los.", file=sys.stderr)
    if "--json" in args:
        print(json.dumps(dados, indent=2, ensure_ascii=False))
        return 0
    for cliente, info in dados.items():
        marca = "" if info["existe"] else "  ← AUSENTE no PATH"
        print(f"{cliente:10} {info['provider']:14} {info['provider_hermes']:22} "
              f"{info['wrapper']:22} extends={info['extends']}{marca}")
    return 0


def _cmd_paseo_doctor(args: list[str]) -> int:
    """Diagnóstico do Paseo, legível por default e em JSON sob demanda."""
    import json
    from koine import paseo_diagnostico as pd
    verificacoes = pd.diagnosticar()
    if "--json" in args:
        print(json.dumps([{"id": v.id, "situacao": v.situacao,
                           "mensagem": v.mensagem, "dado": v.dado}
                          for v in verificacoes], indent=2, ensure_ascii=False))
        return pd.codigo_de_saida(verificacoes)

    marca = {pd.OK: "ok  ", pd.AVISO: "aviso", pd.ERRO: "ERRO"}
    for v in verificacoes:
        print(f"[{marca[v.situacao]}] {v.mensagem}")
    erros = sum(1 for v in verificacoes if v.situacao == pd.ERRO)
    print()
    if erros:
        print(f"{erros} problema(s) impedem o Paseo de funcionar como deveria.")
    else:
        print("Nenhum problema encontrado.")
    return pd.codigo_de_saida(verificacoes)


def _cmd_paseo_configurar(args: list[str]) -> int:
    import json
    from koine import paseo_configurar as pc
    dry = "--dry-run" in args
    as_json = "--json" in args
    try:
        r = pc.aplicar(dry_run=dry)
    except pc.RecusaErro as e:
        print(e.mensagem, file=sys.stderr)
        return 1
    if as_json:
        print(json.dumps({
            "gravou": r.gravou,
            "dry_run": r.dry_run,
            "caminho": r.caminho,
            "alteracoes": [{"chave": a.chave, "antes": a.antes, "depois": a.depois}
                           for a in r.alteracoes],
        }, indent=2, ensure_ascii=False))
        return 0
    if not r.alteracoes:
        print("Nada a alterar.")
        return 0
    for a in r.alteracoes:
        if a.antes is None:
            print(f"{a.chave}: plantada {a.depois!s}")
        else:
            print(f"{a.chave}: de {a.antes!s} para {a.depois!s}")
    if r.dry_run:
        print("(dry-run: nada foi gravado)")
    elif r.gravou:
        print(f"gravado em {r.caminho}")
    return 0


def _cmd_paseo_provider(args: list[str]) -> int:
    import json
    from koine import paseo_provider as pp
    dry = "--dry-run" in args
    as_json = "--json" in args
    try:
        r = pp.aplicar(dry_run=dry)
    except pp.RecusaErro as e:
        print(e.mensagem, file=sys.stderr)
        return 1
    if as_json:
        print(json.dumps({
            "gravou": r.gravou,
            "dry_run": r.dry_run,
            "caminho": r.caminho,
            "entries": [{"id": e.id, "acao": e.acao} for e in r.entries],
        }, indent=2, ensure_ascii=False))
        return 0
    if all(e.acao == "inalterado" for e in r.entries) or not r.entries:
        print("Nada a alterar.")
        return 0
    for e in r.entries:
        print(f"{e.id}: {e.acao}")
    if r.dry_run:
        print("(dry-run: nada foi gravado)")
    elif r.gravou:
        print(f"gravado em {r.caminho}")
    return 0


def _cmd_paseo_workspace(args: list[str]) -> int:
    from koine import paseo_workspace as pw
    p = argparse.ArgumentParser(prog="koine paseo-workspace")
    p.add_argument("pasta")
    p.add_argument("--titulo", default="")
    p.add_argument("--projeto", default="",
                    help="nome de um projeto existente (ou a criar) para "
                        "agrupar esta pasta — sem isso, um projeto por pasta")
    ns = p.parse_args(args)
    try:
        r = pw.garantir(ns.pasta, titulo=ns.titulo, projeto_nome=ns.projeto)
    except pw.PaseoIndisponivel as e:
        print(f"erro: {e} — confira `paseo status` e tente de novo.",
             file=sys.stderr)
        return 1
    print(f"projeto={r['projectId']} workspace={r['workspaceId']} ({r['acao']})")
    return 0


def _lancar_avisando_sem_contexto(cliente: str, pasta: str,
                                  extras_usuario: list[str]) -> int:
    """Sobe a sessão com a instrução do vault, sem tocar na pasta.

    Não escrever não pode virar silêncio: sessão que sobe sem contexto e sem
    aviso é indistinguível de uma sessão normal, e o usuário só descobre quando
    as respostas saem genéricas.
    """
    cm = contexto.resolver("", pasta, sem_contexto=True)
    cm.pasta_abs = pasta
    lanc = adapters.get(cliente).renderizar(cm)
    _materializar(lanc, pasta)
    args_cliente = (lanc.extra_args or []) + extras_usuario
    launch.lancar(cliente, pasta, env=lanc.env_vars or None, args=args_cliente or None)
    return 0


def avisar_carga_dupla(cliente: str, pasta: str) -> None:
    """Avisa se a pasta tem snapshot nosso do arquivo DESTE cliente.

    Escopado duas vezes, e as duas importam. Pelo arquivo do adapter corrente:
    avisar numa sessão de opencode sobre um `CLAUDE.md` que ela não carrega é
    alarme falso — a família de defeito que o gate de bancada da v0.12.0
    reprovou. E pela forma: a `/kn-12-prepara-contexto` escreve o mesmo nome com
    a mesma marca, e ali o arquivo é a única via de entrega do modo skills.

    Sai ANTES do `contexto.resolver`, não junto da limpeza de estoque: o
    `resolver` termina com código não-zero em três estados comuns (escopo
    inexistente no terminal, agente inexistente, frontmatter irreparável), e
    quem tem a pasta duplicada E um desses nunca ouviria sobre a duplicação.
    """
    arquivo = adapters.get(cliente).ARQUIVO
    if escrita.e_snapshot_inline(os.path.join(pasta, arquivo)):
        print(mensagens.aviso_carga_dupla(arquivo, f"koine gerar --para {cliente}"),
              file=sys.stderr, end="")


def _rodar_cliente(cliente: str, args: list[str]) -> int:
    # `--canal-paseo` é consumido AQUI, não por _separar_args: naquela gramática
    # todo token com hífen é flag do cliente, e a flag chegaria ao processo
    # lançado. Mesmo motivo pelo qual o `--para` do `gerar` é consumido antes.
    canal_paseo = "--canal-paseo" in args
    if canal_paseo:
        args = [a for a in args if a != "--canal-paseo"]
    # Subcomando que o cliente exige para falar o protocolo do orquestrador. Vem
    # ANTES de tudo: é subcomando, não flag. Calculado uma vez porque os dois
    # ramos de lançamento (pasta válida e pasta sem contexto) precisam dele — e
    # a sondagem do orquestrador roda justamente do segundo.
    prefixo = []
    if canal_paseo:
        _rota = paseo.rota(cliente)
        if _rota is not None:
            prefixo = list(_rota.args)
    posicionais, extras_usuario = _separar_args(args)
    # 0 posicionais: a pasta resolve o agente (é a invocação dos providers
    # remotos, que são genéricos e fixos). 1: é AGENTE, efêmero. 2: agente +
    # pasta. Regra fixa, não adivinhação — `kn-<cliente> <pasta>` sozinho cai em
    # "agente inexistente" com a lista, que é autocorretivo.
    agente = posicionais[0] if posicionais else ""
    if canal_paseo and not agente:
        # O provider do Paseo não tem como passar posicional: o array `command`
        # descarta argumentos extras no spawn (medido em 29/08/2026). A variável
        # é o único canal, e entra na MESMA posição do posicional — pedido do
        # chamador, efêmero, que não persiste na pasta.
        # Vazia conta como ausente: nas sondagens ela chega de forma
        # inconsistente, e ausência é caminho normal, nunca erro.
        agente = os.environ.get("KOINE_AGENTE", "").strip()
    try:
        pasta = pasta_mod.resolver(posicionais[1] if len(posicionais) >= 2 else "")
    except pasta_mod.ResolucaoErro as e:
        print(str(e), file=sys.stderr)
        return 1
    # auto-guiar: pasta de sessão sem CONTEXTO.md válido (só o launch trata).
    estado = _bootstrap.classificar(pasta)
    avisar_carga_dupla(cliente, pasta)
    if canal_paseo and estado in (_bootstrap.AUSENTE, _bootstrap.VAZIO,
                                  _bootstrap.INCOMPLETO, _bootstrap.MALFORMADO):
        # Nada é escrito, e nada aborta. Escrever: as sondagens do orquestrador
        # rodam com o cwd de onde ele subiu, e o auto-guiar materializaria
        # bootstrap em pasta que ninguém escolheu (medido em 29/08/2026).
        # Abortar: provider que sai com código não-zero é beco sem saída, e como
        # o orquestrador apresenta isso NÃO foi medido — a escolha conservadora
        # é subir avisando.
        return _lancar_avisando_sem_contexto(cliente, pasta, prefixo + extras_usuario)
    if estado in (_bootstrap.AUSENTE, _bootstrap.VAZIO):
        if not _bootstrap.usuario_onboarded(paths.config_dir()):
            print(mensagens.pasta_sem_contexto_nao_onboarded(cliente), file=sys.stderr)
            return 1
        ctx = os.path.join(pasta, "CONTEXTO.md")
        if os.path.islink(ctx) or os.path.isdir(ctx):
            print(mensagens.contexto_conflito(ctx), file=sys.stderr)
            return 1
        with open(ctx, "w", encoding="utf-8") as f:
            f.write(_bootstrap.CONTEXTO_CONFIGURA_PASTA)
        # resolver vê `bootstrap: true` e força Hermes — o agente pedido é ignorado.
    elif estado == _bootstrap.INCOMPLETO:
        # A ficha pode ter sumido no fechamento da sessão anterior. Se há foto
        # desta pasta, ela volta ANTES de qualquer coisa — e o estado é
        # RE-MEDIDO: sem isso, a sessão seguiria tratada como incompleta mesmo
        # com a ficha de volta, e o usuário receberia o Hermes com instrução de
        # consertar uma pasta que já está consertada.
        foto = _instantaneo.recuperar(pasta)
        if foto and ficha.repor_bloco(os.path.join(pasta, "CONTEXTO.md"), foto.bloco):
            print(mensagens.ficha_reposta(pasta, foto.quando), file=sys.stderr)
            estado = _bootstrap.classificar(pasta)
    if estado == _bootstrap.INCOMPLETO:
        # CONTEXTO.md do usuário sem `escopo:`, e sem foto que o cure. Não se
        # escreve sobre ele: é dele. `contexto.resolver` devolve CM de bootstrap
        # com a instrução do vault + o arquivo original, e o Hermes completa via
        # /kn-02 Fluxo 3b.
        if not _bootstrap.usuario_onboarded(paths.config_dir()):
            print(mensagens.pasta_sem_contexto_nao_onboarded(cliente), file=sys.stderr)
            return 1
    elif estado == _bootstrap.MALFORMADO:
        erro = _bootstrap.erro_frontmatter(pasta)
        print(mensagens.frontmatter_invalido(erro) if erro
              else mensagens.contexto_ilegivel(pasta), file=sys.stderr)
        return 1
    try:
        cm = _montar_cm(agente, pasta, canal=canal_paseo)
    except contexto.AgenteNaoEncontrado as e:
        print(mensagens.agente_nao_encontrado(e.agente, e.disponiveis), file=sys.stderr)
        return 1
    except frontmatter.FrontmatterInvalido as e:
        print(mensagens.frontmatter_invalido(e), file=sys.stderr)
        return 1
    except contexto.EscopoNaoEncontrado as e:
        print(mensagens.escopo_nao_encontrado(e.escopo, e.disponiveis), file=sys.stderr)
        return 1
    # Agente declarado num arquivo e inexistente: com TTY o Hermes conduz a
    # correção (a instrução já veio no cm); sem TTY não há a quem perguntar, e
    # subir em silêncio faria a sessão remota rodar com o agente errado sem
    # ninguém perceber. Detecção por isatty, agnóstica de cliente — `--print` é
    # vocabulário do Claude Code, não dos outros quatro.
    #
    # O canal é a exceção, e não por conveniência: ali NUNCA há tty, e mesmo
    # assim há gente do outro lado — a pessoa está no celular. O isatty, que
    # aqui é procuração para "há alguém para avisar", erra o sinal; quem avisa
    # é a instrução que o `cm` já carrega (jd-task #709).
    if cm.agente_ausente and not canal_paseo and not sys.stdin.isatty():
        print(mensagens.agente_declarado_inexistente(cm.agente_ausente),
              file=sys.stderr)
        return 1
    # Foto da ficha DEPOIS de montar o contexto: é lá que a normalização roda, e
    # fotografar antes guardaria um bloco torto — o defeito atravessaria a foto.
    if estado == _bootstrap.VALIDO:
        _instantaneo.guardar(pasta, _bootstrap.bloco_do_contexto(pasta))
    # Estoque do mecanismo antigo: sai ANTES de materializar. É o único ponto do
    # Koine que remove arquivo da pasta, e por isso só alcança o que carrega o
    # nosso marcador (ou é um dos dois symlinks que nós criávamos).
    for removido in estoque.limpar(pasta):
        print(f"aviso: {os.path.basename(removido)} do mecanismo anterior removido "
              f"— o contexto agora é entregue fora da pasta", file=sys.stderr)
    lanc = adapters.get(cliente).renderizar(cm)
    try:
        _materializar(lanc, pasta)
    except conflito.ConflitoErro as e:
        print(str(e), file=sys.stderr)
        return 1
    if cliente == "claude":
        # Mesma decisão do adapter (memoizada): quem avisa e quem trava não
        # divergem. O ramo `_lancar_avisando_sem_contexto` não avisa — a pasta
        # não foi escolhida por ninguém —, e a trava dele vem do adapter.
        decisao = memoria_ferramenta.avaliar(cm.pasta_abs, cm.usuario_path)
        if decisao.avisar:
            print(mensagens.aviso_memoria_da_ferramenta(decisao.memoria), file=sys.stderr)
    chrome_arg = []
    if canal_paseo and cliente == "claude" and os.environ.get("KOINE_PASEO_CHROME", "1") != "0":
        # Paridade com o paseo-jd-shim do infra-manager: o binário claude já
        # liga --chrome sozinho quando é interativo, e só desliga por default
        # em modo headless — que é como o Paseo o invoca. Sem isso, sessão
        # via Paseo nunca tem Claude-in-Chrome. Escape por sessão via
        # KOINE_PASEO_CHROME=0 no env do provider (sobrevive ao merge do
        # `koine paseo-provider`, que só escreve a chave KOINE_AGENTE).
        chrome_arg = ["--chrome"]
    args_cliente = prefixo + (lanc.extra_args or []) + extras_usuario + chrome_arg
    if sys.platform == "win32":
        # Uma linha: o relatório completo é da instalação. Aqui é o que o usuário
        # precisa para não perder tempo — e a sessão SOBE assim mesmo, porque sem
        # shell ela ainda entrega contexto e leitura de arquivos. Vale para os
        # DOIS códigos: o claude sem Git Bash também não tem shell, e é o único
        # com remédio, então é o aviso mais útil dos dois.
        achado = prerequisitos.avaliar_cliente(cliente)
        if achado is not None:
            print(mensagens.aviso_launch_sem_shell(cliente, achado.codigo),
                  file=sys.stderr)
    try:
        launch.lancar(cliente, pasta, env=lanc.env_vars or None, args=args_cliente or None)
    except launch.ClienteNaoEncontrado as e:
        print(mensagens.cliente_nao_encontrado(e.cliente), file=sys.stderr)
        return 1
    except launch.ClienteNaoExecutavel as e:
        print(mensagens.cliente_nao_executavel(e.cliente, e.binpath), file=sys.stderr)
        return 1
    return 0  # alcançado só quando lancar é monkeypatched (Unix real: execvpe substitui)
