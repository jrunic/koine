---
descricao: Referência das skills kn-* distribuídas no vault — propósito, trigger, quando invocar, o que produz
id: 202606280002
tipo: referencia
status: ativo
projeto: koine
escopo: repo:koine
plataforma: "*"
dominios: [tecnologia]
tags: [referencia, habilidades, skills, kn]
---

# Referência — Habilidades

## Visão geral

Koine distribui **17 skills** no vault (`vault/habilidades/kn-NN-*/SKILL.md`), instaladas em `~/.local/share/koine/habilidades/` pelo `koine instalar` e **copiadas** dali para a pasta de skills de cada harness detectado (ex: `~/.claude/skills/`, `~/.config/opencode/skills/`).

**Todo agente Koine pode e deve usar as skills `kn-*`.** Elas são do método, não de um agente — ficam instaladas no harness e disponíveis em qualquer sessão, com Hermes ou com um agente operacional derivado.

O **Hermes** é o agente **recomendado** para as tarefas do próprio Koine, em especial as de grande monta — onboarding, criação de escopo, mudança estrutural do catálogo. Recomendado, não exclusivo: ele vive na pasta canônica `~/koine` (alias `koine`) e é onde essas operações ficam mais confortáveis.

O `/kn-99-encerra-sessao` é o caso mais claro do princípio: **fecha toda sessão, com qualquer agente.** Não é ritual do Hermes — é o que transforma a sessão em memória para o usuário do futuro.

Na prática cada agente privilegia o que a sua especialidade pede — um agente de redação alcança `/kn-11` e `/kn-99` com muito mais frequência que `/kn-02` —, mas isso é tendência de uso, não permissão. Ver `conceitos/agentes.md` no vault.

> **Nota sobre paths:** este documento usa `~/` como atalho para HOME. Em Windows, `~` expande para `%USERPROFILE%` (ex: `~/.local/share/koine/` → `C:\Users\<você>\.local\share\koine\`). Convenção definida em ADR `20260621-estrutura-config-koine.md` (decisão 1 — XDG puro em todos os SOs).

## Numeração

Bloco numérico significa categoria de uso:

| Bloco | Categoria | Frequência |
|---|---|---|
| `kn-01` a `kn-09` | Jornada inicial + manutenção da estrutura Koine | Raro |
| `kn-11` a `kn-19` | Operações cotidianas durante o trabalho | Frequente |
| `kn-21` a `kn-29` | Marca e design — identidade visual do escopo | Pontual |
| `kn-31` a `kn-89` | Reservado para famílias futuras | — |
| `kn-99` | Fechamento de sessão | Sempre por último |

Espaço entre blocos permite adicionar skills futuras sem renumeração cascata.

## Tabela compacta

| Skill | Trigger | Frequência | Propósito |
|---|---|---|---|
| **kn-01-recebe-usuario** | `/kn-01-recebe-usuario` | 1× por usuário | Onboarding inicial — configura arquivo do usuário, primeiro escopo, primeira pasta de trabalho, primeiro agente operacional |
| **kn-02-mantem-catalogo** | `/kn-02-mantem-catalogo` | Quando precisa criar/ajustar | Manutenção pontual da estrutura — 4 fluxos individuais (arquivo do usuário, escopo, contexto de pasta, domínio) |
| **kn-03-cria-agente** | `/kn-03-cria-agente` | Quando emerge tipo de sessão recorrente com voz distinta | Criar agente operacional derivado especializado em um tipo de trabalho |
| **kn-04-conecta-o-paseo** | `/kn-04-conecta-o-paseo` | 1× por máquina — opcional | Preparar o acesso de fora do computador: detecta quais clientes têm caminho, escreve os providers, deixa o ditado em português e conduz o pareamento do celular |
| **kn-05-cria-skill** | `/kn-05-cria-skill` | Quando um fluxo se repete e nenhuma kn-NN cobre | Criar skill própria do usuário — entrevista o procedimento e materializa um SKILL.md fora do vault, distribuído a cada cliente IA |
| **kn-06-transfere-conhecimento** | `/kn-06-transfere-conhecimento` | Raro — quando alguém vai assumir projetos de outra pessoa | Levar o conhecimento de um agente para o agente de outra pessoa, por projetos escolhidos, com a decisão da dona item a item: inventário, sensível e credencial, memória da ferramenta migrada, pacote com manifesto e roteiro, e a recepção no destino |
| **kn-07-destila-contexto** | `/kn-07-destila-contexto` | Raro — quando um arquivo de contexto cresceu demais | Reescrever mais curto um arquivo de contexto (a pasta, o usuário, o agente ou o ambiente), com números conferidos por comando, auditoria por outro agente de contexto limpo e troca por `koine trocar` com cópia do original |
| **kn-11-mantem-referencia** | `/kn-11-mantem-referencia` | Frequente — durante o trabalho real | Catalogar conhecimento (pessoa, decisão, aprendizado, evento) na pasta-referências do escopo atual |
| **kn-12-prepara-contexto** | `/kn-12-prepara-contexto` | Quando o binário não está disponível | Gerar `CLAUDE.md` e índices de domínio no modo skills |
| **kn-13-sabatina-plano** | `/kn-13-sabatina-plano` | Quando é preciso entender antes de decidir | Entrevista socrática que confere o que o usuário afirma contra a evidência real, afia o vocabulário no `GLOSSARIO.md` e registra a decisão que passa nos três critérios |
| **kn-14-organiza-workspaces** | `/kn-14-organiza-workspaces` | Quando nasce pasta de trabalho | Registrar pastas no Paseo — projeto, nome e workspace — para abri-las do celular |
| **kn-15-mantem-glossario** | `/kn-15-mantem-glossario` | Quando a mesma coisa é chamada de dois jeitos | Criar ou atualizar o `GLOSSARIO.md` do trabalho — cada termo com um sentido só, os sinônimos que ficam de fora e as fronteiras entre conceitos |
| **kn-16-agenda-trabalho** | `/kn-16-agenda-trabalho` | Quando um trabalho deve rodar sozinho | Agendar no Paseo com --cwd da pasta de trabalho e timezone explícito |
| **kn-17-trata-erro** | `/kn-17-trata-erro` | Quando um erro trava a sessão | Consultar o catálogo de erros conhecidos e, se não resolver, montar e enviar um relato redigido, com confirmação, por uma cascata de 3 degraus de transporte |
| **kn-21-escreve-design** | `/kn-21-escreve-design` | 1× por marca, revisada quando a identidade muda | Escrever o `DESIGN.md` da marca na pasta-referências do escopo |
| **kn-22-gera-imagem** | `/kn-22-gera-imagem` | Quando a sessão precisa de peça visual | Compor prompt a partir do `DESIGN.md` e gerar imagem via `imagio` |
| **kn-23-gera-marca-prelo** | `/kn-23-gera-marca-prelo` | 1× por marca, regerada quando o `DESIGN.md` muda | Derivar `tokens.css` + `config.json` + fontes para o `prelo` |
| **kn-24-gera-pdf** | `/kn-24-gera-pdf` | Frequente — sempre que há documento a entregar | Converter um `.md` em PDF na marca, resolvendo imagens e frontmatter |
| **kn-99-encerra-sessao** | `/kn-99-encerra-sessao` | Sempre, ao final da sessão | Sintetizar a sessão, escrever diário, distribuir aprendizados para os destinos canônicos |

---

## `kn-01-recebe-usuario`

**Roda 1× por usuário** — primeira sessão com Koine.

Meta-skill que conduz o primeiro contato do usuário com Koine. Orquestra 4 rodadas de entrevista, materializa todos os arquivos canônicos da instalação inicial e entrega o usuário pronto para invocar seu próprio agente operacional.

**Inputs:**
- Pasta canônica criada pelo `koine instalar` com `CONTEXTO.md` contendo `bootstrap: true`
- Sessão aberta com Hermes nessa pasta

**Outputs:**
- `~/.config/koine/<primeiro-nome>.md` (arquivo do usuário)
- `~/.config/koine/escopos/<apelido>.md` (primeiro escopo)
- `<pasta-de-trabalho>/CONTEXTO.md` (primeira pasta de trabalho real)
- `~/.config/koine/agentes/<nome>.md` (primeiro agente operacional)
- `~/.config/koine/escopos/koine.md` (escopo permanente da pasta canônica)
- `<pasta-canonica>/CONTEXTO.md` reescrito sem `bootstrap: true`

**Skills relacionadas:**
- `/kn-03-cria-agente` — invocada na Rodada 4 para criar o primeiro agente
- `/kn-02-mantem-catalogo` — para atualizações posteriores

**SKILL.md:** `~/.local/share/koine/habilidades/kn-01-recebe-usuario/SKILL.md`

---

## `kn-02-mantem-catalogo`

**Roda quando precisa criar ou ajustar uma peça isolada** da estrutura Koine.

Skill de manutenção. Quatro fluxos individuais que o usuário invoca quando precisa criar ou ajustar algo sem passar pelo onboarding inteiro de novo.

**Quando invocar:**
- Ganhou um novo cliente → criar novo escopo
- Abriu um novo projeto dentro de um escopo → criar nova pasta de trabalho com `CONTEXTO.md`
- Estilo de comunicação mudou → atualizar arquivo do usuário
- Apareceu área de atuação não coberta pelos domínios canônicos → criar domínio novo

**Inputs:**
- Onboarding inicial já completo (`/kn-01-recebe-usuario` rodado)
- Escolha do fluxo (1-4)

**Outputs (dependem do fluxo escolhido):**
- Fluxo 1 (arquivo do usuário) — atualiza `~/.config/koine/<nome>.md`
- Fluxo 2 (escopo) — cria/atualiza `~/.config/koine/escopos/<apelido>.md` + pasta de referências
- Fluxo 3 (contexto) — cria/atualiza `<pasta>/CONTEXTO.md` em nova pasta de trabalho
- Fluxo 4 (domínio) — cria `~/.config/koine/dominios/<dom>.md`

**Skills relacionadas:**
- `/kn-01-recebe-usuario` (pré-requisito)
- `/kn-03-cria-agente` (criação de agente é skill separada, não fluxo aqui)

**SKILL.md:** `~/.local/share/koine/habilidades/kn-02-mantem-catalogo/SKILL.md`

---

## `kn-03-cria-agente`

**Roda quando emerge tipo de sessão recorrente** com voz e calibragens distintas dos agentes existentes.

Cria um agente operacional derivado especializado em um tipo de trabalho (código, redação, coaching, análise financeira, gestão de agenda, etc.). Hermes opera o método; agentes derivados operam o trabalho.

**Quando invocar:**
- Pela `/kn-01-recebe-usuario` na rodada final (primeiro agente operacional)
- Diretamente quando você percebe que precisa de um agente novo com identidade própria

**Inputs:**
- Arquivo do usuário existente
- Compreensão do tipo de sessão que o agente conduzirá

**Outputs:**
- `~/.config/koine/agentes/<nome>.md` com 8 seções (identidade, âncora ficcional opcional, foco operacional, tom e registro, calibragens, mecânica de sessão, o que não faz, como se refere ao usuário)

**Processo (8 sub-rodadas):**
1. Identidade — nome humano, slug, descrição
2. Âncora ficcional (opcional) — personagem que captura o espírito
3. Foco operacional — tipos de sessão, skills favorecidas
4. Tom e registro — formal/direto/exploratório, idioma, tamanho
5. Calibragens — comportamento em situações específicas
6. Mecânica de sessão — abertura, decisão, fechamento
7. O que NÃO faz — limites de comportamento
8. Como se refere ao usuário — nome próprio, pronome, momentos de uso

**Skills relacionadas:**
- `/kn-01-recebe-usuario` (invoca na Rodada 4)
- `/kn-02-mantem-catalogo` (Onda 2+ pode trazer fluxo de edição)

**SKILL.md:** `~/.local/share/koine/habilidades/kn-03-cria-agente/SKILL.md`

---

## `kn-05-cria-skill`

**Roda quando um fluxo de trabalho se repete** e nenhuma skill shipped
(`kn-NN`) cobre o caso.

Cria uma skill própria do usuário — procedimento reutilizável, invocável
como `/<nome>`, materializado fora do vault e distribuído a cada cliente IA
detectado na máquina.

**Quando invocar:**
- O mesmo procedimento foi repetido pela segunda vez
- Nenhuma skill existente (shipped ou de usuário) cobre o fluxo

**Inputs:**
- Descrição do fluxo de trabalho a virar skill

**Outputs:**
- `~/.config/koine/habilidades/<nome>/SKILL.md` (arquivo canônico)
- Cópia em cada cliente IA detectado (`~/.claude/skills/<nome>/`, etc.)

**Skills relacionadas:**
- `/kn-03-cria-agente` — mesmo padrão de entrevista, para agente em vez de
  skill

**SKILL.md:** `~/.local/share/koine/habilidades/kn-05-cria-skill/SKILL.md`

---

## `kn-06-transfere-conhecimento`

**Roda quando outra pessoa vai assumir projetos** que o seu agente conhece,
e ela também usa o Koine.

Conduz a transferência nos dois papéis. Na **origem**: verifica a memória da
ferramenta, inventaria o que cada projeto precisa, lista o dado sensível e a
credencial, pede a decisão da dona item a item e monta um pacote com
manifesto e roteiro. No **destino**: confere o pacote, trata as colisões,
destila por acréscimo nos arquivos do dono e testa com uma rotina real.
Credencial, rotina agendada, o vault e as skills `kn-*` não passam; o
histórico do git, as cópias `.bak` e o que está atrás de link também não.

**Quando invocar:**
- Origem: a pessoa decidiu passar projetos e abriu um workspace só para isso
- Destino: o pacote chegou

**Inputs:**
- Origem: as pastas dos projetos e as decisões da dona
- Destino: o pacote `.zip`

**Outputs:**
- Origem: o pacote com `MANIFESTO.json` e `ROTEIRO.md`
- Destino: a pasta de recebimento conferida, as pastas dos projetos e os
  arquivos do dono acrescidos

**Exige:** Python 3.9 ou maior. O script `koine_transferencia.py` mora ao
lado do `SKILL.md`.

**Skills relacionadas:**
- `/kn-02-mantem-catalogo` e `/kn-11-mantem-referencia` — onde a memória da
  ferramenta é migrada antes

**SKILL.md:** `~/.local/share/koine/habilidades/kn-06-transfere-conhecimento/SKILL.md`

---

## `kn-07-destila-contexto`

**Roda quando um arquivo de contexto cresceu demais**: o aviso «Peso do
contexto» apareceu na sessão, o `koine validar` mostrou uma camada acima da
referência, ou o arquivo virou um log.

Conduz a destilação de um arquivo por vez: mede o peso por camada, escreve o
destilado numa pasta de auditoria **fora** da configuração do Koine, confere
por comando que nenhum número foi arredondado, trocado ou perdido sem
justificativa, manda outro agente de contexto limpo ler o original item a item,
roda o teste de efeito e só então troca o arquivo com `koine trocar`, que guarda
o original em `.bak`. A decisão sobre cada omissão média é do dono do arquivo.
O índice e o glossário não se destilam, e o arquivo do Koine e o agente Hermes,
que moram no vault, também não.

**Quando invocar:**
- O agente avisou do peso do contexto, ou você viu a camada acima da referência
- Depois de receber um pacote de transferência, se o arquivo do dono passou da
  referência

**Inputs:**
- O arquivo a destilar (`CONTEXTO.md`, usuário, agente ou ambiente)

**Outputs:**
- O arquivo destilado no lugar, o original em `<arquivo>.bak`, o relatório da
  auditoria e o placar do teste de efeito no diário da sessão

**Exige:** Python 3.9 ou maior e o Koine 0.21.0 ou maior (`koine trocar`). O
script `koine_destilacao.py` mora ao lado do `SKILL.md`.

**Skills relacionadas:**
- `/kn-06-transfere-conhecimento` — acrescenta ao arquivo do dono; esta skill
  reescreve
- `/kn-12-prepara-contexto` — o modo skills não recebe o aviso de peso; o
  inventário desta skill é a conferência

**SKILL.md:** `~/.local/share/koine/habilidades/kn-07-destila-contexto/SKILL.md`

---

## `kn-11-mantem-referencia`

**Skill mais frequente do dia-a-dia** — invocada durante o trabalho real quando aparece conhecimento que vale guardar para sessões futuras.

Cataloga ou atualiza referência na pasta-referências do escopo da sessão atual. Cada referência catalogada é um item que sessões futuras vão enxergar via `kn-indice-<dominio>.md` no contexto do agente.

**Quando invocar:**
- Apareceu pessoa nova relevante ao escopo
- Decisão foi tomada com motivação registrável
- Aprendizado generalizável surgiu
- Evento de impacto aconteceu
- Organização stakeholder entrou em cena

**Não use para:** anotação solta — isso é diário (`/kn-99-encerra-sessao`).

**Inputs:**
- Sessão ativa num escopo (com `CONTEXTO.md` válido)
- Slug da referência (gera ou atualiza)

**Outputs:**
- `<pasta-referencias>/<slug>.md` — arquivo da referência catalogada
- `<pasta-referencias>/index.md` atualizado
- `<pasta-referencias>/log.md` atualizado

**Skills relacionadas:**
- `/kn-99-encerra-sessao` (alternativa para anotações soltas)

**SKILL.md:** `~/.local/share/koine/habilidades/kn-11-mantem-referencia/SKILL.md`

---

## `kn-99-encerra-sessao`

**Última skill da sessão.** Ritual de fechamento que torna a sessão útil para o usuário do futuro.

Encerra uma sessão Koine — sintetiza o que aconteceu, escreve diário na pasta de trabalho, distribui aprendizados (referências, ajustes em escopo/domínio/agente, tarefas) para os destinos canônicos.

**Quando invocar:**
- Sempre ao final da sessão, antes de sair
- Também antes de o cliente compactar o contexto: o que não foi gravado se perde na compactação

**Inputs:**
- Sessão substantiva (conteúdo a sintetizar)

**Outputs:**
- `<pasta-de-trabalho>/diario/AAAAMMDD-<descricao>.md` (diário da sessão)
- Distribuição de aprendizados:
  - Referência nova → via `/kn-11-mantem-referencia`
  - Ajuste de escopo/domínio → via `/kn-02-mantem-catalogo`
  - Tarefa para outro agente ou usuário → registrada
- Repassa ao usuário a seção `Memória da ferramenta:` do `koine validar`, quando existe

**Skills relacionadas:**
- `/kn-11-mantem-referencia` (invocada para referências individuais)
- `/kn-02-mantem-catalogo` (invocada para ajustes na estrutura)

**SKILL.md:** `~/.local/share/koine/habilidades/kn-99-encerra-sessao/SKILL.md`

---

## `kn-12-prepara-contexto`

**Roda quando o binário `kn-agente` não está disponível** — ambientes que bloqueiam até o interpretador Python.

Replica a resolução de contexto e a geração de artefatos do wrapper: escreve o `CLAUDE.md` da pasta de trabalho e os `kn-indice-<dominio>.md` da pasta-referências.

**Quando invocar:**
- Ao final de `/kn-01-recebe-usuario`, no modo skills
- Para regenerar índices depois de catalogar referências, sem reabrir a sessão pelo wrapper

**Outputs:**
- `<pasta-de-trabalho>/CLAUDE.md`
- `<pasta-referencias>/kn-indice-<dominio>.md`

**SKILL.md:** `~/.local/share/koine/habilidades/kn-12-prepara-contexto/SKILL.md`

---

## `kn-13-sabatina-plano`

> Para como preparar a sessão, escolher a fonte de evidência e resolver o que costuma sair errado, ver o guia [Sabatinar um processo](../guias/sabatinar-um-processo.md).

**Roda quando é preciso entender antes de decidir.** Serve tanto para software quanto para trabalho sem código nenhum — um processo que só existe na cabeça de quem executa, uma rotina que mora numa planilha.

Entrevista socrática: percorre a árvore de decisões uma por vez, sempre com a recomendação do agente junto da pergunta, e confere o que o usuário afirma contra uma fonte de evidência declarada na abertura. É essa conferência que separa a sabatina de uma anotação.

Enquanto a conversa acontece, o vocabulário resolvido é gravado no `GLOSSARIO.md` no mesmo turno, e a decisão que passa nos três critérios — difícil de reverter, surpreendente sem contexto, resultado de compromisso real — vira registro com as alternativas recusadas e o motivo.

**Quando invocar:**
- Um processo precisa ser formalizado e ninguém escreveu como ele funciona
- Um plano precisa ser testado antes de virar trabalho
- Duas pessoas usam a mesma palavra querendo dizer coisas diferentes

**Não use para:** catalogar conhecimento já formado (`/kn-11-mantem-referencia`) nem fechar a sessão (`/kn-99-encerra-sessao`).

**Inputs:**
- Nenhum obrigatório — a entrevista roda em qualquer pasta, inclusive sem `CONTEXTO.md`
- Uma fonte de evidência: planilha, relatório, procedimento, contrato ou código

**Outputs (conforme o alcance escolhido pelo usuário):**
- Alcance de pasta — `GLOSSARIO.md` na pasta de trabalho; decisão em `CONTEXTO.md` ou em `<slug>.md` na raiz da pasta
- Alcance de escopo — `GLOSSARIO.md` na pasta-referências, apontado por uma seção no arquivo do escopo; decisão como referência `type: Decisao` via `/kn-11`

**Skills relacionadas:**
- `/kn-11-mantem-referencia` — materializa a decisão quando o alcance é de escopo
- `/kn-12-prepara-contexto` — regenera os índices depois de a sabatina gravar no escopo

**SKILL.md:** `~/.local/share/koine/habilidades/kn-13-sabatina-plano/SKILL.md`

---

## `kn-15-mantem-glossario`

**Roda quando o vocabulário precisa ser acertado, e só isso.** É a porta curta
para o glossário: afia os termos e grava, sem a árvore de decisões e sem exigir
fonte de evidência.

**A fronteira com a `/kn-13`** é o objetivo da conversa, não o assunto. Para
**entender um processo** antes de decidir, é a sabatina — ela afia o vocabulário
no caminho, pelo mesmo comportamento, e vai muito além dele. Para **registrar um
termo** que já foi resolvido, ou para sentar e fazer o glossário do escopo, é
esta. As duas carregam o mesmo `conceitos/glossario.md`, então o resultado não
depende de por qual porta o usuário entrou.

**Quando invocar:**
- Um termo acabou de ser resolvido na conversa e precisa ficar gravado
- A mesma coisa está sendo chamada de dois jeitos entre sessões
- Você quer fazer o glossário de um escopo do zero
- A `/kn-99-encerra-sessao` percebeu que o vocabulário oscilou e ofereceu

**Não use para:** entrevistar processo (`/kn-13-sabatina-plano`), catalogar
conhecimento formado (`/kn-11-mantem-referencia`) nem fechar a sessão
(`/kn-99-encerra-sessao`).

**Inputs:** nenhum obrigatório — roda em qualquer pasta.

**Outputs (conforme o alcance escolhido pelo usuário):**
- Alcance de pasta — `GLOSSARIO.md` na pasta de trabalho, sem frontmatter
- Alcance de escopo — `GLOSSARIO.md` na pasta-referências, **com frontmatter**
  (`dominios: [universal]`), apontado por uma seção no arquivo do escopo

**Skills relacionadas:**
- `/kn-13-sabatina-plano` — mesmo comportamento, dentro da entrevista
- `/kn-12-prepara-contexto` — regenera os índices depois de gravar no escopo

**SKILL.md:** `~/.local/share/koine/habilidades/kn-15-mantem-glossario/SKILL.md`

---

## `kn-17-trata-erro`

**Roda quando um erro trava a sessão do mentorado** e não é resolvido de
imediato.

Dois estágios: consulta o documento de erros conhecidos sempre pela versão
mais recente da branch `main` e tenta o remédio documentado; se não resolver,
monta um relato estruturado e redigido, mostra um resumo em linguagem simples,
pede confirmação explícita, e só então envia por uma cascata de 3 degraus
(chamada ao serviço, arquivo local, texto na tela) — garantindo que o relato
chegue mesmo em clientes sem shell utilizável.

**Inputs:**
- O texto do erro que travou a sessão
- `docs/referencias/erros-conhecidos.md`, lido da branch `main` do repositório
  público

**Outputs:**
- Erro resolvido pelo catálogo: nenhum relato — só a correção aplicada
- Erro não resolvido e confirmado pelo mentorado: um relato publicado no
  serviço `koine-relatos`, ou um arquivo `diario/AAAAMMDD-relato-erro.json`
  na pasta de trabalho, ou texto na conversa com orientação de e-mail —
  dependendo de qual degrau da cascata funcionou

**Skills relacionadas:** nenhuma — é terminal (não invoca outra skill).

**SKILL.md:** `~/.local/share/koine/habilidades/kn-17-trata-erro/SKILL.md`

---

## `kn-21-escreve-design`

> As quatro skills da família `kn-2N` formam uma sequência. Para pré-requisitos, ordem de uso e solução de problemas ponta a ponta, ver o guia [A marca do escopo](../guias/marca-do-escopo.md).

**Base da família de marca.** Roda uma vez por marca; revisada quando a identidade muda.

Escreve o `DESIGN.md` — cores, tipografia, formas e tom visual em tokens legíveis por máquina. Varre o que já existe (CSS do projeto, manual de marca, site) antes de entrevistar, e pergunta só o que a varredura não respondeu.

O arquivo carrega **frontmatter híbrido**: as chaves da Ficha Koine (que o fazem aparecer no `kn-indice`) e o schema `@google/design.md` (que o linter valida) convivem no mesmo bloco.

**Quando invocar:**
- O escopo passou a produzir material visual e cada peça está sendo decidida do zero
- A marca mudou de paleta ou tipografia

**Inputs:**
- Sessão num escopo com pasta-referências válida
- Node.js para o linter (`npx @google/design.md lint`)

**Outputs:**
- `<pasta-referencias>/marcas/<slug>/DESIGN.md`
- `index.md` e `log.md` atualizados

**Skills relacionadas:**
- `/kn-22-gera-imagem` e `/kn-23-gera-marca-prelo` — ambas consomem o arquivo que esta skill escreve

**SKILL.md:** `~/.local/share/koine/habilidades/kn-21-escreve-design/SKILL.md`

---

## `kn-22-gera-imagem`

**Cada execução gasta dinheiro.** O prompt vai à aprovação do usuário antes de toda chamada.

Compõe o prompt em três camadas — identidade da marca, linha visual da série, sujeito da peça — e chama a CLI [`imagio`](https://github.com/jrunic/imagio). A inteligência está na composição: o `imagio` não lê identidade visual nem decide estilo.

**Quando invocar:**
- A sessão precisa de avatar, capa, ilustração ou símbolo, e o escopo já tem marca escrita

**Inputs:**
- `DESIGN.md` da marca
- `imagio` instalado e com credencial ativa

**Outputs:**
- Arquivo de imagem no destino escolhido (entregável da sessão → pasta de trabalho; peça reutilizável da marca → `marcas/<slug>/imagens/`)
- Prompt aprovado registrado em `## Imagens` no `DESIGN.md`, quando a peça pertence a uma série

**SKILL.md:** `~/.local/share/koine/habilidades/kn-22-gera-imagem/SKILL.md`

---

## `kn-23-gera-marca-prelo`

Deriva o payload de marca do [`prelo`](https://github.com/jrunic/prelo) a partir do `DESIGN.md`, para que Markdown vire PDF na identidade da marca.

Escreve **apenas a camada de tokens**. A estrutura visual pertence ao prelo (`templates/base.css`) e chega pelo upgrade da ferramenta — marca que carrega CSS estrutural é um fork silencioso.

**Quando invocar:**
- Marca nova precisa gerar PDF
- O `DESIGN.md` mudou cor ou tipografia (o payload fica defasado)

**Inputs:**
- `DESIGN.md` da marca
- `prelo` instalado (Node.js 22+)

**Outputs:**
- `<pasta-referencias>/marcas/<slug>/prelo/{tokens.css, config.json, fonts/}`
- Comando `prelo instalar` emitido para o usuário executar
- PDF de amostra para verificação

**SKILL.md:** `~/.local/share/koine/habilidades/kn-23-gera-marca-prelo/SKILL.md`

---

## `kn-24-gera-pdf`

**A skill de uso cotidiano da marca.** Enquanto `/kn-21` e `/kn-23` rodam uma vez por marca, esta roda toda vez que há documento a entregar.

Converte um `.md` do trabalho em PDF na identidade do escopo, garantindo que o documento sai inteiro. Confere no disco cada imagem local antes de converter — o prelo avisa que a imagem falta, mas não interrompe, e o furo só aparece depois de o documento ter sido enviado. Também remove o frontmatter, que sem `--strip-frontmatter` vira conteúdo impresso acima do primeiro título.

**Quando invocar:**
- Relatório, proposta, análise ou peça precisa sair em PDF de marca

**Inputs:**
- Um `.md`, a marca instalada em `<XDG_DATA_HOME>/prelo/brands/`
- `prelo` ≥ 1.2.0 (Node.js 22+) — versão anterior não resolve caminho relativo de imagem

**Outputs:**
- PDF ao lado do `.md` original (entregável do trabalho, não memória do escopo)
- O `.md` canônico é convertido direto, sem cópia intermediária

**Skills relacionadas:**
- `/kn-23-gera-marca-prelo` — produz a marca que esta consome
- `/kn-21-escreve-design` — onde se corrige cor ou tipografia errada no PDF

**SKILL.md:** `~/.local/share/koine/habilidades/kn-24-gera-pdf/SKILL.md`

---

## Onde os SKILL.md vivem

Após `koine instalar`:

```
~/.local/share/koine/habilidades/
├── kn-01-recebe-usuario/SKILL.md
├── kn-02-mantem-catalogo/SKILL.md
├── kn-03-cria-agente/SKILL.md
├── kn-04-conecta-o-paseo/SKILL.md
├── kn-05-cria-skill/SKILL.md
├── kn-06-transfere-conhecimento/SKILL.md
├── kn-07-destila-contexto/SKILL.md
├── kn-11-mantem-referencia/SKILL.md
├── kn-12-prepara-contexto/SKILL.md
├── kn-13-sabatina-plano/SKILL.md
├── kn-14-organiza-workspaces/SKILL.md
├── kn-15-mantem-glossario/SKILL.md
├── kn-16-agenda-trabalho/SKILL.md
├── kn-17-trata-erro/SKILL.md
├── kn-21-escreve-design/SKILL.md
├── kn-22-gera-imagem/SKILL.md
├── kn-23-gera-marca-prelo/SKILL.md
├── kn-24-gera-pdf/SKILL.md
└── kn-99-encerra-sessao/SKILL.md
```

E uma **cópia** em cada harness detectado (ex: Claude Code):

```
~/.claude/skills/
├── kn-01-recebe-usuario/SKILL.md
├── kn-02-mantem-catalogo/SKILL.md
└── (...)
```

Cópia, não symlink: symlink no Windows exige privilégio de administrador, que o público-alvo não tem. A cópia é idempotente: diretório idêntico é pulado; divergente é **atualizado**, com o que estava instalado guardado em `~/.cache/koine/backups/<versão>/harness/<harness>/` e o caminho impresso. É o que faz correção de skill chegar a quem já usa o Koine — antes ela parava na máquina de quem instalava do zero.

Cliente IA descobre skills automaticamente.

## Referências

- [Tutorial — Onboarding completo](../tutoriais/onboarding-completo.md)
- [CLI](./cli.md) — comandos `koine` e wrappers
- ADR `20260621-estrutura-config-koine.md` (decisão 13) — família `kn-NN` com bloco numérico semântico
