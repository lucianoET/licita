"""
Estrutura do ETP conferida contra documento real: ETP 41/2026 da UASG 744030
(examples/samples/ETP744030_000041_2026.pdf), impresso pelo ETP Digital.

Numeração e títulos da tela:
   1 Informações Básicas              → preenchido pelo sistema (nº do processo)
   2 Descrição da necessidade         (subitens 2.1 Justificativa de Necessidade, 2.2 Técnica)
   3 Área requisitante                (tabela Área / Responsável)
   4 Descrição dos Requisitos da Contratação
   5 Levantamento de Mercado
   6 Descrição da solução como um todo   (o sistema insere aqui a tabela de itens)
   7 Estimativa das Quantidades a serem Contratadas
   8 Estimativa do Valor da Contratação  (campo "Valor (R$)" + texto)
   9 Justificativa para o Parcelamento ou não da Solução
  10 Contratações Correlatas e/ou Interdependentes
  11 Alinhamento entre a Contratação e o Planejamento
  12 Benefícios a serem alcançados com a contratação   (IN 58/2022, art. 9º, IX)
  13 Providências a serem Adotadas                     (Lei 14.133, art. 18, §1º, X)
  14 Possíveis Impactos Ambientais
  15 Declaração de Viabilidade                         (art. 18, §1º, XIII)
  16 Responsáveis                       → assinaturas, fora do conteúdo redigido
"""
import docs_processo as dp


TELA = [
    ("necessidade", "DESCRIÇÃO DA NECESSIDADE"),
    ("area_requisitante", "ÁREA REQUISITANTE"),
    ("requisitos", "DESCRIÇÃO DOS REQUISITOS DA CONTRATAÇÃO"),
    ("levantamento_mercado", "LEVANTAMENTO DE MERCADO"),
    ("solucao", "DESCRIÇÃO DA SOLUÇÃO COMO UM TODO"),
    ("quantidades", "ESTIMATIVA DAS QUANTIDADES A SEREM CONTRATADAS"),
    ("valor", "ESTIMATIVA DO VALOR DA CONTRATAÇÃO"),
    ("parcelamento", "JUSTIFICATIVA PARA O PARCELAMENTO OU NÃO DA SOLUÇÃO"),
    ("correlatas", "CONTRATAÇÕES CORRELATAS E/OU INTERDEPENDENTES"),
    ("pca", "ALINHAMENTO ENTRE A CONTRATAÇÃO E O PLANEJAMENTO"),
    ("resultados", "BENEFÍCIOS A SEREM ALCANÇADOS COM A CONTRATAÇÃO"),
    ("providencias", "PROVIDÊNCIAS A SEREM ADOTADAS"),
    ("impactos_ambientais", "POSSÍVEIS IMPACTOS AMBIENTAIS"),
    ("viabilidade", "DECLARAÇÃO DE VIABILIDADE"),
]


def test_ordem_e_titulos_da_tela_do_etp_digital():
    assert [(s[0], s[1]) for s in dp.ESTRUTURA["etp"]["secoes"]] == TELA


def test_obrigatorias_seguem_a_in58_art9_par1():
    # IN 58/2022, art. 9º, §1º: incisos I, V, VI, VII e XIII
    obrig = {s[0] for s in dp.ESTRUTURA["etp"]["secoes"] if s[2]}
    assert obrig == {"necessidade", "quantidades", "valor", "parcelamento", "viabilidade"}


def test_numeracao_dos_blocos_bate_com_a_tela():
    """O campo 1 da tela é 'Informações Básicas' (automático): o conteúdo começa no 2."""
    doc = {"tipo": "etp", "secoes": {k: "x" * 60 for k, _ in TELA}}
    numeros = {k: n for n, k, _t, _x in dp._secoes_presentes(doc)}
    assert numeros["necessidade"] == 2
    assert numeros["area_requisitante"] == 3
    assert numeros["viabilidade"] == 15
    txt = dp.blocos_txt(doc)
    assert "=== 2 DESCRIÇÃO DA NECESSIDADE ===" in txt
    assert "=== 15 DECLARAÇÃO DE VIABILIDADE ===" in txt


def test_tr_continua_numerado_a_partir_de_1():
    doc = {"tipo": "tr", "secoes": {"objeto": "x" * 60}}
    assert dp._secoes_presentes(doc)[0][0] == 1


def test_exemplo_de_etp_continua_valido():
    import json
    from pathlib import Path
    doc = json.loads(Path("examples/conteudo_etp_exemplo.json").read_text(encoding="utf-8"))
    assert [p for p in dp.validar(doc) if p["nivel"] == "ERRO"] == []
