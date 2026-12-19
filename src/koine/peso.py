"""Peso do contexto por camada (jd-task #1702).

Uma medida só, consultada pelo launch, pelo `koine gerar` e pelo `koine validar`:
os três têm de chegar ao mesmo tamanho por camada, senão a ferramenta que avisa
antes discorda da que barra na hora. A função recebe CAMINHOS, não o contexto
montado, para quem não pode escrever em disco (o `validar`) montar os mesmos
caminhos por conta própria.

Unidade: bytes do que a camada entrega ao agente, com a mesma regra do render
(frontmatter fora, H1 demovido, índices com a repetição entre domínios resolvida).

Nada aqui derruba a sessão: arquivo ausente, ilegível ou o que levantar vira
"camada sem medida", e sem medida não há alerta.
"""
import os
from dataclasses import dataclass

from koine import paths, render

# Referência de tamanho por camada, em KB (não é limite: o alerta não bloqueia nada). Camadas fora desta tabela (Koine) e o agente que mora no
# vault (Hermes) são medidos e NUNCA alertam: moram no vault instalado, somente
# leitura, e o usuário não os edita. Valores da medição de 18/12/2026 (#1701, três
# instalações; decisão do titular): Usuário, Agente e Escopo pelo dobro da mediana
# da instalação mais enxuta (a do mantenedor, antiga e quase vazia, fora da base),
# múltiplo de 4 KB; Referências é o teto do ciclo 6; Contexto da sessão vem do teste
# de efeito de 08/12. O "Ambiente do usuário" é PROVISÓRIO (igual ao do Usuário): a
# camada nasceu na 0.21.0 e não há dado medido dela.
LIMITES_KB = {
    "Usuário": 8,
    "Ambiente do usuário": 8,
    "Agente": 8,
    "Escopo": 4,
    "Referências": 40,
    "Contexto da sessão": 64,
}
NAO_MEDIDAS = ("Ambiente do usuário",)


@dataclass(frozen=True)
class Camada:
    nome: str
    bytes: int
    limite: "int | None"   # em bytes; None = não alerta

    @property
    def excedeu(self) -> bool:
        return self.limite is not None and self.bytes > self.limite


def _corpo(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        texto = f.read()
    return render.demover_h1(render.strip_frontmatter(texto)).rstrip("\n")


def _tamanho(texto: str) -> int:
    return len(texto.encode("utf-8"))


def _no_vault(path: str) -> bool:
    """O arquivo mora dentro do vault instalado (somente leitura)? Comparação por
    caminho resolvido e com separador: `vault-meu` ao lado de `vault` não é vault."""
    try:
        vault = os.path.normcase(os.path.realpath(paths.vault_dir()))
        alvo = os.path.normcase(os.path.realpath(path))
        return os.path.commonpath([vault, alvo]) == vault
    except Exception:
        return False


def _camada(nome: str, n: int, path: str = "") -> Camada:
    kb = LIMITES_KB.get(nome)
    if nome == "Agente" and path and _no_vault(path):
        kb = None
    return Camada(nome, n, None if kb is None else kb * 1024)


def medir(usuario: str = "", koine: str = "", ambiente: str = "", agente: str = "",
          escopo: str = "", indice_paths=(), contexto: str = "") -> list:
    """Uma `Camada` por entrada que existe e se deixa ler, na ordem do documento."""
    saida = []
    for nome, path in (("Usuário", usuario), ("Koine", koine),
                       ("Ambiente do usuário", ambiente), ("Agente", agente),
                       ("Escopo", escopo)):
        if not path:
            continue
        try:
            saida.append(_camada(nome, _tamanho(_corpo(path)), path))
        except Exception:
            continue
    if indice_paths:
        try:
            partes = render.secoes_de_indice(list(indice_paths))
            if partes:
                total = sum(_tamanho(render.demover_h1(render.strip_frontmatter(p.conteudo)).rstrip("\n"))
                            for p in partes)
                saida.append(_camada("Referências", total))
        except Exception:
            pass
    if contexto:
        try:
            saida.append(_camada("Contexto da sessão", _tamanho(_corpo(contexto))))
        except Exception:
            pass
    return saida


def de_cm(cm) -> list:
    """As camadas de um contexto montado, com a mesma regra de quem o renderiza
    (bootstrap não leva escopo nem índices). Nunca levanta."""
    try:
        bootstrap = cm.bootstrap
        return medir(usuario=cm.usuario_path, koine=cm.koine_path,
                     ambiente=cm.ambiente_path, agente=cm.agente_path,
                     escopo="" if bootstrap else cm.escopo_path,
                     indice_paths=() if bootstrap else cm.indice_paths,
                     contexto=cm.contexto_path)
    except Exception:
        return []


def excessos(camadas: list) -> list:
    return [c for c in camadas if c.excedeu]


def _kb(n: int) -> str:
    return f"{n / 1024:.1f}".replace(".", ",")


def linha_de_alerta(camadas: list) -> str:
    """O bloco que o agente recebe. Vazio quando nenhuma camada passou da referência."""
    ex = excessos(camadas)
    if not ex:
        return ""
    itens = "\n".join(
        f"- {c.nome}: {_kb(c.bytes)} KB (referência {_kb(c.limite)} KB)"
        + (" — referência provisória, ainda não medida" if c.nome in NAO_MEDIDAS else "")
        for c in ex)
    return ("## Peso do contexto\n\n"
            "Camadas acima da referência de tamanho nesta sessão (a referência não é limite "
            "nem erro):\n\n" + itens + "\n\n"
            "Avise o usuário **uma vez**, no começo, que vale avaliar a destilação do "
            "contexto (`/kn-07-destila-contexto`). O critério dela é não perder "
            "conhecimento, não chegar a um número: não corte conteúdo só para ficar "
            "abaixo da referência. Se esta sessão é uma rotina "
            "agendada, sem humano, registre o aviso onde a rotina registra o que "
            "encontra. Não interrompa o trabalho por causa disso. Este aviso foi "
            "escrito junto com o contexto desta sessão: o `koine gerar` não o "
            "atualiza sozinho, e depois de destilar é preciso gerar de novo.\n")
