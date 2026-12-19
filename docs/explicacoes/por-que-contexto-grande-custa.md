---
id: 202612172231
projeto: koine
tipo: explicacao
status: ativo
escopo: repo:koine
plataforma: "*"
descricao: "Por que contexto grande custa — o que o agente carrega a cada sessão, por que os arquivos crescem sem poda, o que uma medição real mostrou sobre tamanho e qualidade, e por que a destilação precisa de um auditor independente"
dominios: [tecnologia]
tags: [explicacao, koine, contexto, destilacao]
---

# Por que contexto grande custa

## O que o agente carrega

A cada sessão o Koine monta o contexto em camadas e o entrega ao cliente de IA: o arquivo do usuário, o do agente, o ambiente do usuário, o escopo, os índices das referências e o `CONTEXTO.md` da pasta. O agente lê tudo isso antes da sua primeira pergunta. Não há "carregar só o que interessa": o que está nos arquivos entra, a cada sessão, inteiro.

## O que custa

- **Tokens.** Cerca de quatro caracteres por token: um contexto de 160 KB são uns 40 mil tokens lidos antes de qualquer trabalho. Isso entra na conta de quem paga por uso e consome a janela que sobra para a conversa.
- **Limite.** Cada cliente tem um limite de entrada. Um índice que cresceu demais já fez uma sessão falhar com «Prompt is too long», antes de a pessoa digitar.
- **Atenção.** Um arquivo grande tem mais lugares onde o fato certo pode ficar enterrado e mais lugares onde dois itens se contradizem.

## Por que os arquivos crescem

Eles crescem **por acréscimo**. O encerramento de sessão grava o que aprendeu no `CONTEXTO.md`, e uma entrada nova se acrescenta; nenhum passo tira a antiga. O arquivo vira um log: a cronologia de um envio, o rascunho que já foi enviado, o «aguardando ok» que já foi respondido. Nada disso é errado quando foi escrito, e nada disso é útil seis meses depois. Cada camada cresce de um jeito: o arquivo do agente por regra repetida e por caso (chegou a 10 mil palavras num caso real), o do usuário por variações da mesma preferência, o contexto da pasta pelo log de estado, o índice pelo que o catálogo ganha.

## O que uma medição real mostrou

Numa instalação real, o contexto de uma sessão tinha uma mediana de 160 KB, com os índices e o arquivo do usuário pesando mais que a pasta. Em outra, o peso estava no contexto da pasta. Em dois meses, o `CONTEXTO.md` de uma pasta de uso intenso passou de 45 KB para 120 KB.

Com um desses arquivos, de 120 KB, foi feito um teste. Um agente que não via o arquivo escreveu 18 perguntas sobre ele, com gabarito: fatos antigos e recentes, regras estáveis e perguntas de ação. O mesmo modelo as respondeu, sem ferramentas, com quatro versões do contexto:

| Versão | Tamanho | Acertos em 18 |
|---|---|---|
| Sem contexto | 0 | quase nenhum |
| Enxuta por regra mecânica | 31 KB | 11,5 |
| Destilada por um agente | 63 KB | 17,5 |
| Completa | 120 KB | 18 |

Duas conclusões. **A qualidade da destilação pesa mais que o tamanho:** o arquivo enxuto por regra mecânica errou onde o fato durável estava enterrado no log, e numa pergunta de ação recomendou corrigir um pagamento que já estava pago. E **metade do tamanho bastou** para quase todo o ganho.

## Por que a destilação precisa de um auditor

Um outro agente, de contexto limpo, auditou o destilado de 63 KB contra o original, item a item. Achou **um erro grave**: onde o original trazia duas informações em conflito, o destilado escolheu a antiga, e a mais recente a desmentia. Achou **uma omissão grave**: quem executa uma etapa. E dezenas de omissões menores. O erro grave estava escrito com a mesma confiança do resto. Quem destila não enxerga o próprio erro, porque leu o original para escrever o destilado e lê o destilado como se fosse o original.

Por isso o método tem uma segunda leitura obrigatória antes da troca, um número que o Koine confere por comando (nenhum valor arredondado ou trocado) e um teste de efeito. E por isso o auditor não pode herdar o contexto de quem destilou: se o original já está na cabeça dele, ele confere o destilado contra a memória, e não contra o arquivo. Foi medido que o subagente do Claude Code herda o contexto da sessão em que nasce, inclusive o arquivo que o Koine entregou a ela. O auditor, então, é um cliente lançado do zero, fora do Koine.

## Por que uma referência fixa por camada

O alerta usa um número por camada, fixo, em KB. Ele é uma referência, não um limite: não é a medida do que cada pessoa precisa. Foi derivado de medições em três instalações: para o usuário, o agente e o escopo, o dobro da mediana da instalação mais enxuta, em múltiplos de 4 KB; para o contexto da pasta, o tamanho em que o destilado ainda respondeu quase tão bem quanto o completo no teste acima (64 KB); para as referências, o teto de bytes que o catálogo já tinha. Pasta legitimamente grande recebe o alerta mesmo assim, e o alerta não bloqueia: diz a camada, o tamanho e a referência. A destilação que ele sugere tem um critério só, não perder conhecimento, e uma camada que continua acima da referência sem perda está concluída. A referência do ambiente do usuário é provisória, porque a camada é nova e ainda não há medida dela. A decisão está registrada em `docs/decisoes/20261218-limites-de-contexto-sao-referencias.md`.

## O que a regra não cobre

- Ela não poda sozinha. A destilação é um passo explícito, com dono e com auditoria; o encerramento de sessão continua só acrescentando.
- Ela não mede qualidade. Um arquivo pequeno e errado passa pelo máximo.
- O índice e o glossário não se destilam. Quando o índice pesa, a causa pode ser entrada de pasta de outro escopo, entrada repetida ou um catálogo grande demais num só domínio, e a correção é na origem: o índice de um escopo já não lista a pasta de outro, e o catálogo grande se divide por domínio ou se poda.
