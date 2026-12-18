---
descricao: Guia para quem usa Koine — para onde vai cada coisa que o agente aprende, como pedir que ele grave no lugar certo e como conferir
id: 202612161910
tipo: guia
status: ativo
projeto: koine
escopo: repo:koine
plataforma: "*"
dominios: [tecnologia]
tags: [guia, koine, aprendizado, memoria, contexto]
---

# Guia — Onde o agente grava o que aprende

O agente do Koine não usa a memória da ferramenta (a que o Claude Code e outros clientes guardam por conta própria, fora do Koine). Tudo o que ele aprende fica nos arquivos do Koine, onde você os vê, edita e leva para outra máquina. Este guia diz para onde vai cada coisa.

Para o motivo da regra, veja [Por que o agente não usa a memória da ferramenta](../explicacoes/por-que-o-agente-nao-usa-a-memoria-da-ferramenta.md). Para migrar o que já ficou na memória da ferramenta, veja [Corrigir uma instalação que usa a memória da ferramenta](corrigir-instalacao-com-memoria-da-ferramenta.md).

## Para onde vai cada coisa

| O agente aprendeu... | Vai para | Exemplo |
|---|---|---|
| Uma preferência sua | o arquivo do usuário | "prefere resposta curta, sem lista" |
| Como ele deve se comportar | o arquivo do agente | "não explica o óbvio" |
| Um fato do seu ambiente | `ambiente/ambiente.md`, na pasta de configuração do Koine | "esta máquina usa Python 3.11" |
| Algo que só vale para a pasta | o `CONTEXTO.md` da pasta | "laudo sai sempre em PDF" |
| Algo que outras pastas do escopo usam | a pasta-referências do escopo | "o fornecedor X e as condições dele" |
| Algo que só importa hoje | o diário da sessão | "decidimos adiar o orçamento" |

O critério é o mesmo em todas as linhas: **o que este dado é decide onde ele mora**, não onde seria mais cômodo gravar.

## Quando o agente grava

- **Ao longo da sessão.** O agente atualiza o `CONTEXTO.md` direto quando aprende algo da pasta, sem esperar o fim.
- **Ao encerrar.** Rode `/kn-99-encerra-sessao` no fim de cada sessão. Ele distribui o que ficou para os destinos acima e escreve o diário.
- **Antes de compactar.** Se a ferramenta vai compactar o contexto, rode o `/kn-99-encerra-sessao` antes: o que não foi gravado se perde na compactação.

## Como pedir

Diga o que você quer guardar e deixe o agente escolher o destino pela tabela. Três frases que funcionam:

- "Anota que eu prefiro respostas curtas." (arquivo do usuário)
- "Esta pasta só emite laudo em PDF. Registra." (`CONTEXTO.md` da pasta)
- "Guarda isso para as outras pastas do escopo também." (pasta-referências)

Se o agente disser que vai "guardar na memória", peça para ele seguir esta tabela. Ele não precisa pedir licença para gravar nos arquivos do Koine.

## Como conferir

```bash
koine validar <pasta-de-trabalho>
```

Sem nada a corrigir, o comando diz `Frontmatter: nenhum problema encontrado.` Se existir memória da ferramenta no projeto, ele acrescenta uma seção `Memória da ferramenta:` com o caminho. Essa seção só informa: não muda o resultado do comando.

## Guardar o que o agente aprendeu

O que o agente grava vive em arquivos seus. O guia [Fazer o backup do Koine](fazer-backup-do-koine.md) diz como guardá-los fora da máquina e restaurá-los. Para levar o que o agente aprendeu a outra pessoa, veja [Transferir conhecimento entre agentes](transferir-conhecimento-entre-agentes.md). Quando o arquivo cresce demais, veja [Destilar o contexto](destilar-o-contexto.md).

## Se o agente gravou no lugar errado

1. Abra o arquivo onde o dado deveria estar e confira se ele já está lá.
2. Peça ao agente que mova o dado para o destino certo, mostrando o que vai mudar antes de gravar.
3. Se o dado foi parar na memória da ferramenta, siga o guia de correção. Não apague a pasta de memória à mão.
