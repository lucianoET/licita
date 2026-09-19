#!/usr/bin/env python3
"""
pesquisa_compras.py — ciclo MCP → cotação no Compras.gov → MCP (etapa 3).

Lê o MCP aprovado, cria e preenche a pesquisa de preços no Compras.gov e
devolve CATMAT e mediana oficiais para a planilha.

O token do Compras.gov vive 600 s e o backend não tem rota de renovação, então
o ciclo é interrompido no meio como regra. Todo progresso vai para um
livro-razão ao lado do MCP (`<mcp>.cotacao.json`) e `--continuar` retoma de
onde parou, sem refazer nem duplicar o que já entrou no sistema do governo.

Concluir a cotação não é deste script: é ato do usuário, na tela, depois de
revisar. O script para no rascunho pronto.

Uso:
  python3 pesquisa_compras.py --arquivo MCP.xlsx --criar
  python3 pesquisa_compras.py --arquivo MCP.xlsx --continuar
  python3 pesquisa_compras.py --arquivo MCP.xlsx --status

Sem dependências externas além das já usadas pelo repo.
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import compras_sessao as cs          # noqa: E402
import mcp_processo as mp            # noqa: E402
import precos_abertos as pa          # noqa: E402

VERSAO_RAZAO = 1

# ordem do ciclo por item; comparar posição diz o que já foi feito
ETAPAS = ("criado", "itens", "catmat", "fontes", "manual", "composto", "pronto")


class McpAlterado(Exception):
    """O MCP mudou depois que a cotação começou."""


def caminho_do_razao(caminho_mcp):
    """`<mcp sem extensão>.cotacao.json`, ao lado da planilha."""
    p = Path(caminho_mcp)
    return p.with_name(p.stem + ".cotacao.json")


def _item_vazio():
    return {"id_item": None, "catmat": None, "candidatos_testados": [],
            "id_fonte_manual": None, "composicao": [], "mediana": None,
            "etapa": ETAPAS[0]}


class Razao:
    """Progresso da cotação, por item. Único ponto de verdade da reentrância."""

    def __init__(self, caminho, dados):
        self.caminho = Path(caminho)
        self.dados = dados

    @classmethod
    def abrir(cls, caminho_mcp, assinatura):
        """
        Carrega o razão existente ou cria um novo. Assinatura diferente da
        gravada levanta McpAlterado: continuar sobre um MCP editado produz
        cotação que não corresponde ao mapa aprovado.
        """
        caminho = caminho_do_razao(caminho_mcp)
        if caminho.exists():
            dados = json.loads(caminho.read_text(encoding="utf-8"))
            gravada = dados.get("assinatura_mcp")
            if gravada != assinatura:
                raise McpAlterado(
                    "o MCP mudou depois que a cotação começou (assinatura %s no "
                    "razão, %s na planilha): aprove o MCP de novo e recomece a "
                    "cotação, ou restaure a versão aprovada" % (gravada, assinatura))
            return cls(caminho, dados)
        return cls(caminho, {"versao": VERSAO_RAZAO,
                             "mcp": Path(caminho_mcp).name,
                             "assinatura_mcp": assinatura,
                             "id_cotacao": None,
                             "itens": {}})

    def salvar(self):
        self.caminho.write_text(
            json.dumps(self.dados, ensure_ascii=False, indent=2), encoding="utf-8")
        return self.caminho

    def item(self, num):
        """Estado do item, criando a entrada vazia se for a primeira vez."""
        return self.dados["itens"].setdefault(str(num), _item_vazio())

    def marcar(self, num, **campos):
        """Atualiza campos do item sem apagar o que já estava."""
        self.item(num).update(campos)
        return self.item(num)

    def concluiu(self, num, etapa):
        """True se o item já alcançou (ou passou de) essa etapa."""
        return ETAPAS.index(self.item(num)["etapa"]) >= ETAPAS.index(etapa)
