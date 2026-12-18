---
descricao: Por que o agente do Koine não usa a memória da ferramenta — o que ela é, o que custa guardar ali e o que a regra não cobre
id: 202612161920
tipo: explicacao
status: ativo
projeto: koine
escopo: repo:koine
plataforma: "*"
dominios: [tecnologia]
tags: [explicacao, koine, memoria, contexto, decisao]
---

# Por que o agente não usa a memória da ferramenta

## O que é a memória da ferramenta

O Claude Code, por padrão, guarda notas por conta própria enquanto trabalha: preferências que percebeu, fatos do projeto, correções que você fez. Ele as grava em arquivos Markdown num diretório dele, fora da sua pasta de trabalho e fora do Koine, e as lê no começo de cada sessão seguinte.

Funciona. O problema é onde o conhecimento fica.

## O que custa guardar ali

- **Fica preso a um cliente.** Quem troca de cliente, ou usa mais de um, deixa o que o primeiro aprendeu para trás. O Koine existe para que o contexto valha em qualquer cliente.
- **Não é da sua pasta.** A memória é do **projeto**: dentro de um repositório git, todas as pastas dele dividem a mesma memória; fora de git, vale a raiz do projeto. Uma nota gravada numa pasta aparece em outras, e o agente não sabe a qual delas ela pertence.
- **Não viaja.** Copiar a pasta de trabalho para outra máquina não leva a memória, e o backup do Koine não a inclui.
- **Ninguém a revisa.** Os arquivos do Koine você abre, corrige e valida. A memória cresce sem que você a leia, e o agente age com convicção sobre o que ela diz, certo ou desatualizado.
- **Outro cliente não a vê.** Se amanhã você abrir a mesma pasta em outro cliente, ele começa sem o que foi guardado ali.

## O que o Koine faz em vez disso

Cada coisa que o agente quer lembrar vai para o arquivo do Koine que corresponde ao que ela é. A tabela está no `KOINE.md`, que o agente carrega em toda sessão, e o guia [Onde o agente grava o que aprende](../guias/onde-o-agente-grava-o-que-aprende.md) a explica com exemplos.

Duas regras sustentam isso:

1. **A regra está escrita.** Sem ela, o agente cai no que o cliente oferece.
2. **O Koine desliga a gravação automática** no Claude Code, quando o projeto não tem memória. A chave que o cliente oferece desliga a gravação e também a leitura: medido em dezembro de 2026, num projeto fora de git e numa subpasta de repositório git, com a chave ligada o agente deixa de ver o que a memória guardava. Por isso a trava **não** é aplicada onde já existe memória: o agente ficaria sem o que o projeto guardou, e sem aviso. Nessas pastas o Koine avisa na abertura da sessão, e o guia de [correção](../guias/corrigir-instalacao-com-memoria-da-ferramenta.md) leva o conteúdo para os arquivos do Koine. Quando a memória sai de lá, a trava passa a valer.

## O que a regra não cobre

- **Outros clientes.** A trava existe só para o Claude Code. Para os outros clientes só vale a regra escrita, até alguém medir o que cada um oferece.
- **O modo skills.** Onde não há o comando `koine` (ambientes que bloqueiam o Python), não há trava nem verificação.
- **Mudança do cliente.** A chave é do cliente, e ele pode renomeá-la ou mudar o efeito. A decisão registra como repetir a medição.
- **Quem desliga a trava.** Quem prefere manter a memória da ferramenta pode desligar a trava no arquivo do usuário (`memoria-da-ferramenta: livre`). A regra escrita continua valendo; só a trava sai.

A decisão está registrada em [ADR 20261216](../decisoes/20261216-agente-nao-usa-a-memoria-da-ferramenta.md).
