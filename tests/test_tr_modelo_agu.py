"""
Estrutura do TR conferida contra documento real: TR 744030/000046/2026 assinado
(examples/samples/TR744030_000046_2026_assinado.pdf), gerado pelo TR Digital com o
"Modelo de Termo de Referência – Aquisições – Licitação e Contratação Direta – Lei
14.133/2021" da Câmara Nacional de Modelos de Licitações e Contratos (CGU/AGU),
atualização DEZ/2025.

Ordem real do corpo do TR:
  1 CONDIÇÕES GERAIS DA CONTRATAÇÃO
  2 FUNDAMENTAÇÃO E DESCRIÇÃO DA NECESSIDADE DA CONTRATAÇÃO
  3 DESCRIÇÃO DA SOLUÇÃO COMO UM TODO CONSIDERADO O CICLO DE VIDA DO OBJETO
  4 REQUISITOS DA CONTRATAÇÃO            (subtítulos: Sustentabilidade, Garantia da contratação)
  5 MODELO DE EXECUÇÃO DO OBJETO         (Condições de entrega, Garantia/manutenção/assistência
                                          técnica, Recebimento)
  6 MODELO DE GESTÃO DO CONTRATO         (Fiscalização técnica/administrativa, Gestor)
  7 INFRAÇÕES E SANÇÕES ADMINISTRATIVAS
  8 CRITÉRIOS DE MEDIÇÃO E DE PAGAMENTO
  9 FORMA E CRITÉRIOS DE SELEÇÃO DO FORNECEDOR E FORMA DE FORNECIMENTO
 10 ESTIMATIVAS DO VALOR DA CONTRATAÇÃO
 11 ADEQUAÇÃO ORÇAMENTÁRIA
 12 DISPOSIÇÕES FINAIS
Obrigações das partes e regras contratuais ficam nos ANEXOS (minuta / instrumento
substitutivo), não no corpo — por isso não são seções do TR aqui.
"""
import docs_processo as dp


ORDEM_AGU = [
    ("objeto", "CONDIÇÕES GERAIS DA CONTRATAÇÃO"),
    ("fundamentacao", "FUNDAMENTAÇÃO E DESCRIÇÃO DA NECESSIDADE DA CONTRATAÇÃO"),
    ("solucao", "DESCRIÇÃO DA SOLUÇÃO COMO UM TODO CONSIDERADO O CICLO DE VIDA DO OBJETO"),
    ("requisitos", "REQUISITOS DA CONTRATAÇÃO"),
    ("execucao", "MODELO DE EXECUÇÃO DO OBJETO"),
    ("gestao", "MODELO DE GESTÃO DO CONTRATO"),
    ("sancoes", "INFRAÇÕES E SANÇÕES ADMINISTRATIVAS"),
    ("pagamento", "CRITÉRIOS DE MEDIÇÃO E DE PAGAMENTO"),
    ("selecao", "FORMA E CRITÉRIOS DE SELEÇÃO DO FORNECEDOR E FORMA DE FORNECIMENTO"),
    ("valor", "ESTIMATIVAS DO VALOR DA CONTRATAÇÃO"),
    ("orcamento", "ADEQUAÇÃO ORÇAMENTÁRIA"),
    ("disposicoes", "DISPOSIÇÕES FINAIS"),
]


def test_ordem_e_titulos_do_modelo_agu():
    assert [(s[0], s[1]) for s in dp.ESTRUTURA["tr"]["secoes"]] == ORDEM_AGU


def test_todas_as_secoes_do_corpo_sao_obrigatorias():
    # o modelo da AGU imprime as 12; omitir uma é lacuna, não escolha
    assert all(s[2] for s in dp.ESTRUTURA["tr"]["secoes"])


def test_secao_realocada_avisa_onde_o_texto_entra():
    doc = {"tipo": "tr", "secoes": {"garantia": "Garantia de 12 meses."}}
    erros = [p for p in dp.validar(doc) if p["nivel"] == "ERRO" and p["secao"] == "garantia"]
    assert erros, "seção que saiu da estrutura precisa gerar ERRO"
    assert "execucao" in erros[0]["msg"]


def test_obrigacoes_apontam_para_o_anexo():
    doc = {"tipo": "tr", "secoes": {"obrigacoes": "Compete à contratada..."}}
    erros = [p for p in dp.validar(doc) if p["secao"] == "obrigacoes"]
    assert erros and "anexo" in erros[0]["msg"].lower()


def test_exemplo_de_conteudo_continua_valido():
    import json
    from pathlib import Path
    doc = json.loads(Path("examples/conteudo_tr_exemplo.json").read_text(encoding="utf-8"))
    assert [p for p in dp.validar(doc) if p["nivel"] == "ERRO"] == []
