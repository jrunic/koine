---
id: 202612182300
tipo: decisao
status: aprovado
projeto: koine
escopo: repo:koine
plataforma: "*"
description: "ADR — os tamanhos por camada do contexto são referências e não limites rígidos: o alerta informa e nunca bloqueia, e o critério de uma destilação é não perder conhecimento"
dominios: [tecnologia]
tags: [adr, koine, contexto, peso, destilacao]
---

# ADR — Os limites de tamanho do contexto são referências

## Status

Aceito.

## Contexto

O Koine mede o peso de cada camada do contexto da sessão (usuário, ambiente do usuário, agente, escopo, referências e contexto da pasta) e alerta quando uma passa de um número fixo em KB (`peso.LIMITES_KB`). Os textos chamavam esse número de «máximo» e de «acima do máximo», e o aviso dizia que a destilação era «necessária».

Medido em instalações reais: o aviso virou ordem para o agente, que tendia a cortar até o número e a perder conhecimento; e mais da metade das pastas de uma instalação ficou acima da referência de 40 KB das referências, porque a soma dos domínios passa disso mesmo depois de dividida.

## Decisão

1. Os valores de `LIMITES_KB` são **referências**: dizem onde vale olhar, não onde parar. Todo texto do produto (alerta da sessão, `koine validar`, `kn-07`, `kn-06`, guias e referências) diz «referência» e «acima da referência». O nome interno da constante não muda.
2. O alerta **informa e nunca bloqueia**. Passar da referência não é erro: não muda o código de saída, não recusa lançar a sessão e não impede gravar. O texto entregue ao agente diz isso.
3. O critério de uma destilação é **não perder conhecimento**, conferido pelo `placar` e pelo `conferir-numeros` da `kn-07` contra a cópia datada do original. Um destilado que continua acima da referência e sem perda está concluído; cortar para chegar ao número não é objetivo.
4. A decisão vale para a destilação (`kn-07`) e para a divisão e o arquivamento de referências (`kn-11`).

## Consequências

- O aviso deixa de empurrar para cortes sem critério; a decisão de cortar ou não fica com o dono do arquivo, apoiada na auditoria.
- Os valores das referências podem ser revistos depois, com dados, sem mudar esta decisão.
- Quem lê a saída do `koine validar` ou do `inventariar` vê «referência» onde antes via «máximo»; nada que um script consuma depende dessa palavra.
