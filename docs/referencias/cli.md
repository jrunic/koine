---
descricao: Referência dos comandos do CLI koine e dos wrappers de cliente IA
id: 202606261001
tipo: referencia
status: ativo
projeto: koine
escopo: repo:koine
plataforma: "*"
dominios: [tecnologia]
tags: [referencia, cli, kn-agente]
---

# Referência — CLI

## `koine` — motor administrativo

### `koine instalar [flags]`

Comando único de configuração inicial. Executa as fases:

1. **Extração do vault** — `vault/` do zip de distribuição (ao lado do `koine.pyz`) → `~/.local/share/koine/`
2. **Plantio de domínios canônicos** — `~/.config/koine/dominios/` (universal, negocio, tecnologia, pessoal)
3. **Wrappers de cliente** — `koine` + `kn-*` em `~/.local/bin/`, invocando o Python detectado na instalação; **no Windows, a pasta entra no `Path` do seu usuário** logo depois, por API do registro — só a entrada do Koine, sem tocar no que é de outros programas
4. **Pasta canônica + alias** — `--pasta-canonica`, ou prompt-com-default (default `~/koine`); cria pasta; registra alias `koine` em `~/.config/koine/aliases.json`; gera `<pasta>/CONTEXTO.md` com `bootstrap: true` a partir de `vault/bootstrap/CONTEXTO.md`
5. **Skills de harness** — detecta clientes IA no PATH; para cada detectado, prompt `Y/n` para instalar skills `kn-*` (ou `--para`, que decide sem perguntar). Se zero detectados, exibe orientação completa (Node.js, Homebrew em macOS, lista dos 5 clientes IA com comandos por OS)
6. **Relatório de pré-requisitos (só Windows)** — por cliente detectado, o que vai funcionar naquela máquina. Informacional: não bloqueia, não pergunta, não muda o código de saída. Cobre o cliente **sem shell** (numa estação que nega o PowerShell, `copilot`, `codex` e `agy` não têm ferramenta de shell, e o Git Bash não os resolve), o Claude **sem Git Bash** (com link, nome do arquivo por arquitetura, sem administrador, e a instrução de manter o local padrão — ele sonda a instalação do Git, não o PATH), a interface do OpenCode quebrada em **ARM64**, e a instalação de **Codex incompleta** (sem o `codex-code-mode-host`, toda ferramenta falha). Zero clientes detectados ainda imprime o relatório

Flags:

- `--force` — alcança os seus `dominios/` em `~/.config/koine/`. O vault shipped divergente já é atualizado sem flag, com o anterior guardado em `~/.cache/koine/backups/<versão>/`.
- `--para=<harness>` — instala skills do harness especificado sem prompt (suportados: `claude`, `agy`, `copilot`, `opencode`, `codex`). Aceita também `todos` (instala em todos os detectados) e `nenhum` (pula a etapa). Valor desconhecido **falha** com a lista, em vez de virar "nenhum harness" em silêncio.
- `--nao-interativo` — não pergunta nada; usa o default de cada decisão.
- `--pasta-canonica=<path>` — responde a fase 4 sem prompt (aceita `~`).
- `--contexto-canonico=preservar|sobrescrever` — o que fazer com um `CONTEXTO.md` divergente na pasta canônica, nos dois casos (bootstrap desatualizado e personalizado).

Idempotente em todas as fases.

**Modo interativo é decidido pela flag, não pelo terminal.** Sem flags, o comando pergunta quando há TTY (`sys.stdin.isatty()`) e aceita defaults quando não há. Toda flag acima **vence** essa inferência: dada a flag, o prompt correspondente não acontece nem com terminal.

Isso existe porque inferir trava automação. Um script que roda o `instalar` de dentro de um terminal interativo — o caso de uma tarefa agendada ou de uma sessão de agente — para no primeiro prompt e fica pendurado **sem erro**. O contorno era redirecionar o stdin (`< NUL` no Windows, `< /dev/null` no Unix), que é obscuro e específico de plataforma.

Exemplo de instalação inteiramente declarada:

```bash
koine instalar --nao-interativo --pasta-canonica ~/trabalho/koine --para todos
```

### `koine definir-agente <nome> [pasta] [--default]`

Grava qual agente a pasta usa, no campo `agente:` do frontmatter do
`CONTEXTO.md`. Com `--default`, grava `agente-default:` no seu arquivo de
usuário, valendo para toda pasta que não declare um.

A escrita preserva o resto do frontmatter e guarda o conteúdo anterior num
`.bak` ao lado antes de gravar. Gravar o mesmo valor que já está lá não toca no
arquivo. Pasta cujo `CONTEXTO.md` não tem ficha (o bloco `---` no topo) é
recusada com orientação — o comando não cria ficha por conta própria.

- `--default` — grava no arquivo do usuário em vez da pasta.

### `koine atualizar [--force]`

Self-update para a última release. Fases:

1. **Resolução da versão** — segue o redirect de `releases/latest` do github; ou usa a tag fixada em `KOINE_VERSAO`. No-op quando já na versão-alvo (a menos de `--force`).
2. **Download + verificação** — baixa `koine-<versao>.zip` e `SHA256SUMS` (do github ou de `KOINE_BASE_URL`) e valida o hash antes de aplicar.
3. **Aplicação** — reaproveita o caminho de instalação: refresca o vault shipped preservando os `dominios` do usuário, regenera os wrappers e reinstala skills nos harnesses detectados.
4. **Auto-troca do pyz** — in-process no POSIX; no Windows delega a um processo-filho da versão nova (stdio em log em `~/.cache/koine/atualizar.log`), sem trampolim `.bat`/`.ps1`.

**Ordem e discos.** O pyz novo é copiado para um temporário no mesmo diretório do pyz instalado, antes de qualquer outra coisa; depois vem o vault, e o pyz só entra no fim, por troca no mesmo diretório. Falha ao preparar o pyz (disco cheio, permissão) deixa a instalação inteira na versão antiga. Falha na extração do vault deixa o pyz antigo, e rodar `koine atualizar` de novo conserta.

**Versão `0.21.0` ou anterior, com `/tmp` em outro disco.** Nessas versões o `atualizar` falha com `Invalid cross-device link` e pode deixar o vault novo com o programa antigo. A correção só vale a partir da versão que a traz, e o `atualizar` que a entrega ainda roda o código antigo. Para chegar a ela, aponte o diretório temporário para o mesmo disco da instalação: `TMPDIR=$HOME/.cache/koine-tmp koine atualizar` (crie a pasta antes), ou rode o `install.sh`. Se o vault já ficou novo e o programa antigo, repita o comando com `--force`.

Execução 100% Python — nenhum `.bat`/`.ps1`/powershell — para políticas que bloqueiam executáveis e powershell.

Flags:

- `--force` — reinstala mesmo quando já na versão-alvo.

Variáveis de ambiente:

- `KOINE_VERSAO=vX.Y.Z` — fixa a versão-alvo (pula a resolução `latest`).
- `KOINE_BASE_URL=<url>` — espelho de onde baixar o zip/`SHA256SUMS`, para ambientes com github bloqueado.

No Windows, se o download direto do github falhar por cadeia de certificado incompleta (o OpenSSL da stdlib não busca o CA intermediário via AIA), o download cai automaticamente para o `curl.exe` do sistema (Schannel, faz AIA); persistindo a falha, a mensagem orienta rodar Windows Update ou usar `KOINE_BASE_URL`.

### `koine gerar <agente> [pasta] [--para <cliente>]`

Materializa o arquivo de contexto **na pasta**, sem abrir o cliente. É o modo
skills: ambientes onde não há wrapper para configurar ambiente, e o arquivo na
pasta é a única via de entrega. Serve também para depurar o que a sessão veria.

- `<agente>` — nome do agente (`hermes` ou agente operacional do usuário).
- `[pasta]` — opcional; default é `pwd`.
- `--para <cliente>` — para qual cliente gerar (`claude`, `agy`, `codex`,
  `copilot`, `opencode`). Default: `claude`.

O arquivo nasce com duas marcas: a primeira diz que é do Koine, a segunda que foi
**gerado a pedido** — e é ela que impede a limpeza automática de removê-lo quando
você abrir uma sessão pelo `kn-<cliente>` na mesma pasta.

Se já houver um arquivo seu no caminho, ele é preservado em `<nome>.bak` antes,
com aviso.

### `koine mostrar <agente> <pasta>`

Imprime em stdout o contexto resolvido — usuário, agente, escopo, índices, contexto local. Não escreve arquivo.

### `koine validar [pasta]`

Varre o frontmatter de todo `.md` sob `~/.config/koine/` e sob `pasta` (default: a atual) e reporta o que está torto. Não escreve nada.

Três estados de achado:

- **⚠ reparável** — YAML inválido que o Koine lê reparando (valor com `:` sem aspas). A sessão funciona; o arquivo continua inválido para qualquer outra ferramenta.
- **✗ inválido** — nem o reparo salva (TAB no lugar de espaço, indentação quebrada, bloco que não é `chave: valor`). Nomeia linha e coluna.
- **✗ sem ficha** — `CONTEXTO.md` sem `escopo:` no frontmatter (inclusive quando o bloco `---` sumiu inteiro). É o estado que impede a pasta de abrir sessão. Só vale para `CONTEXTO.md`; `bootstrap: true` não é achado, e demais `.md` não precisam declarar escopo.

O critério de "sem ficha" é o mesmo que o launch usa para decidir se auto-guia a pasta (`bootstrap.estado_do_fm`) — uma definição só, para a ferramenta que avisa antes não discordar da que barra na hora.

Sai `0` quando não há nada a corrigir e `1` quando há — serve de gate em script.

Quando o projeto da pasta tem memória guardada pelo Claude Code, o relatório termina com uma seção `Memória da ferramenta:` (a raiz do projeto, o diretório da memória e a data de cada arquivo). A seção é **informativa**: não conta como achado e **não muda o código de saída**. Quem desligou a trava (`memoria-da-ferramenta: livre`) não a recebe. O guia [Corrigir uma instalação que usa a memória da ferramenta](../guias/corrigir-instalacao-com-memoria-da-ferramenta.md) diz como migrar o conteúdo.

Com `--corrigir`, os arquivos **reparáveis** são normalizados no disco: o valor ganha aspas, o original vai para `<arquivo>.bak` e o resto do arquivo fica byte a byte igual. Os **inválidos** e os **sem ficha** nunca são reescritos: o Koine só mexe no que sabe consertar, e continua saindo `1` enquanto sobrar algum. Escolher o escopo de uma pasta é decisão do usuário e não se chuta — a saída ali é abrir sessão na pasta e deixar o Hermes repor a ficha preservando o conteúdo.

Os arquivos de configuração que o launch carrega (`CONTEXTO.md` da pasta, escopo, domínio) já são normalizados sozinhos ao abrir a sessão. A pasta-referências fica de fora do automático de propósito: reescrever a sua base de conhecimento é coisa que o Koine só faz quando você pede.

Para cada pasta dada, o relatório traz também a seção `Peso do contexto:`, com o tamanho em KB de cada camada da sessão que a pasta abriria (usuário, ambiente, agente, escopo, referências, contexto da pasta) e a marca `acima da referência` nas que passaram da referência de tamanho (que não é limite). É a mesma medida que o launch usa para avisar o agente, e é **informativa**: não conta como achado e não muda o código de saída. Os índices são medidos como estão no disco, sem regenerar; o launch os regenera antes de medir. O arquivo do Koine e o agente Hermes moram no vault instalado, aparecem na lista e nunca alertam.

### `koine trocar preparar <arquivo> <pasta-de-auditoria> --tipo <tipo>` e `koine trocar aplicar <pasta-de-auditoria>`

A troca de um arquivo de contexto (`contexto`, `usuario`, `agente` ou `ambiente`) pelo seu destilado, sem perder o original. É o último passo da destilação do contexto.

- **`preparar`** copia o arquivo para a pasta de auditoria (que precisa estar vazia ou não existir, e ficar **fora** da configuração do Koine e de qualquer pasta-referências), grava o `MANIFESTO.json` (hash do original, marcador sorteado, caminho do alvo) e imprime o marcador.
- **`aplicar`** confere e só então troca: o arquivo vivo não pode ter mudado desde o `preparar`; o `destilado.md` precisa carregar a mesma ficha (frontmatter) do original; o `relatorio.json` do auditor precisa ser desta pasta (marcador) e do destilado atual (hash); e nenhum erro, invenção ou omissão alta ou média pode estar `aberto`. Valor que o comando não reconhece (tipo, gravidade ou situação fora dos possíveis, item sem `id`) é entrada inválida (`2`), nunca "não aberto"; `cortado-de-proposito` só fecha omissão média, e erro, invenção e omissão alta têm de voltar ao destilado (`resolvido`). A cópia do original vai para `<arquivo>.bak` (livre: nunca sobrescreve um `.bak` anterior), a troca é atômica e o fim de linha do original é preservado. Recusa link simbólico e arquivo do vault instalado.

Códigos de saída: `0` trocado; `2` entrada inválida; `10` falha de escrita (o original continua como estava); `12` alvo ou pasta proibidos; `13` o original mudou desde o `preparar`; `14` ficha do destilado diferente da do original; `15` relatório de outra pasta ou de um destilado que mudou; `16` itens em aberto no relatório.

### `koine paseo-workspace <pasta> [--titulo <nome>] [--projeto <nome>]`

Garante que existe projeto e workspace do Paseo apontando para `pasta` —
idempotente: rodar de novo não duplica nada, cobre os três estados (nada
existe, projeto sem workspace, os dois existem).

- `--titulo` vira o nome visível de um projeto **novo, próprio desta
  pasta**; sem ele, usa o nome da pasta.
- `--projeto <nome>` agrupa esta pasta sob um projeto **existente** (ou cria
  um novo com esse nome) — casado por nome, não por path. Use quando várias
  pastas devem compartilhar o mesmo projeto no Paseo. `--projeto`
  prevalece sobre `--titulo` quando os dois são dados.
- Levanta erro (saída 1, sem traceback) se o `paseo` CLI não responder —
  confira `paseo status` e tente de novo.

Usado por `koine instalar` (pasta canônica, sem `--projeto`), pela
`/kn-01-recebe-usuario` (pasta de trabalho real, sem `--projeto`) e pela
`/kn-14-organiza-workspaces` (demais pastas, com `--projeto` quando o
usuário está agrupando).

### `koine versao`

Imprime versão e sai.

## Wrappers de cliente IA — `kn-<cliente> [agente] [pasta]`

Sintaxe canônica para abrir sessão de cliente IA com contexto Koine.

A pasta de trabalho **não recebe arquivo gerado**: cada adapter monta um bundle em
`~/.cache/koine/<cliente>-bundles/<slot>/` e o entrega pelo canal do cliente.

| Wrapper | Cliente lançado | Mecanismo |
|---|---|---|
| `kn-claude` | `claude` | `--add-dir <bundle>`, com o conteúdo **embutido** no `CLAUDE.md` do bundle |
| `kn-agy` | `agy` | `--add-dir <bundle>`, com o conteúdo embutido no `GEMINI.md` do bundle |
| `kn-codex` | `codex` | `-c model_instructions_file=<arquivo do bundle>` |
| `kn-copilot` | `copilot` | `COPILOT_CUSTOM_INSTRUCTIONS_DIRS` apontando para o bundle |
| `kn-opencode` | `opencode` | `OPENCODE_CONFIG` apontando para JSON em `~/.cache/koine/opencode-configs/<slot>.json` + `OPENCODE_DISABLE_CLAUDE_CODE=1` |

**No Windows, o Koine escolhe o shell.** A máquina é sondada por **execução** — presença
não responde, porque a estação corporativa tem o `pwsh` no PATH e negado por política. A
ordem de preferência é `pwsh` → `powershell` → `bash` → `cmd`, recortada pelo que cada
cliente aceita:

O `kn-<cliente>` também **avisa em uma linha**, no stderr, quando o cliente que está subindo
não tem shell naquela máquina — inclusive o `claude` sem Git Bash, onde a linha aponta o
remédio. A sessão **abre assim mesmo**: o contexto chega e o agente lê e escreve arquivos.

| cliente | o que recebe |
|---|---|
| `opencode` | o melhor degrau na chave `shell` do JSON — nome curto, ou caminho absoluto quando o `bash` do Git está fora do PATH |
| `claude` | `CLAUDE_CODE_USE_POWERSHELL_TOOL=0` **quando nenhum PowerShell executa**, para o modelo não escolher uma ferramenta que a política recusa. Onde o PowerShell roda, o Koine não escreve nada |
| demais | nada — não expõem chave de seleção de shell |

### Argumentos

- `[agente]` — **opcional**. Nome do agente Koine (`hermes` ou agente operacional do usuário em `~/.config/koine/agentes/<nome>.md`). Quando informado, vale **só para aquela sessão**: não fica gravado na pasta.

  A leitura dos posicionais é por regra fixa, não por adivinhação:

  | posicionais | leitura | pasta |
  |---|---|---|
  | 0 | resolve pela precedência abaixo | `pwd` |
  | 1 | é **agente** | `pwd` |
  | 2 | agente + pasta | a informada |

  Sem agente informado, a precedência é: campo `agente:` do `CONTEXTO.md` da pasta → `agente-default:` do arquivo do usuário → `hermes`. Vale **só em pasta com `escopo:`**; pasta nova, vazia ou incompleta abre com o Hermes e o agente pedido é ignorado, porque é ele quem conduz o conserto.

  Agente que não existe: informado na linha de comando → erro com a lista dos disponíveis; declarado num arquivo → Hermes com a instrução de corrigir, e **erro** quando não há terminal interativo.
- `[pasta]` — opcional. Resolução em cascata:
  1. `""` ou ausente → usa `pwd`.
  2. Alias em `~/.config/koine/aliases.json` → resolve para path canônico.
  3. Path direto (relativo ou absoluto) que exista → usa.
  4. Fuzzy match em pastas conhecidas → oferece menu (`fzf` se disponível, fallback numerado); oferece salvar alias.

### Onde o contexto é entregue

A sessão **não** recebe arquivo gerado na pasta de trabalho. Cada cliente recebe
o contexto por um canal próprio, a partir de um bundle em
`~/.cache/koine/<cliente>-bundles/<slot>/`:

| cliente | canal |
|---|---|
| `claude` | `--add-dir <bundle>` + variável de diretórios adicionais |
| `agy` | `--add-dir <bundle>` |
| `codex` | `-c model_instructions_file=<arquivo>` |
| `copilot` | `COPILOT_CUSTOM_INSTRUCTIONS_DIRS=<bundle>` |
| `opencode` | `OPENCODE_CONFIG=<json>` com `instructions` apontando o documento composto |

O bundle é derivado: apagá-lo não perde nada, e a sessão seguinte o refaz.

### Sessão aberta por orquestrador

Além do `kn-<cliente>`, a instalação emite `kn-<cliente>-paseo` para os clientes
alcançáveis por um orquestrador de sessões — o caminho para abrir uma sessão
Koine do celular ou do browser.

Esse wrapper difere do humano em três pontos, e só neles:

- **repassa a lista de argumentos do orquestrador intacta**, sem lê-la como
  agente e pasta;
- **lê o agente de `KOINE_AGENTE`**, porque um orquestrador não tem como passar
  argumento posicional. A variável vale **só** por esse caminho, e ausência dela
  é normal — quem resolve o agente aí é a pasta;
- **nunca escreve na sua pasta de trabalho.** Pasta que ainda não é de trabalho
  recebe uma instrução dizendo onde configurá-la, e o arquivo não é tocado.

```
koine paseo-info          # quais clientes têm rota
koine paseo-info --json   # a mesma coisa, para ferramenta consumir
```

Ele devolve, por cliente: o **identificador dos dois entries** de provider, o nome do
**wrapper** e o tipo do provider. Os identificadores são prescritos aqui, não
escolhidos por quem configura — nome inventado diverge entre máquinas, e ferramenta
que um dia precise ler ou consertar essa configuração encontraria dois vocabulários
para a mesma coisa.

**Nem todo cliente tem rota, e configurar um que não tem falha em silêncio:** o
provider fica disponível, abre sessão e responde — sem contexto nenhum. É por
isso que o wrapper só existe para quem foi medido.

Na primeira sessão de cada pasta, o arquivo que o mecanismo anterior deixava lá
(`CLAUDE.md`, `GEMINI.md`, `AGENTS.md`, `.github/copilot-instructions.md`) é
removido, com aviso — **só** quando carrega o marcador do Koine. Arquivo seu,
sem o marcador, fica onde está.

### Conflitos em arquivos gerenciados

Vale para o `koine gerar` e para o `CONTEXTO.md` que o modo bootstrap materializa:

- Arquivo gerado pelo Koine (marcador `<!-- gerado por kn-agente -->` na 1ª linha) → regenerado sem backup.
- Arquivo do usuário → preservado como `<nome>.bak` (nunca sobrescreve um `.bak` existente) com aviso em stderr.
- Symlink apontando para outro alvo, ou diretório no lugar do arquivo → aborta com mensagem clara.

### Modo bootstrap

Três caminhos disparam carregamento reduzido (sem escopo nem domínios):

**1. Bootstrap implícito** — pasta sem `CONTEXTO.md`:

1. Wrapper detecta ausência do arquivo.
2. Sempre usa `hermes` (independente do `<agente>` passado).
3. Gera contexto reduzido: usuário + KOINE.md + Hermes.
4. Lança o cliente.

Hermes guia o usuário a criar o contexto via `/kn-02-mantem-catalogo` (fluxo contexto).

**2. Bootstrap explícito** — `CONTEXTO.md` com `bootstrap: true` no cabeçalho:

1. `Resolver` lê o arquivo e detecta o flag.
2. Bypassa validação de escopo/dominios obrigatórios.
3. Carrega contexto reduzido + **inclui o corpo do CONTEXTO.md** (com instruções para Hermes).
4. Força agente Hermes (emite warning se `<agente>` solicitado era outro).
5. Lança o cliente.

Este caminho é usado pelo `koine instalar` para a pasta canônica `~/koine` — o `CONTEXTO.md` gerado instrui Hermes a iniciar `/kn-01-recebe-usuario` automaticamente. Ao final do onboarding, `/kn-01` reescreve o `CONTEXTO.md` substituindo `bootstrap: true` pelo escopo `koine` real, e o caminho de bootstrap explícito deixa de disparar.

**3. Pasta com `CONTEXTO.md` sem `escopo:`** — o arquivo existe, é legível, mas
o frontmatter não declara escopo (nem `bootstrap: true`):

1. `classificar` devolve o estado `incompleto`.
2. O Koine **não toca no `CONTEXTO.md`** — ele é do usuário. Escreve só o arquivo
   do harness, como em qualquer sessão; os adapters de bundle não criam symlink.
3. Carrega contexto reduzido + a instrução `vault/bootstrap/pasta-incompleta.md`
   **e** o `CONTEXTO.md` original, para o agente ler o conteúdo existente.
4. Força agente Hermes.
5. Lança o cliente. Hermes conduz `/kn-02-mantem-catalogo` **Fluxo 3b**
   (atualizar existente), preservando o conteúdo e acrescentando o escopo.

Até a v0.6.0 esse estado era erro fatal com instrução para o usuário editar YAML
à mão — o que travou um usuário em produção.

### Estados de uma pasta de sessão

| Estado | O que é | O que o launch faz |
|---|---|---|
| `valido` | `escopo:` declarado | sessão normal |
| `bootstrap` | `bootstrap: true` | bootstrap explícito (caminho 2) |
| `ausente` / `vazio` | sem arquivo, ou vazio | materializa CONTEXTO de bootstrap (caminho 1) |
| `incompleto` | legível, sem `escopo:` | auto-guia sem tocar no arquivo (caminho 3) |
| `malformado` | YAML irreparável ou ilegível | erro com arquivo/linha/coluna; preserva |

Usuário ainda **não** onboardado cai em redirect para `koine instalar` nos estados
`ausente`, `vazio` e `incompleto` — o Koine nunca dispara `/kn-01` numa pasta
arbitrária.

Ver ADR `20260627-bootstrap-flag-em-contexto-md.md`.

### `koine instalar-habilidades --para=<harness>`

Caminho administrativo separado para instalar (symlinkar) skills `kn-*` no harness alvo. Útil quando você instalou um cliente IA **depois** do `koine instalar` inicial e quer adicionar as skills sem re-rodar a instalação inteira.

Harnesses suportados:
- `claude` → `~/.claude/skills/`
- `agy` → `~/.gemini/antigravity-cli/skills/`
- `copilot` → `~/.copilot/skills/`
- `opencode` → `~/.config/opencode/skills/`

`koine instalar` chama esta lógica internamente; uso direto é só para casos pontuais.

## Estrutura de configuração em runtime

```
~/.local/share/koine/           # vault readonly (XDG_DATA_HOME)
~/.config/koine/                # config do usuário (XDG_CONFIG_HOME)
  <nome>.md                     # arquivo do usuário
  escopos/<slug>.md
  dominios/<dom>.md
  agentes/<nome>.md
  ambiente/ambiente.md          # fatos do ambiente do usuário (camada de contexto)
  aliases.json
~/.cache/koine/                 # cache descartável (XDG_CACHE_HOME)
  copilot-bundles/<slot>/
  opencode-configs/<slot>.json
```

XDG vars (`XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `XDG_CACHE_HOME`) são respeitadas em todos os SOs (inclusive macOS e Windows). Ver ADR [`20260621-estrutura-config-koine.md`](../decisoes/20260621-estrutura-config-koine.md).

### Campos opcionais do arquivo do usuário

O arquivo do usuário (`~/.config/koine/<nome>.md`) aceita, no bloco do topo:

- `agente-default:` — o agente que abre quando nem o comando nem a pasta dizem qual (grava-se com `koine definir-agente --default`).
- `memoria-da-ferramenta: livre` — desliga a trava que impede o Claude Code de gravar memória própria. Sem o campo, ou com outro valor, a trava vale onde o projeto não tem memória. Ver [Por que o agente não usa a memória da ferramenta](../explicacoes/por-que-o-agente-nao-usa-a-memoria-da-ferramenta.md).
