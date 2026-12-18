---
descricao: Contexto técnico do repositório koine — stack, padrões, estrutura e como contribuir
id: 202606201915
tipo: contexto
status: ativo
tags: [contexto, koine, python, cli]
projeto: koine
escopo: repo:koine
plataforma: "*"
---

# CONTEXTO.md — Koine
## Onde o trabalho acontece

**O trabalho de desenvolvimento acontece fora deste repositório**, nos
documentos internos do autor.

| Artefato | Lar canônico |
|---|---|
| Roadmap de ciclos, spec, plano | fora deste repositório |
| Arquivo de apoio de tarefa, diário de sessão | fora deste repositório |
| Discussão de negócio | fora deste repositório |
| **Código, testes, migrations** | **este repositório** |
| **Documentação do produto** (Diátaxis) | **este repositório**, `docs/` |
| **ADR de contrato** | **este repositório**, `docs/decisoes/` |
| **Modelo de domínio** | **este repositório**, `docs/dominio/` |
| **README, CHANGELOG, GLOSSARIO, CONTEXTO** | **este repositório**, raiz |

**Razão:** spec, plano, roadmap e diário nomeiam contexto que não pertence a um
repositório aberto. O repositório carrega o que a audiência dele precisa.

**As skills leem esta seção** em vez de inferir por visibilidade.

## Propósito

Koine é uma CLI Python que injeta contexto multi-camada (usuário, agente, referências, contexto da pasta) em harnesses de IA terminal — Claude Code, Antigravity (`agy`), GitHub Copilot CLI, OpenCode, Codex CLI.

Este documento orienta quem desenvolve o repositório. Para a visão de produto e instalação, ver [`README.md`](README.md). Para decisões arquiteturais, ver [`docs/decisoes/`](docs/decisoes/).

## Stack

- **Linguagem:** Python 3.12+ (stdlib-only em runtime; sem código nativo — nada de `.pyd`/`.so`/`.dll`)
- **CLI:** `argparse` (stdlib)
- **YAML:** PyYAML vendorizado em `src/koine/_vendor/` (puro-Python)
- **Testes:** pytest
- **Distribuição:** zipapp (`koine.pyz`) + payload `vault/` no zip de release
- **Release:** GitHub Actions (`release.yml`) — pytest, build do zip, publicação em GitHub Releases

## Estrutura do código

```
src/koine/              — pacote da aplicação
  cli.py                — entry point (subcomandos + despacho de wrappers)
  adapters/             — um módulo por cliente IA + REGISTRY (claude, antigravity, codex, copilot, opencode)
  contexto.py           — resolução do contexto (CONTEXTO.md local, sem cascata)
  render.py             — merge de seções para adapters de bundle/inline
  instalar.py           — extração do vault → XDG
  indice.py             — gerador de kn-indice-<dom>.md
  cache.py              — bundles descartáveis em ~/.cache/koine/
  pasta.py              — resolução de pasta em cascata (alias, direto, fuzzy)
  aliases.py            — CRUD de ~/.config/koine/aliases.json
  paths.py              — XDG dirs (config_dir, vault_dir, cache_dir)
  escrita.py            — política única de escrita na pasta (marcador, .bak, troca atômica)
  estoque.py            — o que o mecanismo anterior deixou na pasta, e o que pode sair
  memoria_ferramenta.py — onde o Claude Code guarda a memória do projeto, se existe, e travar/avisar/livre
  conflito.py           — porta do conflito.go; delega a política para escrita.py
  launch.py             — lançamento do cliente IA (execvpe)
  wrappers.py           — geração dos wrappers kn-* com interpretador bakeado
  schema.py             — dataclasses do frontmatter (usuário, escopo)
  _vendor/              — PyYAML vendorizado (via sys.path)
vault/                  — conteúdo distribuído ao lado do koine.pyz no zip de release
  KOINE.md
  agentes/hermes.md
  conceitos/
  habilidades/kn-NN-*/
  dominios/
  templates/
scripts/
  build-pyz.py          — monta koine.pyz (+ --zip para o pacote de distribuição)
  release/              — install.sh / install.ps1 / install.bat
  skills-mode/          — zip do modo skills (ambientes que bloqueiam até o Python)
tests/                  — pytest (unit + e2e via subprocess do pyz e dos wrappers)
.github/workflows/      — release.yml
docs/
  decisoes/             — ADRs
  tutoriais/            — Diátaxis
  guias/                — Diátaxis
  referencias/          — Diátaxis
  explicacoes/          — Diátaxis
```

## Padrões técnicos

### Naming

- **Arquivos/pastas/slugs:** kebab-case
- **Funções/vars Python:** snake_case (PEP 8)
- **Classes:** PascalCase
- **Constantes:** UPPER_SNAKE
- **Comandos CLI:** PT-BR (ex: `instalar`, `mostrar`, `gerar`, `versao`)
- **Flags CLI:** PT-BR (ex: `--para`); `--force` mantido em inglês por convenção técnica

### Linguagem

- **Código:** inglês nos identificadores onde a convenção da comunidade pede; domínio em PT-BR quando o conceito é do método (ex.: `Lancamento`, `conflito`)
- **Comentários:** PT-BR
- **Commits:** *conventional commits* com o **tipo em inglês** (`feat`, `fix`,
  `docs`, `chore`), escopo entre parênteses nomeando o módulo ou a área, e
  **assunto em português** — `feat(render): declara as raízes que a sessão
  precisa alcançar`. Número da tarefa no fim, quando houver: `(#887)`.
- **Slugs/pastas/comandos/flags:** PT-BR

### Testes

- **Framework:** pytest
- **Runner:** `.venv/bin/pytest -q`
- **Pasta:** `tests/` (fixtures compartilhadas em `tests/fixtures/`)
- **Isolamento:** HOME isolado por fixture (`seed.montar`) + limpeza de `XDG_*` via `conftest._isola_xdg` (autouse). Subprocessos recebem env explícito.

### Build/Run

```bash
python3 -m venv .venv && .venv/bin/pip install pytest   # setup
.venv/bin/python -m koine <args>                        # rodar do fonte
.venv/bin/python scripts/build-pyz.py --zip             # koine.pyz + zip de distribuição
.venv/bin/pytest -q                                     # suíte
```

### Release

Push de tag `v*` dispara `.github/workflows/release.yml`: pytest → build do `koine-<versao>.zip` (pyz + vault) → GitHub Release com installers (`install.sh`, `install.ps1`, `install.bat`) e `koine-skills.zip`.

## Restrições técnicas

- **Repositório público não nomeia a árvore interna do autor** — nem em documento de trabalho, nem em comentário, nem no texto que documenta essa própria regra. Sem caminho absoluto, sem nome de cliente, sem estrutura de pastas interna. Varredura antes de todo push: `git log -p origin/<branch>..HEAD`. ADR `20260822-repo-declara-onde-o-trabalho-acontece` (decisão 5).
- **Stdlib primeiro.** Nova biblioteca externa requer ADR; dependência de runtime só vendorizada puro-Python (padrão `_vendor/`).
- **Zero código nativo no pyz** — restrição-âncora da distribuição (AV corporativo bloqueia `.pyd`/`.so`/`.dll`). Guardada por teste (`test_pyz_sem_codigo_nativo`).
- **XDG direto com fallback** — usar `XDG_CONFIG_HOME`/`XDG_DATA_HOME`/`XDG_CACHE_HOME` com fallback `~/.config/koine/` etc. em todos os SOs (inclusive macOS e Windows). Detalhes: ADR `20260621-estrutura-config-koine.md`.
- **Artefato shipped se atualiza; artefato do usuário se preserva** — `instalar`, `atualizar` e `instalar-habilidades` têm a **mesma** política: vault e skills divergentes são atualizados, com o conteúdo anterior guardado em `~/.cache/koine/backups/<versão>/` e o caminho anunciado na saída. `dominios/` é do usuário: preservado e reportado, salvo `--force`. A regra anterior — preservar divergente e exigir `--force` — segurava correção de skill fora da máquina de quem já tinha instalado, que foi o defeito medido em produção em 27/08/2026. **O backup nunca mora ao lado do original** dentro do vault ou da pasta de skills: nos dois casos alguém enumera o diretório, e um backup ali é instalado como skill fantasma (medido, e guardado por teste). `<versão>` é a que está **entrando** — no `atualizar`, o pyz em execução ainda é o antigo, então a versão trafega por parâmetro, nunca lida de `_version` no meio da cadeia.
- **CONTEXTO.md local-only** — koine não sobe na árvore, sem merge, sem cascata. Ausência = modo bootstrap. ADR `20260620-contexto-md-local-sem-cascata.md`.
- **Frontmatter ruim é dado ruim, não motivo para o produto não subir** — quem escreve `CONTEXTO.md`/escopo/referência é usuário comum descrevendo o próprio trabalho em português, e `descricao: Vendas B2B: metas` é a forma natural de escrever. `frontmatter.ler` parseia estrito e, só em erro, recita as linhas `chave: valor` que sozinhas não parseiam (por linha — o que já era válido não é tocado) e avisa no stderr. O que não tem reparo vira `FrontmatterInvalido` com arquivo/linha/coluna e **cada consumidor decide a política** (degradar, pular o arquivo, abortar) — a lib devolve o erro nomeado, não escolhe pelo chamador. Leitura de frontmatter a partir de caminho usa `frontmatter.ler_arquivo`, nunca `open().read()` solto. A escrita de frontmatter tem **um ponto só** (`ficha.normalizar_arquivo`): backup `.bak` livre antes de gravar, nunca em symlink nem no vault instalado, `newline=""` ponta a ponta para não trocar CRLF por LF, e falha de escrita degrada para o reparo em memória em vez de derrubar a sessão. O launch normaliza os arquivos de configuração que carrega (`ler_arquivo(normalizar_disco=True)`); a pasta-referências do usuário só por `koine validar --corrigir`. Arquivo que o Koine gera (índice) monta o frontmatter por `frontmatter.compor`, nunca concatenando linha à mão — nome de domínio vem da lista do usuário e pode ter `:`.
- **O estado da pasta tem uma definição só, e o Koine não escreve no `CONTEXTO.md` do usuário para consertá-lo** — `bootstrap.estado_do_fm(fm)` é o critério (`BOOTSTRAP`/`VALIDO`/`INCOMPLETO`), lido pelo launch **e** pelo `koine validar`, com teste exigindo concordância: a ferramenta que avisa antes não pode discordar da que barra na hora. Pasta `INCOMPLETO` (arquivo legível, sem `escopo:`) é auto-guiada — o agente recebe `vault/bootstrap/pasta-incompleta.md` por `ContextoMontado.instrucao_path` mais o arquivo original, e repõe a ficha conversando. **Adapter que renderiza `contexto_path` renderiza `instrucao_path`**; esquecer o campo deixa o usuário sem saída e sem erro.
- **A pasta declara o próprio agente, e o launch resolve por precedência** — `agente:` no frontmatter do `CONTEXTO.md`, com a ordem: posicional (efêmero, **não persiste**) → campo da pasta → `agente-default:` do arquivo do usuário → `hermes`. Vale **só em pasta `VALIDO`**; `AUSENTE`/`VAZIO`/`BOOTSTRAP`/`INCOMPLETO` seguem forçando Hermes com o agente pedido ignorado. Agente inexistente bifurca pela **fonte** do nome: posicional dá erro sempre (há um humano com o dedo no teclado); declarado num arquivo dá Hermes mais `vault/bootstrap/agente-inexistente.md` no interativo, e **aborta sem TTY** — subir em silêncio faria a sessão remota rodar com o agente errado. Gramática do launch: 0 posicionais resolve pela pasta, 1 é agente, 2 é agente + pasta.
- **O Koine não FABRICA ficha; repor ficha fotografada é a exceção nomeada** — `frontmatter.definir_campo` recusa arquivo sem bloco de propósito, e continua recusando: supor escopo ou adivinhar domínio é inventar estado do usuário. `ficha.repor_bloco` é o único lugar que escreve bloco onde não havia, e o conteúdo é **cópia literal** do que aquele arquivo tinha na última sessão que abriu bem — fotografado por pasta em `~/.cache/koine/fichas/`. O launch fotografa em pasta `VALIDO` (depois da normalização, senão a foto sai torta) e repõe em `INCOMPLETO`, com `.bak` do que estava lá, aviso no stderr e **re-medição do estado**: curar o disco sem re-medir abriria a sessão como incompleta, mandando o usuário consertar o que já está consertado. Sem foto, o caminho de antes segue intacto.
- **Quem grava `agente:` é o comando, nunca prosa** — `koine definir-agente <nome> [pasta]`, e `--default` para o arquivo do usuário. A escrita passa por `ficha`, que já checa somente-leitura antes do backup, recusa symlink e vault, e preserva CRLF. Instrução em prosa mandando o agente editar YAML é o mecanismo que perdeu a Ficha Koine em cinco pastas de um usuário real.
- **Durante a sessão o Koine não está no caminho de escrita** — quem grava o `CONTEXTO.md` é o cliente, com as ferramentas dele, e o processo do Koine já foi substituído por `execvpe`. O **launch** não escreve para consertar a pasta; o que escreve é comando explícito (`definir-agente`) ou a normalização de frontmatter torto, que existe desde a v0.5.2 — as duas por `ficha`, com backup. Por isso a preservação da Ficha Koine é **instrução** (regra de editar por acréscimo nas skills que escrevem) mais **detecção** (`koine validar`, achado `SEM_FICHA`, e a Rodada 5 da `/kn-99`) — não existe guard no momento de salvar, e propor um exige escolher entre hook por cliente (só o Claude Code tem) ou snapshot da ficha no cache com restauração posterior.
- **Vault é readonly em runtime** — extraído do payload de distribuição pelo `koine instalar` para `~/.local/share/koine/`. Usuário é dono de `~/.config/koine/`.
- **O agente não usa a memória da ferramenta; a trava só vale onde o projeto não tem memória** — a chave do cliente desliga também a **leitura** (medido), então travar onde há memória cegaria o agente. A memória é do **projeto** (raiz do git), não da pasta; a decisão de travar/avisar/liberar sai de `memoria_ferramenta.avaliar`, que o adapter, o aviso do lançamento e o `koine validar` consultam (não podem divergir). O destino dos fatos do ambiente é `ambiente/ambiente.md`, e `ambiente.md` é nome reservado na raiz da config (`paths.md_de_usuario`). Detalhe e sonda: ADRs `20261216-agente-nao-usa-a-memoria-da-ferramenta` e `20261216-ambiente-md-do-usuario`.
- **Marcador congelado, e a marca de intenção na SEGUNDA linha** — `<!-- gerado por kn-agente -->` na 1ª linha de arquivos gerados é o contrato de detecção com instalações antigas, inclusive as do binário Go, e **não muda**: trocá-lo faria o Koine deixar de reconhecer os próprios arquivos anteriores e tratá-los como do usuário, enchendo as pastas de `.bak`. Distinção nova entra **acrescentando**: `<!-- gerado a pedido -->` na 2ª linha diz que o arquivo foi materializado pelo `gerar` (modo skills) e por isso a limpeza não o remove. Propriedade e intenção são perguntas diferentes — `escrita.e_nosso` responde a primeira, `estoque.removivel` a segunda.

- **O contexto é entregue por canal externo; a pasta do usuário não recebe arquivo gerado** — cada adapter monta um bundle em `~/.cache/koine/<cliente>-bundles/<slot>/` e o entrega pelo canal **medido** para aquele cliente (`--add-dir`, `-c model_instructions_file=`, `COPILOT_CUSTOM_INSTRUCTIONS_DIRS`, `OPENCODE_CONFIG`). O mecanismo anterior — arquivo na pasta com `@/caminho/absoluto` — **não entrega fora do terminal**: import externo só expande em pasta aprovada, e a aprovação é um booleano por pasta que só o diálogo interativo escreve. No terminal parecia funcionar porque o agente lia os caminhos com a ferramenta; sem ferramentas, ou em sessão remota, a sessão sobe **sem contexto e sem erro**. Por isso o conteúdo do claude e do agy vai **embutido**, não referenciado. Duas exceções nomeadas ao "nada na pasta": o `CONTEXTO.md` bootstrap que o auto-guiar materializa, e o que o `koine gerar` escreve a pedido.

- **Adapter tem duas operações, e a varredura do `REGISTRY` cobra as duas** — `renderizar(cm)` devolve o `Lancamento` do launch (canal, sem tocar na pasta) e `renderizar_para_pasta(cm)` devolve `(arquivo, conteúdo)` para o `gerar`. Sem a segunda, o modo skills fica sem o que escrever — e é justamente onde a pasta é a **única** via de entrega, porque não há wrapper para configurar ambiente. Argumento com valor dinâmico (o `model_instructions_file` do codex, que varia por pasta) vai em `Lancamento.extra_args`, nunca em `EXTRA_ARGS`, que é constante de módulo.

- **O peso do contexto por camada tem uma medida só (`peso`), e o alerta mora num ponto só (`render.prosa_sessao`)** — launch, `koine gerar` e `koine validar` chamam a mesma medida, que recebe **caminhos** e não escreve (o `validar` não pode escrever sem `--corrigir`), então o que avisa antes não discorda do que monta na hora. Os cinco adapters já passam pela prosa; o copilot entrega um arquivo por camada e o diretório do bundle **nunca é limpo**, então o alerta dele é um arquivo próprio **sempre reescrito** (com uma linha neutra quando não há excesso), senão o alerta velho continua carregado depois da destilação. O arquivo do Koine e o agente do vault medem e nunca alertam (somente leitura). Adapter novo entra na varredura do `REGISTRY` do teste do alerta (acima numa sessão, abaixo na seguinte, no mesmo lugar, nas duas operações).
- **A destilação nunca grava ao lado do original, e o auditor nunca é o subagente** — o Koine enumera a raiz da configuração (exige exatamente **um** `.md` de usuário), `agentes/` (todo `.md` é um agente) e a pasta-referências (todo arquivo com `dominios:` entra no índice): um destilado ao lado derruba a sessão, vira agente fantasma ou entra no catálogo. O destilado e a cópia do original ficam numa pasta de auditoria **fora** desses três lugares (`koine trocar preparar`). O auditor é um cliente cru fora do Koine, sem nenhuma variável de entrega de contexto de nenhum adapter: o subagente do Claude Code herda o contexto que o Koine entregou à sessão (medido). Leitura de escopo de **outro** escopo (para saber que pasta pular no índice) é acessória: campo malformado é ignorado e nunca derruba o launch.
- **Remoção é a única operação sem `.bak`, e por isso tem duas travas** — o launch limpa o estoque do mecanismo anterior naquela pasta, e só alcança (a) os nomes que o mecanismo materializava, derivados do `REGISTRY`, **e** (b) o que carrega o nosso marcador. Symlink é reconhecido por **caminho E alvo**: casar só pelo alvo removeria qualquer atalho do usuário apontando para o `CONTEXTO.md`; só pelo caminho removeria um `AGENTS.md` dele apontando para outro lugar. O alvo nunca é tocado. A limpeza é oportunista, por pasta — não há varredura global, e pasta que ninguém abrir pelo Koine mantém o arquivo antigo.
- **Shell no Windows se detecta por execução, e a escadinha é recortada por cliente** — `shell.melhor(aceitos)` devolve o primeiro degrau de `pwsh → powershell → bash → cmd` que a máquina **executa**; presença não responde, porque a estação corporativa tem o `pwsh` no PATH e negado (erro 1260, que estoura na criação do processo e por isso custa quase nada). O `bash` é procurado também **fora do PATH**, na instalação padrão do Git — é onde ele fica sem administrador, e é onde os próprios clientes o acham; um detector por PATH diria "sem bash" numa máquina onde ele funciona. O opencode aceita os quatro degraus (nome curto ou caminho absoluto); o claude aceita PowerShell ou bash e **nunca** `cmd`, e recebe `CLAUDE_CODE_USE_POWERSHELL_TOOL=0` só quando nenhum PowerShell executa; copilot, codex e agy não expõem chave nenhuma — medido, não suposto. `shell.diagnostico` devolve o motivo por degrau porque "não instalado" e "bloqueado pela política" pedem orientações opostas ao usuário.
- **O PATH do usuário é território de terceiro, e o Koine só gere a entrada dele** — `pathenv` escreve em `HKCU\Environment\Path` por `winreg` e **nunca** por `setx`, que trunca em 1024 caracteres em silêncio e grava `REG_SZ`, destruindo as `%VAR%` que o PATH real carrega. **Comparar expande, escrever preserva o cru**: sem expandir, `%USERPROFILE%\.local\bin` não é reconhecido como a pasta já presente e o instalador duplica — medido na bancada. Dedupe **só da nossa entrada exata**; duplicata de terceiro fica byte a byte (decisão do Orlando, 28/08), com **uma exceção nomeada**: a cauda vazia sai quando escrevemos, porque ela vira `;;` no próximo append de quem quer que seja. Escrita negada devolve `FALHOU` e cai na orientação manual — derrubar a instalação por causa do PATH troca um problema pequeno por um grande, e o `garantir` captura `ImportError` junto com `OSError` para que a promessa de "nunca levanta" seja verdadeira. O broadcast é `SendMessageTimeoutW` best-effort, nunca o `SendMessage` bloqueante. Quem conserta a **sessão corrente** é o `install.bat` com o próprio `set` — processo filho não altera o ambiente do pai.
- **O relatório de pré-requisitos decide num lugar e fala em outro** — `prerequisitos.avaliar` devolve achados tipados a partir do `shell.diagnostico` e do `ACEITA_SHELL` que **cada adapter declara**; a prosa mora em `mensagens.py`. Adapter novo sem `ACEITA_SHELL` quebra o teste do `REGISTRY` — tabela paralela envelheceria em silêncio. A distinção `RECUSADO` × `AUSENTE` é o que escolhe a mensagem: "não está instalado" pede *instale*, "existe e a política nega" pede *peça à TI*. Achado de instalação incompleta só sai quando dá para **afirmar** (pasta do codex resolvida pelo `.exe` ou pelo shim); pasta desconhecida fica calada, porque acusar instalação boa manda o usuário refazer o que está certo. O aviso do launch é **uma linha no stderr e não bloqueia** — sessão sem shell ainda entrega contexto e leitura de arquivos —, e vale a mesma limitação do aviso de ficha reposta: em sessão remota pode não chegar. A sonda do `shell` é **memoizada por processo** porque agora há dois consumidores no mesmo launch (o adapter escolhe o shell, o aviso decide se fala): medido na bancada, 408 ms na primeira chamada e 1 ms na segunda.
- **O `name` da skill é contrato de máquina, e a falha dele é silenciosa** — o OpenCode só reconhece a skill se o `name` do frontmatter casar o nome do diretório (`^[a-z0-9]+(-[a-z0-9]+)*$`) e a `description` couber em 1..1024 caracteres. Violação não dá erro: a skill some da lista de disponíveis, o que é bem pior de diagnosticar do que uma exceção. Guardado por `tests/test_vault_habilidades.py` sobre o vault inteiro. Vale para toda skill nova.
- **Skill do vault chega ao harness por cópia, não por symlink** — symlink no Windows exige privilégio de administrador que o público-alvo não tem. A documentação já mentiu sobre isso duas vezes (catálogo e mapa de arquitetura, herança do Go); ao descrever a instalação, dizer cópia.
- **Não commitar binários** — `dist/` e artefatos locais já cobertos pelo `.gitignore`.
- **SSL do Python falha em qualquer SO → fallback curl do sistema** — o OpenSSL da stdlib pode não verificar o cert: no Windows por não buscar o CA intermediário via AIA, no macOS por faltar o bundle de CA. O curl do SO usa o trust store nativo (Schannel/Keychain/CA bundle) e funciona onde o urllib falha. `atualizar` usa esse fallback em `resolver_versao`/`baixar`/sums desde a v0.4.7 (antes era win32-only; a v0.4.6 travava no macOS). Máquina já travada se recupera reinstalando via `install.sh` (100% curl) — `KOINE_VERSAO=... koine atualizar` NÃO resolve (morre igual no download).
- **Lógica nova dentro de `atualizar.aplicar()` só entra em vigor no `atualizar` SEGUINTE, em qualquer SO — não é peculiaridade do Windows.** No POSIX, `aplicar()` roda in-process, no interpretador que já tinha o módulo antigo carregado antes do swap do pyz no disco — trocar o arquivo não recarrega o código em memória. No Windows é mais visível porque o mecanismo é explícito: o "finalizador" que aplica a atualização é uma **cópia do pyz que está saindo**, de propósito, para suportar downgrade (`cli.py::_cmd_atualizar`, comentário no bloco `if sys.platform == "win32"`). Mesma causa da #749 (lista de wrappers montada com o código da versão que estava saindo). Medido ao vivo na v0.18.0: `agente.migrar_default_inequivoco`, chamado de dentro de `atualizar.aplicar()`, não disparou no `atualizar` que introduziu a função — só no próximo. Regra prática: lógica nova em `aplicar()` cuja correção o release **anuncia** só é real a partir do ciclo seguinte; se o efeito precisa valer já no release que o introduz, delegar ao pyz novo via subprocesso (padrão de `_gerar_wrappers_pelo_novo`), não chamar inline.
- **O ritual de release deste repo tem guia próprio, e o gate de bancada tem critério** — `docs/guias/publicar-release.md`. Ele existe porque o ritual de repo de frota não serve aqui: o Koine não tem `production` e vai por tag → Release → instaladores, então o script de bump genérico sai `2` e a conferência é contra a release publicada. **O gate em VM AppLocker é obrigatório quando o diff toca launch, wrappers, `atualizar`, escrita fora do território do Koine (registro, PATH), código Windows-only ou saída em caminho novo** — e dispensável só quando o `git diff --stat` prova que a mudança é inerte para Windows. Sem esse critério o gate foi pulado três vezes por não ter tamanho definido. **Mudança que afeta Windows valida em VM AppLocker antes de release** — self-update (`atualizar`), launch e wrappers. O CI é **POSIX-only e não pega bug Windows-only**: na v0.4.3 o handoff finalizava com o pyz alvo baixado, que pode não ter `--finalizar` → finalizar com cópia do pyz atual. Lab reutilizável: Win11 ARM Enterprise (CrystalFetch + Fusion) com AppLocker escopado a um usuário restrito; o roteiro de montagem fica nos documentos internos do autor, fora deste repositório. **O build de teste vai por tag de pré-release, instalado pelo instalador de verdade — não se copia o `koine.pyz` para a máquina de teste**, e o procedimento inteiro está em `docs/guias/testar-build-em-bancada.md`. O ponteiro está aqui porque a armadilha é silenciosa e reincidente: o `instalar` bakeia nos wrappers o pyz **que está executando**, então validar a partir de uma pasta descartável deixa os seis wrappers apontando para ela, e apagar a pasta quebra a instalação sem nenhum erro na hora.

- **Skill que gera configuração prescreve a forma, não só o resultado** — quatro
  defeitos da v0.10.0 tiveram a mesma origem: a skill descrevia o que produzir e
  deixava a **forma** aberta (nome do provider, chave de relay, caminho do wrapper).
  O agente escolheu bem, e diferente em cada máquina; duas escolhas quebravam em
  silêncio. Quando a decisão precisa ser igual em toda instalação, ela vira campo do
  `koine paseo-info` ou frase imperativa com o valor — nunca "escreva o que fizer
  sentido". E **duas bancadas não são luxo**: os quatro passaram limpos no Windows.
- **Ao mexer no canal do orquestrador, conferir antes os três defaults que mordem** —
  estão em `docs/referencias/paseo.md`, medidos: omitir a chave de relay **expõe** a
  máquina (a doc do produto diz o contrário); o CLI cai na porta padrão e acerta o
  serviço de outro usuário da máquina; e a pasta de configuração é **identidade e
  registro** — movê-la custa o pareamento de todos os aparelhos, sem mensagem de erro.
- **Pendências abertas do acesso remoto** — jd-task **#710** (login do copilot na
  bancada de macOS; é do mantenedor, OAuth por browser). As #708 e #709 fecharam em
  30/08 e saíram na v0.11.0. **Conferir a lista contra o rastreador antes de assumir
  que ela vale** — esta linha já ficou dois dias descrevendo tarefas fechadas.
- **Frontmatter dos docs:** `projeto: koine`, `escopo: repo:koine`,
  `plataforma: "*"` — os 27 passam no validador desde 12/09/2026. **O
  `description` em inglês nos ADRs é deliberado** (ADR
  `20260620-okf-conformance-e-frontmatter`: OKF v0.1 em inglês para campos da
  spec, PT-BR para extensões). O validador o acusa como campo legado; é falso
  positivo aqui, e renomear contraria a decisão do repo.
- **`paseo_ambiente.resolver_executavel` acha o `paseo` real mesmo com PATH
  isolado — o fallback macOS é caminho fixo em disco
  (`/Applications/Paseo.app/Contents/Resources/bin/paseo`), não passa por
  variável nenhuma.** Incidente de 22-24/09/2026: testes e2e que sobem o
  `koine.pyz` como **processo filho real** (subprocess do interpretador,
  não `cli.main()` in-process) isolavam o `PATH` do filho com cuidado —
  irrelevante, porque o fallback acha o Paseo de qualquer jeito, e
  `paseo_app.py` mandava `osascript`/`open` **reais** contra o app em uso,
  sem guarda nenhuma. Duas tentativas de correção por variável de ambiente
  falharam pelo mesmo motivo: vários desses testes constroem `env={}` do
  zero para o filho, sem herdar nada do processo pai — nada que se
  `monkeypatch.setenv` no pytest chega lá. **A correção que funciona é
  arquivo em disco** — `paseo_app.MARCADOR_BLOQUEIO`
  (`/tmp/.koine-testes-bloqueiam-paseo`), único sinal que qualquer processo
  filho, em qualquer máquina, enxerga igual; `tests/conftest.py` cria para
  a sessão de testes inteira (fixture de escopo `session`) e remove no
  fim. Regra para quem tocar `paseo_app.py`, `paseo_ambiente.py` ou
  escrever teste e2e novo que suba o pyz real: **todo caminho que chama
  `osascript`/`open`/o `paseo` CLI de verdade checa o marcador primeiro**
  — e checar só `PATH` no ambiente do subprocesso não é suficiente. Também
  aprendido: patchear `subprocess.run` no módulo errado (`paseo_ambiente.
  subprocess`, que é o MESMO objeto que `subprocess` em qualquer arquivo
  do processo) quebra testes sem nenhuma relação — o filtro certo é por
  **comando** (`_alvo_paseo_real` em `tests/conftest.py`), nunca um
  bloqueio incondicional do módulo.
- **`MARCADOR_BLOQUEIO` só guarda `osascript`/`open`/`paseo` CLI — não o
  caminho de onboarding (`paseo_workspace.py`) que fala com o daemon
  direto.** Medido em 29/09/2026, fora da suíte: rodar `koine instalar` de
  verdade (não `pytest`) contra `HOME` isolada em `/tmp`, numa máquina com
  Paseo instalado, criou um projeto e um workspace **reais** no Paseo de
  produção — porque o daemon é serviço único da máquina, não por-`HOME`, e
  o marcador só existe como fixture do `conftest.py` (não protege execução
  manual fora do pytest). Quem for rodar prova viva manual de `koine
  instalar`/`atualizar` numa máquina com Paseo instalado precisa saber
  disso antes: ou evita o passo de onboarding (chamando comando que não o
  aciona, como `koine criar-habilidade`), ou limpa o projeto/workspace
  criado depois (`paseo workspace archive`/`paseo project delete`).
- **`campo_do_status` (`paseo_diagnostico.py`) parseia `chave: valor`
  lowerCamelCase — `listen:`, `daemonVersion:` — não o formato antigo
  capitalizado com espaço (`"Listen"`, `"Daemon Version"`).** Achado da
  prova viva do onboarding via Paseo, 24/09/2026 (commit `f15c08c`): as
  fixtures de teste fabricavam um formato que **nunca bateu com nenhuma
  saída real medida** — `servico.escutando` dava `erro` sempre, em
  qualquer instalação real do Paseo (não só a máquina de teste), e
  `versao.aplicativo_e_daemon` sempre avisava "não publica versão". Quem
  mexer em `campo_do_status` ou em qualquer parser de saída de CLI de
  terceiro: medir a saída real antes de escrever a fixture — o formato já
  mudou pelo menos uma vez entre versões do Paseo (0.8.0 tabular →
  0.9.0 `chave: valor`) e pode mudar de novo.
- **`verificar_voz` (`paseo_diagnostico.py`) lê `features.dictation.stt.provider`,
  o mesmo caminho que `paseo_configurar._preencher` escreve — não
  `daemon.voice.sttProvider`.** Achado do koine-relatos#6, jd-task #1096: o
  caminho antigo nunca bateu com o que o próprio `paseo_configurar` grava nem
  com o Paseo 0.9.2 real (medido pela "Configuração gerada" do relato) —
  `koine paseo-doctor` reportava "ditado não configurado" **sempre**, mesmo
  com o ditado ligado. Mesma família do achado do `campo_do_status` acima:
  fixture de teste nunca verificada contra escrita/saída real. Teste de
  regressão constrói o config via `paseo_configurar.mesclar({})` para os dois
  nunca mais divergirem sem que a suíte acuse. **Não investigado:** o mesmo
  relato também citava `paseo status` respondendo `DAEMON_REQUEST_TIMEOUT` e
  `paseo restart` travando 120s sem concluir — não reproduzido, não atribuído
  a código do Koine; pode ter sido o próprio relator explorando manualmente
  depois de já confuso pelo falso-negativo do ditado. Sem tarefa aberta; se
  reaparecer isolado (sem o sintoma do ditado junto), vale nova investigação.
- **`paseo_ambiente.executar` decodifica a saída do Paseo com `encoding="utf-8",
  errors="replace"` explícitos — nunca depende do locale preferido do SO.**
  Achado do koine-relatos#8, jd-task #1097: `subprocess.run(..., text=True)`
  sem `encoding` decodifica pelo locale do Windows (raramente UTF-8, mesmo com
  a saída do Paseo sendo sempre JSON/UTF-8 por RFC 8259), e um byte fora do
  locale vira `UnicodeDecodeError` **não capturado** por `_rodar_paseo` (que só
  pega `TimeoutExpired`/`OSError`) — path ou label acentuado na saída do Paseo
  podia derrubar `koine paseo-doctor` inteiro. Mesma disciplina do
  `koine.saida.preparar` (v0.6.3), só que para leitura em vez de escrita.
  **Não investigado, do mesmo relato:** o `[ERRO] N sessão(ões)... não a
  receberam` de `verificar_mcp_nos_agentes` e o `Cannot connect to daemon`
  pós-reinício do Paseo. Medido localmente (macOS, Paseo 0.9.x): sessões
  OpenCode/ACP recebem o MCP normalmente aqui, e a doc oficial do Paseo diz
  que a injeção é na criação da sessão, não assíncrona — o que enfraquece
  tanto "ACP não recebe injeção" quanto "corrida de tempo" como causa, sem
  confirmar nenhuma das duas. Pode ser defeito real do Paseo naquela máquina
  específica (upstream: `getpaseo/paseo#4851`/`#5018` documentam ACP perdendo
  MCP injetado, para outro provider). Sem tarefa aberta.
- **Publicado na v0.13.0 (#874/#887):** o glossário virou conceito
  (`vault/conceitos/glossario.md`), nasceu a `/kn-15-mantem-glossario`, a `kn-99`
  passou a perguntar pelo vocabulário, e **cada adapter passou a liberar as
  raízes que as skills leem e gravam** (config, vault e a pasta-referências da
  sessão). **Antes de mexer em adapter, saiba disto:** metade das skills lê disco
  fora do bundle, e três de cinco clientes negam essa leitura sem quem aprove —
  quebrar `render.raizes_alcancaveis` trava as skills no canal, em silêncio, e a
  suíte não pega (só a matriz na bancada pega).
- **Resíduo declarado (#874):** quem já tinha o vault instalado fica com um
  `habilidades/kn-13-sabatina-plano/FORMATO-GLOSSARIO.md` **órfão** — o `extrair`
  copia e não remove o que saiu do pacote. Medido em 11/09/2026 num HOME isolado.
  Nada aponta mais para ele, e varrer o disco do usuário para apagar um `.md`
  morto é desproporcional. **Se aparecer um segundo caso de arquivo shipped
  removido, a limpeza de estoque vira tarefa própria** — hoje é um arquivo.
- **Publicado na v0.13.0 (#863/#871):** o teto de 200 caracteres na `description`
  do índice, a dedup de entrada entre domínios, o aviso de carga dupla no launch
  e o achado `DESCRICAO_LONGA` do `validar`.
- **`desktop_managed()` (`paseo_diagnostico.py`) decide se é seguro fechar o
  app do Paseo automaticamente — nunca a plataforma.** Medido em 25/09/2026:
  o app e o daemon podem ser indistinguíveis por nome no Windows (ambos
  `Paseo.exe`), então fechar por nome sem checar o campo arriscaria matar os
  dois quando o app não gerencia o daemon. `paseo_app_windows.encerrar()` lê
  o campo AO VIVO antes de cada `taskkill`; `abrir()` é sempre incondicional
  (o campo lê `false` antes de qualquer primeira abertura, sempre — gatear
  ali travaria toda instalação). O checkpoint no macOS (`paseo_app.py`) é
  só observacional — `quit app` nunca corre esse risco, porque opera pelo
  nome do processo via System Events, não por correspondência de PID.
- **`install.bat` podia travar sob tarefa agendada/I-O redirecionado quando
  `python` resolvia para o execution alias do WindowsApps** em vez do
  interpretador real — medido em 28/09/2026, gate de bancada da v0.19.0:
  processo vivo, ocioso, sem retorno por 20+ minutos; funcionava normalmente
  em terminal interativo. Não reproduzia com o caminho explícito do Python
  real. **Corrigido em `main` (`9a41793`), jd-task #1073:** `:testa_python`
  enumera todas as ocorrências de `where <nome>`, filtra qualquer caminho
  com `WindowsApps` e só invoca pelo caminho completo do que sobrar — nunca
  mais pelo nome cru. Revalidado na VM `koine-restrito`, mesma conta e
  mesmo PATH que travava: `install.bat` completo sob `schtasks` em ~21s.
  Chega a quem instala só na **próxima tag** — `install.bat` é asset de
  release, merge em `main` sozinho não propaga.
- **Skill de usuário mora fora do vault, nunca em `vault/habilidades/`** —
  `koine criar-habilidade` (chamado pela skill shipped `kn-05-cria-skill`)
  grava em `~/.config/koine/habilidades/<nome>/SKILL.md`, território do
  usuário, nunca tocado por `instalar`/`atualizar`. A distribuição para os
  harnesses tem rotina própria (`habilidade_usuario.distribuir`, não o
  `instalar_habilidades_detalhado` do vault, que filtra por `kn-` e
  excluiria a skill de usuário por construção) e recusa sobrescrever
  diretório que não carrega a marca `origem: usuario` no frontmatter —
  nunca pisa em skill de terceiro instalada por fora do Koine. Nome de
  skill de usuário não pode usar o padrão `kn-<dois dígitos>-`, reservado
  ao catálogo do produto. Detalhe: ADR
  `20260929-habilidade-de-usuario-fora-do-vault.md`.

## Família `kn-2N` espelha o `jd-cria-design` do brain

As três skills de marca (`kn-21`/`kn-22`/`kn-23`) são a versão portável do skill interno `jd-cria-design` do Jedi Brain: mesma doutrina, dependências públicas (`npx @google/design.md`, `imagio`, `prelo`) e destinos em pasta-referências de escopo em vez de taxonomia do brain.

As duas famílias compartilham o mapeamento `DESIGN.md → tokens do prelo`. **Mudança no `MAPA-TOKENS.md` do `jd-cria-design` toca a `kn-23` também** — e vice-versa. Não há mecanismo de sincronia; é conferência manual quando o vocabulário de tokens do prelo mudar.

Estavam em sincronia em 2026-08-09, quando o prelo v1.1.0 moveu a estrutura CSS para a ferramenta e ambas passaram a emitir `tokens.css`.

**Versões mínimas das ferramentas externas:**

- `prelo` ≥ **1.2.0** para a `/kn-24-gera-pdf` — resolve caminho relativo contra a pasta do `.md`. Abaixo dela a skill não funciona sem contorno, e o contorno passou a ser nocivo: reescrever link relativo para absoluto faz o prelo gravar o caminho da máquina de origem dentro do PDF.
- `prelo` ≥ **1.2.1** para logo de marca na `/kn-23-gera-marca-prelo` — a cópia de `images/` na instalação entrou nessa versão. Antes dela a imagem ficava para trás e a regra CSS apontava para o vazio.

## Decisões locais divergentes (técnicas)

- **PyYAML vendorizado, não pip-instalado** — o pyz precisa ser autocontido numa máquina que só tem o interpretador; `src/koine/_vendor/` entra no `sys.path` do pacote.
- **Wrappers kn-\* bakeiam o interpretador absoluto** — `python3` puro no PATH pode ser um Python antigo (macOS: 3.9); o `instalar` grava `sys.executable` no wrapper.

## Como contribuir

1. Issue ou discussão antes de mudança não-trivial.
2. Branch a partir de `main`.
3. Commits em conventional commits, mensagens em inglês.
4. `.venv/bin/pytest -q` verde antes de abrir PR.
5. PR descreve motivação + mudança + plano de teste.
6. Para mudança arquitetural (interface pública, layout de pastas, decisões de módulo), abrir ADR em `docs/decisoes/`.
7. Publicar release segue `docs/guias/publicar-release.md` — o gate, a sequência e a verificação de efeito. Validar numa máquina que não é a de desenvolvimento segue `docs/guias/testar-build-em-bancada.md`.

## Referências

- [`README.md`](README.md) — visão de produto, instalação, exemplo de uso
- [`docs/decisoes/`](docs/decisoes/) — ADRs
- [`docs/referencias/`](docs/referencias/) — schema do `CONTEXTO.md`, comandos CLI
- [`CHANGELOG.md`](CHANGELOG.md) — releases
