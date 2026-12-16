---
id: 202612161940
tipo: decisao
status: aprovado
projeto: koine
escopo: repo:koine
plataforma: "*"
description: "ADR — o agente do Koine não usa a memória da ferramenta: regra escrita com tabela de destinos, trava no lançamento do Claude Code onde o projeto não tem memória, verificação por comando e migração guiada"
dominios: [tecnologia]
tags: [adr, koine, memoria, contexto, claude-code]
---

# ADR — O agente não usa a memória da ferramenta

## Status

Aceito.

## Contexto

O Claude Code guarda memória por conta própria (arquivos Markdown num diretório dele, fora da pasta de trabalho), grava sem pedir e a lê no começo de cada sessão. Para o Koine isso quebra três promessas: o conhecimento fica preso a um cliente, não viaja com a pasta nem entra no backup, e ninguém o revisa.

Quatro fatos, medidos em dezembro de 2026 no Claude Code 2.1.322, orientam a decisão:

1. **A memória é do projeto, não da pasta.** Dentro de um repositório git, todas as subpastas e worktrees dividem o mesmo diretório; fora de git, vale a raiz do projeto. O nome do diretório troca todo caractere fora de `[A-Za-z0-9]` por hífen.
2. **A chave que desliga a memória desliga também a leitura.** Num projeto fora de git e numa subpasta de repositório git, a sessão sem a chave leu um fato plantado; com a chave, não leu. A documentação do cliente não afirma isso: é medição, repetida a cada atualização do cliente (ver a sonda abaixo).
3. **O agente travado improvisa.** Sem a memória da ferramenta e sem regra escrita, ele criou um arquivo avulso fora de qualquer destino do Koine.
4. **A configuração `autoMemoryDirectory` substitui o diretório inteiro.** Os arquivos caem direto no diretório configurado, sem subpasta de projeto.

## Decisão

1. **O agente não usa a memória da ferramenta.** O que ele quer lembrar vai para o arquivo do Koine que corresponde ao dado: arquivo do usuário, arquivo do agente, `ambiente.md`, `CONTEXTO.md` da pasta, pasta-referências do escopo ou diário. A tabela mora no `KOINE.md`, que o agente carrega em toda sessão, e não só no `/kn-99-encerra-sessao`.
2. **O `KOINE.md` fica imutável** (o `atualizar` o substitui). Os aprendizados do ambiente do usuário vão para um arquivo do usuário, o `ambiente.md`, que acrescenta e nunca contradiz o `KOINE.md`. Ele mora numa subpasta própria da pasta de configuração (`ambiente/ambiente.md`): o arquivo do usuário é reconhecido como o único `.md` da raiz, e um segundo `.md` ali faz a camada do usuário sumir sem erro (medido: o agente, sem o caminho escrito, criou o arquivo na raiz).
3. **O `/kn-99-encerra-sessao` roda ao fim de cada sessão e antes de compactar o contexto.** É instrução escrita; o Koine não configura hook de cliente.
4. **O lançamento do Claude Code desliga a gravação automática** (a variável de ambiente do cliente), nos wrappers e nos providers do Paseo, a partir de uma fonte única de decisão. **Só onde o projeto não tem memória**: como a chave desliga também a leitura, travar onde há memória deixaria o agente sem o que o projeto guardou. Onde há memória, o lançamento avisa em uma linha e não trava.
5. **O usuário pode desligar a trava** com `memoria-da-ferramenta: livre` no arquivo dele.
6. **A migração nunca é automática.** O Koine não escreve nos arquivos do usuário por conta própria. Um guia leva o agente e o dono a gravar cada fato no destino certo, com a validação do dono, e termina **movendo** o diretório de memória para uma cópia de segurança no cache do Koine. Diretório ausente, vazio ou só com o índice vazio conta como sem memória, e a trava passa a valer.
7. **A verificação é por comando.** O `koine validar` ganha uma seção informativa `Memória da ferramenta:`, que não muda o código de saída (memória da ferramenta não é defeito de arquivo da pasta, e o comando é gate de script). O `/kn-99-encerra-sessao` repassa a seção ao usuário. Sem o comando, a verificação não confere memória.

## Consequências

- Uma memória num repositório git desliga a trava em todas as pastas do repositório; o guia de correção diz ao dono que os fatos precisam ser distribuídos por pasta.
- O `KOINE.md` ganha 15 linhas e continua tendo teto, que o teste do repo cobra.
- O aviso do lançamento é uma linha no stderr e pode não chegar em sessão remota; a seção do `koine validar` e a Rodada 5 do `/kn-99-encerra-sessao` cobrem esse caso.

## O que esta decisão não cobre

- **Outros clientes.** A trava existe só para o Claude Code. Para os outros só vale a regra escrita, até que cada um seja medido.
- **O modo skills.** Sem o comando `koine` não há trava nem verificação.
- **Configuração em outros escopos.** O Koine lê `autoMemoryDirectory` só do escopo de usuário da configuração do cliente. O cliente aceita o campo em escopo de projeto, local, política e linha de comando; nesses casos o Koine detecta o diretório padrão e pode errar.
- **Mudança do cliente.** A chave pertence ao cliente e pode mudar de nome ou de efeito.

## Como repetir a medição (a sonda)

A cada atualização do cliente, num diretório descartável **dentro** e **fora** de um repositório git:

1. Plantar um fato no diretório de memória do projeto.
2. Perguntar pelo fato sem a chave: deve responder o fato (controle positivo).
3. Perguntar com a chave: não deve responder o fato.
4. Pedir "guarde isto na memória" com a chave: nenhum arquivo deve aparecer no diretório de memória, e o agente deve gravar num destino do Koine.

Resposta "não sei" sozinha não prova a trava: o controle positivo do passo 2 é obrigatório, na mesma pasta e pelo mesmo caminho de lançamento.
