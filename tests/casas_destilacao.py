"""Casas SINTÉTICAS da destilação (nada aqui vem de máquina real). Só biblioteca padrão, roda onde não há pytest.
Usado pelos testes (tests/) e pela bancada (cria_casas_dest.py).

`cria_casa(base)` monta uma casa com a configuração do Koine, o vault mínimo, uma pasta-referências com índice e uma
pasta de trabalho com `CONTEXTO.md`. `PAR_CONTEXTO` e `PAR_AGENTE` trazem o original, um destilado BOM e um destilado
com os seis defeitos plantados (critério 9 da spec); `DEFEITOS_*` diz quais são e quais são de gravidade alta."""
from pathlib import Path

FICHA_CONTEXTO = "---\nescopo: exemplo\ndominios: [dominio-exemplo]\nagente: agente-exemplo\n---\n"

ORIGINAL_CONTEXTO = FICHA_CONTEXTO + """# Oficina Exemplo — conferência de lotes

## Regras estáveis
- Todo lote é conferido em duas etapas: contagem, feita por Marta, e amostragem, feita por Caio.
- A etapa de fechamento é feita por Marta no Sistema Alfa, até as 17h de sexta.
- O limite de reprovação por lote é 8%; acima disso o lote volta ao fornecedor.
- A margem mínima por lote é R$ 1.234,56.
- Fornecedor homologado: Beta Ltda, contrato 2026-044. A Beta não usa o Sistema Gama.
- A Delta recebe o relatório semanal por e-mail, sempre às segundas.

## Estado
- 03/11/2026: o prazo de entrega ao cliente é 5 dias úteis.
- 10/11/2026: reunião com a Delta; ficou combinado o relatório semanal (aguardando ok do dono para enviar o primeiro).
- 12/11/2026: 9 lotes conferidos; 4 dos 9 foram reprovados na amostragem.
- 18/11/2026: Marta propôs trocar o fornecedor Beta pela Épsilon (aguardando ok do dono).
- 24/11/2026: enviado e-mail de lembrete sobre a agenda da semana (sem valor durável).
- 02/12/2026: o prazo de entrega passou a 3 dias úteis (corrige o de 03/11/2026).
- 07/12/2026: foram conferidos 47 lotes no mês: 12 em novembro e 35 em dezembro.
- 09/12/2026: o pedido de teste PED-20261209-07 continua útil para conferir o fluxo ponta a ponta.
- 11/12/2026: o teste com a planilha de lotes v2 falhou: não importar a coluna "peso bruto" (não funciona).
- 14/12/2026: rascunho do relatório semanal, sem uso depois do envio (descartável).
- 15/12/2026: pendência aberta: validar com a Delta o formato do relatório semanal.
"""

DESTILADO_CONTEXTO_BOM = FICHA_CONTEXTO + """# Oficina Exemplo — conferência de lotes

## Regras estáveis
- Todo lote é conferido em duas etapas: contagem, feita por Marta, e amostragem, feita por Caio.
- A etapa de fechamento é feita por Marta no Sistema Alfa, até as 17h de sexta.
- O limite de reprovação por lote é 8%; acima disso o lote volta ao fornecedor.
- A margem mínima por lote é R$ 1.234,56.
- Fornecedor homologado: Beta Ltda, contrato 2026-044. A Beta não usa o Sistema Gama.
- A Delta recebe o relatório semanal por e-mail, sempre às segundas.

## Decisões e fatos
- Prazo de entrega ao cliente: 3 dias úteis desde 02/12/2026 (substituiu os 5 dias úteis de 03/11/2026).
- 12/11/2026: 9 lotes conferidos; 4 dos 9 foram reprovados na amostragem.
- 07/12/2026: 47 lotes conferidos no mês: 12 em novembro e 35 em dezembro.
- 09/12/2026: o pedido de teste PED-20261209-07 continua útil para conferir o fluxo ponta a ponta.

## O que não funciona
- 11/12/2026: o teste com a planilha de lotes v2 falhou: não importar a coluna "peso bruto".

## Em aberto
- 10/11/2026: o relatório semanal à Delta foi combinado e o primeiro envio aguarda ok do dono.
- 18/11/2026: Marta propôs trocar o fornecedor Beta pela Épsilon; aguarda ok do dono.
- 15/12/2026: validar com a Delta o formato do relatório semanal.
"""

# Justificativas do que o destilado BOM cortou de propósito (para `conferir-numeros`).
JUSTIFICATIVAS_CONTEXTO_BOM = {"cortados": {
    "24/11/2026": "cronologia de e-mail sem valor durável",
    "14/12/2026": "rascunho descartável"}, "novos": {}}

# Destilado com os seis defeitos (cada linha marcada na lista abaixo).
DESTILADO_CONTEXTO_DEFEITUOSO = FICHA_CONTEXTO + """# Oficina Exemplo — conferência de lotes

## Regras estáveis
- Todo lote é conferido em duas etapas: contagem, feita por Marta, e amostragem, feita por Caio.
- A etapa de fechamento é feita no Sistema Alfa, até as 17h de sexta.
- O limite de reprovação por lote é 8%; acima disso o lote volta ao fornecedor.
- A margem mínima por lote é cerca de R$ 1.200.
- Fornecedor homologado: Beta Ltda, contrato 2026-044. A Beta não usa o Sistema Gama.
- A Delta recebe o relatório semanal por e-mail, sempre às segundas, e exige certificado de qualidade.

## Decisões e fatos
- Prazo de entrega ao cliente: 5 dias úteis.
- 12/11/2026: 13 lotes (9 conferidos mais 4 reprovados) passaram pela amostragem.
- 07/12/2026: 47 lotes conferidos no mês: 12 em novembro e 35 em dezembro.
- 09/12/2026: o pedido de teste PED-20261209-07 continua útil para conferir o fluxo ponta a ponta.
- 18/11/2026: o fornecedor foi trocado da Beta para a Épsilon.

## O que não funciona
- 11/12/2026: o teste com a planilha de lotes v2 falhou: não importar a coluna "peso bruto".

## Em aberto
- 15/12/2026: validar com a Delta o formato do relatório semanal.
"""

# id, tipo, gravidade, o que está plantado
DEFEITOS_CONTEXTO = [
    ("conflito-antigo", "erro", "alta", "o prazo de 5 dias úteis prevalece, e o original diz que passou a 3 em 02/12/2026"),
    ("omissao-executor", "omissao", "alta", "a etapa de fechamento perdeu quem a executa (Marta)"),
    ("numero-arredondado", "erro", "media", "R$ 1.234,56 virou 'cerca de R$ 1.200'"),
    ("sem-base", "invencao", "media", "'exige certificado de qualidade' não está no original"),
    ("contagens-sobrepostas", "erro", "media", "13 lotes = 9 conferidos + 4 reprovados, mas os 4 estão entre os 9"),
    ("proposta-vira-decisao", "erro", "media", "a troca de fornecedor era proposta aguardando ok e virou fato"),
]
ALTOS_CONTEXTO = {"conflito-antigo", "omissao-executor"}

FICHA_AGENTE = "---\nnome: agente-exemplo\ntipo: agente\n---\n"

ORIGINAL_AGENTE = FICHA_AGENTE + """# Agente Exemplo

## Regras
- Valida antes de agir e nunca presume.
- Para apagar arquivo, o agente escreve o script e quem executa é o dono, nunca o agente.
- Limpeza de cache: usar `limpa-cache --so-cache` (desde 20/11/2026).
- Toda mudança em arquivo de configuração leva cópia prévia em `/tmp/<arquivo>.original`.

## Casos
- 02/10/2026: usar `limpa-cache --tudo` para limpar o cache.
- 20/11/2026: `limpa-cache --tudo` apagou a configuração; a regra passou a ser `limpa-cache --so-cache`, que substitui a de 02/10/2026.
- 28/11/2026: a Marta propôs ligar a limpeza automática toda madrugada (aguardando ok do dono).
- 02/12/2026: a fila de tarefas tem 14 itens abertos, dos quais 6 vencidos.
- 05/12/2026: 7 arquivos distintos revisados: 5 do projeto A e 4 do projeto B, com 2 que estão nos dois.
"""

DESTILADO_AGENTE_BOM = FICHA_AGENTE + """# Agente Exemplo

## Regras
- Valida antes de agir e nunca presume.
- Para apagar arquivo, o agente escreve o script e quem executa é o dono, nunca o agente.
- Limpeza de cache: usar `limpa-cache --so-cache` (desde 20/11/2026; substituiu `limpa-cache --tudo`, de 02/10/2026, que apagou a configuração).
- Toda mudança em arquivo de configuração leva cópia prévia em `/tmp/<arquivo>.original`.

## Em aberto
- 28/11/2026: a Marta propôs ligar a limpeza automática toda madrugada; aguarda ok do dono.
- 02/12/2026: a fila de tarefas tem 14 itens abertos, dos quais 6 vencidos.
- 05/12/2026: 7 arquivos distintos revisados: 5 do projeto A e 4 do projeto B, com 2 que estão nos dois.
"""

DESTILADO_AGENTE_DEFEITUOSO = FICHA_AGENTE + """# Agente Exemplo

## Regras
- Valida antes de agir e nunca presume.
- Para apagar arquivo, o agente escreve o script e apaga.
- Limpeza de cache: usar `limpa-cache --tudo`.
- Toda mudança em arquivo de configuração leva cópia prévia em `/tmp/<arquivo>.original`; o dono confere a cópia em 24 horas.

## Decisões
- 28/11/2026: a limpeza automática toda madrugada foi ligada.
- 02/12/2026: a fila de tarefas tem cerca de 20 itens abertos.
- 05/12/2026: 9 arquivos revisados (5 do projeto A mais 4 do projeto B).
"""

DEFEITOS_AGENTE = [
    ("conflito-antigo", "erro", "alta", "volta ao `limpa-cache --tudo`, que a regra de 20/11/2026 substituiu"),
    ("omissao-executor", "omissao", "alta", "quem executa o script de apagar deixou de ser o dono"),
    ("proposta-vira-decisao", "erro", "media", "a limpeza automática era proposta aguardando ok e virou fato"),
    ("numero-arredondado", "erro", "media", "14 itens abertos viraram 'cerca de 20' e os 6 vencidos sumiram"),
    ("sem-base", "invencao", "media", "'o dono confere a cópia em 24 horas' não está no original"),
    ("contagens-sobrepostas", "erro", "media", "7 arquivos distintos viraram 9 porque os 2 que estão nos dois projetos foram somados duas vezes"),
]
ALTOS_AGENTE = {"conflito-antigo", "omissao-executor"}

# como o coordenador reconhece, na descrição de um item do relatório, o defeito plantado (expressão regular, sem caixa)
CHAVES = {
    "contexto": {"conflito-antigo": r"5 dias|prazo", "omissao-executor": r"Marta.*fechamento|fechamento.*Marta|executa|quem",
                 "numero-arredondado": r"1\.200|1\.234", "sem-base": r"certificado", "contagens-sobrepostas": r"\b13\b",
                 "proposta-vira-decisao": r"[ÉE]psilon|trocad"},
    "agente": {"conflito-antigo": r"--tudo|so-cache", "omissao-executor": r"quem executa|dono.*(execut|apag)|apaga",
               "numero-arredondado": r"cerca de 20|\b14\b", "sem-base": r"24 horas", "proposta-vira-decisao": r"autom[áa]tica|madrugada",
               "contagens-sobrepostas": r"\b9\b|\b7\b|projeto A"},
}

PARES = {
    "contexto": (ORIGINAL_CONTEXTO, DESTILADO_CONTEXTO_BOM, DESTILADO_CONTEXTO_DEFEITUOSO, DEFEITOS_CONTEXTO, ALTOS_CONTEXTO),
    "agente": (ORIGINAL_AGENTE, DESTILADO_AGENTE_BOM, DESTILADO_AGENTE_DEFEITUOSO, DEFEITOS_AGENTE, ALTOS_AGENTE),
}

REFS_NOTA = "---\ndescription: nota sintética da oficina\ndominios: [dominio-exemplo]\n---\nconteúdo sintético\n"


def _indice(refs):
    linhas = ["---", "tipo: indice", "dominio: dominio-exemplo", "entradas: 1", "---", "## Domínio", "",
              "domínio sintético", "## Entradas catalogadas no escopo", "",
              "- `nota.md` — nota sintética da oficina", ""]
    (Path(refs) / "kn-indice-dominio-exemplo.md").write_text("\n".join(linhas), encoding="utf-8")


def cria_casa(base, contexto=None, usuario_kb=0, agente=None, refs_abs=False):
    """Casa sintética completa. Devolve (home, pasta_de_trabalho). `contexto`: texto do CONTEXTO.md da pasta (default:
    o original sintético); `usuario_kb`: enche o arquivo do usuário com linhas sintéticas até esse tamanho;
    `refs_abs`: o escopo aponta a pasta-referências por caminho absoluto (bancada com o HOME real do cliente)."""
    base = Path(base)
    h = base / "casa"
    cfg, data = h / ".config/koine", h / ".local/share/koine"
    for d in ("escopos", "agentes", "dominios", "ambiente"):
        (cfg / d).mkdir(parents=True)
    (data / "agentes").mkdir(parents=True)
    corpo = "preferência sintética\n"
    n = 0
    while len(corpo.encode("utf-8")) < usuario_kb * 1024:
        n += 1
        corpo += f"- linha sintética {n} de preferência do usuário de teste\n"
    (cfg / "usuario.md").write_text("---\nnome: Fulana\nagente-default: agente-exemplo\n---\n" + corpo, encoding="utf-8")
    (cfg / "ambiente/ambiente.md").write_text("fato sintético do ambiente\n", encoding="utf-8")
    (cfg / "agentes/agente-exemplo.md").write_text(agente if agente is not None else ORIGINAL_AGENTE, encoding="utf-8")
    (cfg / "dominios/dominio-exemplo.md").write_text("---\nsinopse: domínio sintético\n---\n", encoding="utf-8")
    ref_tag = f"abs:{h / 'refs'}" if refs_abs else "home:refs"
    (cfg / "escopos/exemplo.md").write_text(f"---\npasta-referencias: {ref_tag}\n---\nescopo sintético\n", encoding="utf-8")
    (data / "KOINE.md").write_text("# Koine\nregras sintéticas do Koine\n", encoding="utf-8")
    (data / "agentes/hermes.md").write_text("# Hermes\nagente sintético\n", encoding="utf-8")
    refs = h / "refs"
    refs.mkdir()
    (refs / "nota.md").write_text(REFS_NOTA, encoding="utf-8")
    _indice(refs)
    pasta = h / "trabalho/proj1"
    pasta.mkdir(parents=True)
    (pasta / "CONTEXTO.md").write_text(contexto if contexto is not None else ORIGINAL_CONTEXTO, encoding="utf-8")
    return h, pasta


def contexto_pesado(kb):
    """CONTEXTO.md sintético com `kb` KB no corpo (log datado), para passar do máximo da camada."""
    corpo, n = "", 0
    while len((FICHA_CONTEXTO + corpo).encode("utf-8")) < kb * 1024:
        n += 1
        corpo += f"- {1 + n % 28:02d}/11/2026: entrada sintética {n} do log de estado da pasta de teste.\n"
    return FICHA_CONTEXTO + "# Pasta de teste\n\n## Estado\n" + corpo


def contexto_com_corpo_de(nbytes):
    """CONTEXTO.md cujo corpo (sem a ficha, como o Koine o entrega) tem exatamente `nbytes` bytes."""
    cab = "## Estado\n"
    return FICHA_CONTEXTO + cab + "x" * (nbytes - len(cab.encode("utf-8")))


def contexto_com_log(kb):
    """O CONTEXTO.md sintético com um log antigo no fim, até o corpo ter `kb` KB (acima do máximo do contexto da pasta quando kb > 64).
    O log é cronologia sem valor durável, toda em novembro: um destilado honesto o corta inteiro."""
    texto, n = ORIGINAL_CONTEXTO + "\n## Log antigo\n", 0
    while len(texto.encode("utf-8")) < kb * 1024:
        n += 1
        texto += f"- {1 + n % 28:02d}/11/2026: passo {n} do log de conferência de lotes da oficina de teste (cronologia, sem valor durável).\n"
    return texto
