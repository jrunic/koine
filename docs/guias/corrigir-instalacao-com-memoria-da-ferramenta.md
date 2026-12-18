---
descricao: Guia para quem usa Koine — como levar a memória que o Claude Code já guardou para os arquivos do Koine, sem perder nada, e como a trava passa a valer depois
id: 202612161930
tipo: guia
status: ativo
projeto: koine
escopo: repo:koine
plataforma: "*"
dominios: [tecnologia]
tags: [guia, koine, memoria, migracao, correcao]
---

# Guia — Corrigir uma instalação que usa a memória da ferramenta

Use este guia quando o Koine avisar que existe memória da ferramenta no seu projeto: no começo da sessão (`aviso: memória da ferramenta ...`), no fim (`/kn-99-encerra-sessao`) ou no `koine validar`. Ele leva o conteúdo para os arquivos do Koine, guarda uma cópia e liga a trava. Para transferir projetos a outra pessoa, a migração da memória vem **antes**: [Transferir conhecimento entre agentes](transferir-conhecimento-entre-agentes.md).

Para o motivo, veja [Por que o agente não usa a memória da ferramenta](../explicacoes/por-que-o-agente-nao-usa-a-memoria-da-ferramenta.md).

**Antes de começar.** A memória é do **projeto**, não da pasta: dentro de um repositório git, todas as pastas dele dividem a mesma memória. Se for o seu caso, o que está lá precisa ser distribuído **por pasta**, cada fato na pasta a que pertence.

## 1. Veja o que existe

```bash
koine validar <pasta-de-trabalho>
```

A seção `Memória da ferramenta:` mostra o diretório, cada arquivo com a data e a raiz do projeto. Anote o caminho do diretório: os passos seguintes usam `<diretório-da-memória>`.

## 2. Leia, sem alterar

Peça ao agente que **leia** os arquivos desse diretório e liste cada fato em uma linha, com o arquivo de origem. O `MEMORY.md` é o índice; os outros arquivos são as notas. Nesta etapa nada é gravado nem apagado.

## 3. Classifique cada fato

Use a tabela de [Onde o agente grava o que aprende](onde-o-agente-grava-o-que-aprende.md). Um fato que ficou velho, ou que você não reconhece, vai para a lista de "descartar", e a decisão é sua.

## 4. Grave com a sua validação

Para cada fato, o agente mostra o que vai gravar e onde. **Você aprova antes de cada gravação.**

| Destino | Como grava |
|---|---|
| Arquivo do usuário | `/kn-02-mantem-catalogo`, Fluxo 1 |
| Arquivo do agente | editar `~/.config/koine/agentes/<nome>.md` **por acréscimo**, mostrando a diferença |
| `ambiente/ambiente.md` (pasta de configuração do Koine) | por acréscimo; nunca solto na raiz da pasta de configuração |
| `CONTEXTO.md` da pasta | por acréscimo; depois, `koine validar <pasta>` para confirmar que a ficha continua lá |
| Pasta-referências | `/kn-11-mantem-referencia` |
| Diário | no diário da sessão |

"Por acréscimo" quer dizer: inserir a linha ou a seção nova e deixar o resto como está. Reescrever o arquivo inteiro já levou a ficha do `CONTEXTO.md` junto em instalações reais.

## 5. Mova a memória para uma cópia de segurança

Só depois de gravar e conferir tudo. Mover não apaga: a cópia fica recuperável.

O destino leva o nome do projeto (o diretório acima de `memory`, em `projects/`), para dois projetos migrados no mesmo minuto não se misturarem e para você saber de onde veio cada cópia.

**macOS e Linux:**

```bash
PROJETO="$(basename "$(dirname "<diretório-da-memória>")")"
DESTINO="${XDG_CACHE_HOME:-$HOME/.cache}/koine/backups/memoria-da-ferramenta/$(date +%Y%m%d-%H%M)/$PROJETO"
mkdir -p "$DESTINO"
mv "<diretório-da-memória>" "$DESTINO/"
```

**Windows (PowerShell):**

```powershell
$base = if ($env:XDG_CACHE_HOME) { $env:XDG_CACHE_HOME } else { Join-Path $env:USERPROFILE ".cache" }
$projeto = Split-Path (Split-Path "<diretório-da-memória>" -Parent) -Leaf
$destino = Join-Path $base "koine\backups\memoria-da-ferramenta\$(Get-Date -Format 'yyyyMMdd-HHmm')\$projeto"
New-Item -ItemType Directory -Force -Path $destino | Out-Null
Move-Item -Path "<diretório-da-memória>" -Destination $destino
```

Se você configurou o diretório da memória no Claude Code (`autoMemoryDirectory`), esse diretório é **um só para todos os projetos**: mover tira a memória de todos de uma vez, e o nome do projeto na cópia vira o do diretório configurado. Migre e mova só depois de conferir cada projeto que o usa.

A cópia mora no cache do Koine. O cache é descartável por natureza: se quiser guardá-la por mais tempo, copie-a para o seu backup.

## 6. Confira

```bash
koine validar <pasta-de-trabalho>
```

A seção `Memória da ferramenta:` não deve mais aparecer. Abra uma sessão nova na pasta: sem o aviso de memória, a trava vale a partir dali, e o agente não grava mais na memória da ferramenta.

## Se você prefere manter a memória da ferramenta

Você pode desligar a trava. No arquivo do usuário (`~/.config/koine/<seu-nome>.md`), no bloco do topo (entre os `---`), acrescente:

```yaml
memoria-da-ferramenta: livre
```

A regra escrita continua valendo; só a trava sai, e o aviso de memória deixa de aparecer.

## Se algo deu errado

- **O agente ficou sem lembrar de algo que a memória guardava.** A cópia do passo 5 está em `.../koine/backups/memoria-da-ferramenta/`. Leia lá e grave o fato no destino certo (passo 4).
- **A seção continua aparecendo depois do passo 5.** O diretório pode ter voltado: confira se ainda há arquivos `.md` nele. Uma sessão aberta sem a trava pode ter gravado de novo.
- **O `CONTEXTO.md` perdeu a ficha.** Rode `koine validar <pasta>` e siga a orientação do relatório.
