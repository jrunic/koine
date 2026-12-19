---
name: kn-06-transfere-conhecimento
description: Transfere o conhecimento de um agente Koine para o agente de outra pessoa, por projetos escolhidos. Dois papéis — origem (inventaria, pede a decisão da dona item a item, migra a memória da ferramenta e monta um pacote com manifesto e roteiro) e destino (confere o pacote, trata colisões, destila nos arquivos do dono e testa com uma rotina real). Use quando alguém vai assumir projetos de outra pessoa que já usa o Koine.
id: 202612171500
projeto: koine
tipo: habilidade
escopo: koine
plataforma: "*"
status: ativo
dominios: [metodologia]
tags: [skill, kn-06, transferencia, agentes]
---

# kn-06-transfere-conhecimento

Leva o que um agente sabe de alguns projetos para o agente de outra pessoa. O guia completo é **Transferir conhecimento entre agentes** (`docs/guias/transferir-conhecimento-entre-agentes.md` no repositório do Koine); esta skill conduz a sessão, e o script `koine_transferencia.py`, que mora ao lado deste arquivo, faz o que precisa ser exato (inventário, varredura, manifesto, hash, conferência). Rode-o sempre pelo interpretador: `python3 <pasta desta skill>/koine_transferencia.py <comando>` (no Windows, `py`).

**Nunca passam:** credencial e conta, rotina agendada, o vault e as skills `kn-*`, e a memória da ferramenta (só migrada). **Nada sai sem a decisão da dona**, item a item.

## Abertura

Pergunte: "Esta sessão é de **origem** (quem passa os projetos) ou de **destino** (quem recebe)?" Confira a versão do Koine (`koine versao`): a mínima é a que o script imprime em `versao-minima` no manifesto (hoje 0.21.0). Menor que isso, peça para atualizar antes e pare.

## Origem

1. **Quais projetos.** Peça as pastas. Esta sessão deve ter sido aberta num workspace só para a transferência, com acesso às pastas dos projetos, à pasta-referências e à memória da ferramenta (no Claude Code, `--add-dir`); sem aprovador, um cliente que nega a leitura fora da pasta de trabalho trava no primeiro arquivo.
2. **Memória da ferramenta.** Rode `koine validar <pasta>` em cada projeto. Se houver memória, **pare** e conduza o guia *Corrigir uma instalação que usa a memória da ferramenta* **antes** de seguir. Diga à dona, antes de migrar, que a memória é do projeto (raiz do git) e a migração move a memória inteira, inclusive a dos projetos que ficam. O `montar` recusa enquanto houver memória.
3. **Inventário.** Rode `inventariar <pastas> --json <arquivo>`. Mostre à dona, sem resumir o que importa: escopo, domínios e agente de cada projeto, pasta-referências, skills candidatas (citadas e não citadas), rotinas que citam os projetos, o que fica de fora por padrão (histórico do git, cópias `.bak`, links, arquivos gerados) e **cada achado** de sensível ou credencial com o seu código. O script não imprime o trecho achado; leia o arquivo com a dona se ela pedir.
4. **Decisão, item a item.** Para cada achado que exige decisão, a dona diz `vai`, `fica` ou `anonimizado` (e então ela mesma, ou você com a aprovação dela, produz uma cópia sem o dado e o caminho entra como `anonimizado=<arquivo>`). Para cada skill candidata: `vai` ou não. Para cada arquivo da pasta-referências que ela quer levar: liste em `referencias`. Escreva tudo no arquivo de decisões (JSON). **Não decida por ela.**
5. **Extraídos.** Para o que não é arquivo de pasta (escopo, domínios, trechos do usuário, do agente e do ambiente), escreva **arquivos específicos**, só com o que os projetos precisam, em uma pasta de montagem **fora da pasta de configuração do Koine, de `agentes/` e da pasta-referências**. Nome: `transferencia-<origem>-<classe>[-assunto].md`, com classe entre `escopo`, `dominio`, `usuario`, `agente`, `ambiente`, `referencia`; para escopo e domínio o assunto é o **nome** deles, e o extraído do escopo leva `pasta-referencias:` no topo. A dona valida cada um.
6. **Roteiro.** Escreva o `ROTEIRO.md` para quem recebe: o contexto, cada projeto, cada arquivo adicional (o manifesto) e os passos do destino (abaixo). **Sem dado de ninguém e sem caminho da sua máquina**: o script o varre.
7. **Montar.** `montar <destino> --origem <nome> --decisoes <arquivo> <pastas>`. Leia as recusas: código 3 é memória, 4 é achado sem decisão (inclusive em extraído, roteiro ou skill, que o `montar` varre) ou arquivo que nunca vai, 5 é extraído fora da regra. Com achado novo, volte ao passo 4 com a dona. Mostre à dona o manifesto antes do envio.
8. **Envio.** O pacote é um `.zip`; a dona escolhe o canal. Se ficou algo sensível marcado `vai`, sugira cifrar o arquivo e mandar a senha por outro canal.

## Destino

1. **Receber.** `receber <pacote> <pasta de recebimento> --versao-koine <a de `koine versao`>`: a pasta fica **fora** da pasta de configuração do Koine, de `agentes/` e da pasta-referências. O comando recusa o lugar errado (código 7) e confere o manifesto (código 6 diz o que falhou). **Sem `--versao-koine` ele avisa que não conferiu a versão.** A sessão precisa ler a pasta de recebimento e escrever a pasta dos projetos (`--add-dir` no Claude Code).
2. **Ler o roteiro** e o manifesto. Nada do que chegou entra no contexto do dono até ele aceitar.
3. **Colisões.** `colisoes <pasta de recebimento> --projetos <pasta onde ficarão os projetos>`. Trate cada apontamento **com o dono**: escopo ausente ou homônimo com outra pasta-referências e domínio ausente (criam-se com a `/kn-02-mantem-catalogo`, usando o extraído como material), agente que não existe aqui (pelo Paseo a sessão abriria com o Hermes, sem erro; troque com `koine definir-agente <agente> <pasta>`), skill homônima (nunca sobrescreva), pasta que já existe, caminho absoluto da origem, conta ou credencial citada e agendamento citado no `CONTEXTO.md`.
4. **Criar as pastas** dos projetos: copiar (não mover) `projetos/<nome>/` do recebimento para a pasta dos projetos e revisar o `CONTEXTO.md` **da cópia** (os apontamentos acima).
5. **Destilar por acréscimo.** Para cada arquivo do dono que receberá algo (usuário, agente, ambiente, referências), **copie o original antes**, acrescente o que for aprovado, e rode `acrescimo <antes> <depois>`. Reescrever o arquivo inteiro já levou a ficha do `CONTEXTO.md` junto; o comando recusa o que não for só acréscimo.
6. **Skills.** Para cada skill do pacote, revise o que cita caminho ou conta da origem e instale só com o aval do dono, **nunca por cima** de outra: `koine criar-habilidade <nome> --descricao <a do SKILL.md> --corpo <arquivo com o corpo, sem a ficha>` (ele recusa nome que já existe e distribui para os clientes; leva só o `SKILL.md`, os outros arquivos da skill se copiam à mão).
7. **Conferir.** `koine validar <pasta>` em cada projeto, sem achado; `colisoes <recebimento> --projetos <pasta dos projetos> --depois` até "Nenhuma colisão"; abra uma sessão em cada projeto pelo canal que o dono usa e confira que o agente certo respondeu.
8. **Teste de aceite.** O agente de destino executa uma **rotina real** do primeiro projeto com a dona acompanhando. Só então a transferência está feita; a rotina agendada **continua na origem** até alguém decidir quem a roda.

Depois de receber, se um arquivo do dono passou da referência de peso do contexto, a `kn-06` não o reescreve (só acrescenta): destile com a `/kn-07-destila-contexto`.
