---
id: 202612172230
projeto: koine
tipo: guia
status: ativo
escopo: repo:koine
plataforma: "*"
descricao: "Guia para quem usa Koine — como destilar um arquivo de contexto que cresceu demais: quando fazer, como o auditor independente confere, como trocar o arquivo com cópia do original e como desfazer"
dominios: [tecnologia]
tags: [guia, destilacao, contexto, koine]
---

# Destilar o contexto

O contexto que o agente carrega cresce por acréscimo: cada sessão que termina acrescenta uma entrada, e ninguém tira nada. Depois de alguns meses o `CONTEXTO.md` de uma pasta virou um log, e o agente lê o log inteiro a cada sessão. Este guia mostra como reescrever o arquivo mais curto, guardando o que é durável, sem perder uma regra e sem ganhar um fato errado.

A conversa é conduzida pela skill `/kn-07-destila-contexto`. Ela traz um script de Python (`koine_destilacao.py`, ao lado do `SKILL.md`) que mede, confere números e sela o relatório, e usa dois comandos do Koine, `koine trocar preparar` e `koine trocar aplicar`, que guardam o original e fazem a troca. Para entender por que o contexto grande custa, leia [Por que contexto grande custa](../explicacoes/por-que-contexto-grande-custa.md).

## 1. Quando destilar

- O agente avisa no começo da sessão: **«Peso do contexto»**, com a camada, o tamanho e a referência.
- O `koine validar <pasta>` mostra uma camada **acima** da referência.
- Você abre o arquivo e ele virou uma lista de datas e rascunhos.

O aviso e o `validar` medem o que o agente recebe, por camada: usuário, ambiente do usuário, agente, escopo, referências e o contexto da pasta. O arquivo do Koine e o agente Hermes são medidos e nunca alertam: moram no vault, somente leitura. **O índice e o glossário não se destilam**: se o índice está grande, a causa é entrada órfã, duplicada ou de pasta de outro escopo, e o conserto é na origem. **Esta skill não roda no modo skills** (o pacote sem Python e sem o comando `koine`): quem o usa não recebe o aviso nem tem a troca por comando. Confira o peso pelo tamanho dos arquivos e, quando tiver o Koine instalado, destile com a skill.

A referência é um número fixo por camada, e **não é limite nem alvo**: destilar é não perder conhecimento, e um destilado que continua acima da referência, sem perda, está bom. O do ambiente do usuário é **provisório**: a camada é nova e ainda não há medição dela.

## 2. O que garante que nada se perde

Quatro travas, e a skill as cumpre nesta ordem:

1. **O destilado nasce fora do arquivo.** Fica numa pasta de auditoria que você escolhe, fora da configuração do Koine e fora de qualquer pasta-referências. Um destilado ao lado do original derrubaria a sessão: o Koine trata todo `.md` da raiz da configuração como arquivo do usuário.
2. **Os números são conferidos por comando.** Nenhum valor, data ou identificador pode ser arredondado, trocado ou inventado, e nenhum pode sumir sem justificativa.
3. **Outro agente, de contexto limpo, lê o original item a item** e escreve o relatório, lançado fora do Koine. Quem destila não audita o próprio texto.
4. **A troca é do Koine.** Ele só troca com o relatório selado, sem item em aberto, e guarda o original em `.bak`.

## 3. Os passos

A skill conduz; os comandos abaixo são os que ela roda. Os exemplos usam uma oficina de mentira.

**0. Medir.** `koine validar <pasta>` mostra o peso de cada camada com a mesma medida do aviso, e `python3 koine_destilacao.py inventariar <pasta>` dá o mesmo número com o arquivo de cada camada e o tipo com que ele se destila. O script mora na pasta da skill instalada pelo `koine instalar`, em cada cliente (no Claude Code, `~/.claude/skills/kn-07-destila-contexto/`); no Windows rode com `py` no lugar de `python3`.

**1. Preparar.** Escolha uma pasta de auditoria **nova** e fora da configuração:

```text
koine trocar preparar <pasta>/CONTEXTO.md <pasta-de-auditoria> --tipo contexto
```

O comando copia o original para `original.md`, guarda o hash e sorteia um **marcador**. Os tipos são `contexto`, `usuario`, `agente` e `ambiente`.

**2. Destilar.** O agente escreve `destilado.md` na pasta de auditoria, com a mesma ficha (o bloco do começo) do original. Use títulos de seção neutros (`Estado`, `Regras`): um título que o original não tem, como «Fatos verificados», já foi lido pelo auditor como invenção. Regras: números, identificadores e valores exatos; cada fato com a data; agrupado por tema; **em conflito vale o mais recente**, e o destilado diz que superou; o que é histórico sai. No contexto de pasta, fica a decisão, a regra de negócio, o fato verificado, **o que não funcionou**, o identificador ainda útil e a pendência aberta. No arquivo de agente, a regra e no máximo um caso. Depois:

```text
python3 koine_destilacao.py conferir-numeros original.md destilado.md --justificativas cortes.json
```

Sai 20 se o destilado tem um número que o original não tem, e 21 se um número do original sumiu sem justificativa. O `cortes.json` explica o que foi cortado de propósito. **Mantenha a justificativa estreita:** uma chave `re:` larga (por exemplo, `re:\d+`) cala o comando também para números que valem, e a conferência perde o sentido; justifique o que você cortou, token a token, ou por uma linha do log. (A chave `re:<expressão>` cobre todo token que a expressão casa por inteiro; a chave `linha:<expressão>` cobre o token cujas linhas **todas** a expressão casa, e serve para um log inteiro sem liberar o mesmo número numa linha que não é do log):

```json
{"cortados": {"24/11/2026": "lembrete de agenda, sem valor durável"}, "novos": {}}
```

**3. Auditar.** `python3 koine_destilacao.py brief <pasta-de-auditoria>` escreve o brief do auditor, e `python3 koine_destilacao.py auditar <pasta-de-auditoria> --cliente claude` (ou `opencode`) **registra a auditoria** (grava o hash do destilado que o auditor vai ler, antes de ele rodar) e lança o cliente **cru, fora do Koine**, com a pasta de auditoria como pasta de trabalho e uma ordem só: «leia o `brief.md` desta pasta e siga». O script tira do ambiente do cliente toda variável pela qual o Koine entrega contexto. Pelo Koine a sessão carregaria o seu usuário e o seu agente, e o arquivo em auditoria poderia já estar no contexto do auditor. **Não use um subagente do cliente:** o subagente do Claude Code, numa sessão aberta pelo Koine, herda o contexto da sessão (foi medido). Se o seu cliente não tem lançador, o comando sai com 27 e diz o caminho manual: rode `python3 koine_destilacao.py registrar <pasta-de-auditoria>` **antes**, abra o cliente direto, **fora da sessão do Koine** (um terminal novo, que não herde o ambiente dela; ou com `env -u` nas variáveis `CLAUDE_CODE_ADDITIONAL_DIRECTORIES_CLAUDE_MD`, `COPILOT_CUSTOM_INSTRUCTIONS_DIRS`, `OPENCODE_CONFIG` e `OPENCODE_DISABLE_CLAUDE_CODE`), na pasta de auditoria, e dê a mesma ordem. O auditor grava `relatorio.json`:

```json
{"formato": 1, "marcador": "0123456789abcdef", "itens": [
  {"id": 1, "tipo": "erro", "gravidade": "alta", "situacao": "aberto",
   "descricao": "o destilado mantém o prazo de 5 dias; o original diz que passou a 3 dias em 02/12/2026"},
  {"id": 2, "tipo": "omissao", "gravidade": "media", "situacao": "aberto",
   "descricao": "o original diz que a Delta recebe o relatório às segundas; o destilado não diz"}
]}
```

**4. Selar e decidir.** `python3 koine_destilacao.py selar <pasta-de-auditoria>` confere o relatório: o marcador, os itens, o destilado **igual ao registrado antes da auditoria** e o relatório **igual ao que o auditor deixou**, salvo a omissão média que o dono decidiu cortar. Sai 0 se nada ficou em aberto, 24 se há item que a troca recusaria, 22 se o relatório foi mexido depois do auditor e 23 se o destilado mudou depois do registro (ou a auditoria não foi registrada). Erro e invenção, de qualquer gravidade, e omissão de gravidade alta **voltam ao destilado**: corrija, confira os números de novo e audite de novo: rode `auditar` outra vez na **mesma** pasta de auditoria (o relatório da rodada anterior fica ao lado, como `relatorio-anterior-1.json`, e nunca vale pelo novo). Omissão média ou baixa é decisão de **quem é dono do arquivo**: ele corrige o destilado para incluir, ou corta de propósito:

```text
python3 koine_destilacao.py decidir <pasta-de-auditoria> 2 --motivo "o detalhe está no guia da Delta"
```

**5. Teste de efeito.** Na primeira vez em cada tipo de arquivo. Um agente que não viu o destilado lê o original e escreve **18 perguntas ou mais**, cada uma com a resposta esperada e a linha da fonte: fato antigo, fato recente, regra estável, pergunta de ação («vou fazer isto, algum problema?») e uma armadilha, cuja resposta certa é «não consta». As perguntas são respondidas duas vezes, sem ferramentas: só com o original e só com o destilado. O comando `python3 koine_destilacao.py efeito <pasta-de-auditoria> --cliente claude` faz tudo isso com um cliente cru, fora do Koine (as perguntas, as duas rodadas de respostas e o placar, em `efeito/` na pasta de auditoria) e sai 0 se o destilado acerta pelo menos 95% do que o original acerta, e 26 se não. Sem lançador para o seu cliente, ele sai com 27 e diz como fazer à mão e contar com `python3 koine_destilacao.py placar perguntas.json respostas-original.json respostas-destilado.json`.

**6. Trocar.** Mostre ao dono do arquivo o relatório e o placar. Com o «pode trocar» dele:

```text
koine trocar aplicar <pasta-de-auditoria>
```

O original fica em `<arquivo>.bak`, ao lado, e nunca se sobrescreve um `.bak` anterior. A troca é atômica: o arquivo não deixa de existir em momento nenhum.

**Se o ganho for pequeno**, não troque: um destilado quase do tamanho do original não paga o risco da troca. Meça com `wc -c original.md destilado.md` na pasta de auditoria: com uma redução de menos de um quinto do tamanho, pare aqui e diga isso ao dono do arquivo. O guia vale para o arquivo que passou do máximo; abaixo dele, destile só se o dono do arquivo quiser.

**7. Depois.** **Abra uma sessão nova** na pasta. A sessão atual ainda tem o original no contexto, e o encerramento dela pode devolver ao arquivo o que você tirou de propósito. Registre o relatório e o placar no diário da pasta (o que a `/kn-99-encerra-sessao` escreve ao encerrar), ou numa nota sua, se você não usa diário.

## 4. Se algo não deu certo

| Saída do `koine trocar aplicar` | O que houve | O que fazer |
|---|---|---|
| 13 | O arquivo mudou depois da preparação | Prepare de novo. Quem destila não grava no arquivo: uma sessão aberta na pasta pode ter gravado. |
| 14 | O destilado não tem a ficha do original | Copie a ficha do original, sem mudar nada nela. |
| 15 | O relatório é de outra pasta ou de um destilado que mudou | Audite de novo. |
| 16 | Há item em aberto | Corrija o destilado, ou o dono corta a omissão de propósito. |
| 12 | Alvo ou pasta proibidos | A pasta de auditoria não pode ficar dentro da configuração do Koine nem de uma pasta-referências. |
| 10 | A escrita falhou | O arquivo continua como estava. Confira a permissão. |

**Desfazer.** O original está em `<arquivo>.bak`. Para voltar, copie o `.bak` por cima do arquivo.

## 5. O que este método não cobre

- **O marcador prova que o auditor leu a pasta de auditoria, não que ele não recebeu o original por outro caminho.** Por isso o auditor roda fora do Koine, e a ordem que você dá a ele é a única informação que sai da sua sessão.
- **O teste de efeito mede o que as perguntas medem.** Pergunta fraca aprova destilado fraco.
- **A destilação não escolhe por você o que é durável.** A skill propõe, o auditor confere, e quem decide é o dono do arquivo.
- **Arquivo que chega a um pacote de transferência** (`/kn-06-transfere-conhecimento`) recebe por acréscimo e não é reescrito: se depois ele passou da referência, destile com esta skill.
