---
id: 202612161650
tipo: decisao
status: aprovado
projeto: koine
escopo: repo:koine
plataforma: "*"
description: "ADR — o ambiente.md do usuário mora em ambiente/ambiente.md na pasta de configuração, é entregue como camada de contexto por todos os adapters e acrescenta ao KOINE.md sem contradizê-lo"
dominios: [tecnologia]
tags: [adr, koine, ambiente, contexto, configuracao]
---

# ADR — O `ambiente.md` do usuário

## Status

Aceito.

## Contexto

O `KOINE.md` é entregue pelo pacote e substituído a cada `koine atualizar`: nada que o agente aprenda pode ser gravado nele. O que o agente aprende sobre o ambiente do usuário (máquina, contas, ferramentas, convenções de uso do Koine naquela instalação) precisa de um destino que seja do usuário, sobreviva à atualização e viaje com a configuração.

O arquivo do usuário é reconhecido como o **único `.md` na raiz** da pasta de configuração. Medido em dezembro de 2026: um agente, sem o caminho escrito, criou o `ambiente.md` na raiz, e a camada do usuário sumiu sem erro.

## Decisão

1. O arquivo é `ambiente/ambiente.md`, numa subpasta própria da pasta de configuração.
2. O nome `ambiente.md` é **reservado na raiz**: os resolvers do arquivo do usuário o ignoram (em qualquer caixa), de modo que um arquivo criado no lugar errado não derruba a camada do usuário nem faz o Koine achar que o onboarding está feito.
3. O arquivo é entregue como camada de contexto, logo depois do `KOINE.md`, por todos os adapters e pelo `koine gerar`. Arquivo ausente é camada vazia, sem erro.
4. O `ambiente.md` **acrescenta e não contradiz** o `KOINE.md`; em conflito, vale o `KOINE.md`. A frase está no próprio `KOINE.md`.
5. O arquivo nasce sob demanda, quando o agente grava o primeiro fato do ambiente, e o agente o cria com a Ficha Koine. Instalar e atualizar não o criam nem o tocam.

## Consequências

- Uma camada a mais no contexto de toda sessão: cresce sem poda. O teto e a destilação dele são do trabalho de destilação de contextos, em tarefa própria.
- O `koine validar` varre o arquivo como qualquer `.md` da configuração (frontmatter inválido é achado), mas **não exige a ficha**: um `ambiente.md` sem frontmatter é entregue do mesmo jeito.
- Os guias de backup e de transferência de conhecimento listam o arquivo.

## O que esta decisão não cobre

- **O modo skills.** A skill que prepara o contexto nesse modo não inclui a camada de ambiente, e as skills que resolvem o arquivo do usuário em prosa ("o único `.md` na raiz") não ganham a defesa do nome reservado.
- **O bundle do copilot não é limpo.** Quem remove o `ambiente.md` depois de entregue precisa limpar o slot do cache para o arquivo antigo parar de ser carregado.
- **Tamanho.** Não há teto de tamanho para o arquivo.
