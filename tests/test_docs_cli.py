"""
Tarefa 6 (Fase 2): CLI docs_processo.main(). Regra central: com ERRO, nada é gerado.
"""
import json
import shutil
from pathlib import Path

import pytest

import docs_processo as dp

RAIZ = Path(__file__).resolve().parents[1]
EX_ETP = RAIZ / "examples" / "conteudo_etp_exemplo.json"


def _json(tmp_path, dados, nome="conteudo.json"):
    p = tmp_path / nome
    p.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    return p


def _tr(itens=True, **extra):
    d = {
        "tipo": "tr",
        "cabecalho": {"objeto": "Registro de preços de materiais elétricos"},
        "valor_total": 24.0,
        "secoes": {k: f"Texto técnico da seção {k}, redigido para o termo de referência do processo."
                   for k, *_ in dp.ESTRUTURA["tr"]["secoes"]},
    }
    if itens:
        d["itens"] = [{"num": 1, "catmat": "150411", "descricao": "Fita isolante", "un": "UN",
                       "qtd": 2, "valor_unit": 12}]
    d.update(extra)
    return d


def test_etp_exemplo_gera_txt_e_docx(tmp_path):
    pytest.importorskip("docx")
    rc = dp.main(["etp", str(EX_ETP), "--saida", str(tmp_path)])
    assert rc == 0
    assert sorted(p.name for p in tmp_path.iterdir()) == ["ETP.docx", "ETP_campos.txt"]
    assert (tmp_path / "ETP_campos.txt").read_text(encoding="utf-8").startswith("RASCUNHO")


def test_tr_gera_quatro_arquivos(tmp_path):
    pytest.importorskip("docx")
    entrada = _json(tmp_path, _tr())
    saida = tmp_path / "out"
    assert dp.main(["tr", str(entrada), "--saida", str(saida)]) == 0
    assert sorted(p.name for p in saida.iterdir()) == [
        "TR.docx", "TR_AnexoI.csv", "TR_AnexoI.xlsx", "TR_campos.txt"]


def test_saida_padrao_e_a_pasta_do_json(tmp_path):
    pytest.importorskip("docx")
    copia = tmp_path / "etp.json"
    shutil.copy(EX_ETP, copia)
    assert dp.main(["etp", str(copia)]) == 0
    assert (tmp_path / "ETP.docx").exists()


def test_erro_nao_gera_nada(tmp_path, capsys):
    d = json.loads(EX_ETP.read_text(encoding="utf-8"))
    del d["secoes"]["valor"]
    entrada = _json(tmp_path, d)
    saida = tmp_path / "out"
    assert dp.main(["etp", str(entrada), "--saida", str(saida)]) == 1
    assert not saida.exists() or not any(saida.iterdir())
    err = capsys.readouterr().err
    assert "[ERRO] valor" in err and "Nada gerado" in err


def test_tr_sem_itens_e_erro(tmp_path, capsys):
    entrada = _json(tmp_path, _tr(itens=False))
    assert dp.main(["tr", str(entrada), "--saida", str(tmp_path / "o")]) == 1
    assert "Anexo I" in capsys.readouterr().err


def test_item_sem_preco_e_erro(tmp_path, capsys):
    d = _tr()
    d["itens"][0]["valor_unit"] = None
    entrada = _json(tmp_path, d)
    assert dp.main(["tr", str(entrada), "--saida", str(tmp_path / "o")]) == 1
    assert "sem preço" in capsys.readouterr().err


def test_valor_total_divergente_bloqueia(tmp_path):
    entrada = _json(tmp_path, _tr(valor_total=999.0))
    assert dp.main(["tr", str(entrada), "--saida", str(tmp_path / "o")]) == 1


def test_tr_com_planilha(tmp_path):
    pytest.importorskip("docx")
    sm = pytest.importorskip("srp_main")
    from test_docs_anexo import _item
    planilha = tmp_path / "SRP.xlsx"
    sm.gerar_planilha([_item(1, 2, 10.0, mediana=12.0)], str(planilha))
    d = _tr(itens=False)
    entrada = _json(tmp_path, d)
    saida = tmp_path / "o"
    assert dp.main(["tr", str(entrada), "--planilha", str(planilha), "--saida", str(saida)]) == 0
    assert (saida / "TR_AnexoI.xlsx").exists()


def test_json_invalido(tmp_path):
    p = tmp_path / "ruim.json"
    p.write_text('{"tipo": "etp",\n "secoes": {,}}', encoding="utf-8")
    with pytest.raises(SystemExit, match="linha 2"):
        dp.main(["etp", str(p)])


def test_tipo_do_comando_diferente_do_json(tmp_path, capsys):
    assert dp.main(["tr", str(EX_ETP), "--saida", str(tmp_path)]) == 1
    assert "[ERRO] tipo" in capsys.readouterr().err


def test_estrito_bloqueia_placeholder(tmp_path):
    pytest.importorskip("docx")
    d = json.loads(EX_ETP.read_text(encoding="utf-8"))
    d["cabecalho"]["processo"] = "[NUMERO DO PROCESSO]"
    entrada = _json(tmp_path, d)
    assert dp.main(["etp", str(entrada), "--saida", str(tmp_path / "a")]) == 0
    assert dp.main(["etp", str(entrada), "--saida", str(tmp_path / "b"), "--estrito"]) == 1


def test_informa_simbolos_convertidos(tmp_path, capsys):
    pytest.importorskip("docx")
    d = json.loads(EX_ETP.read_text(encoding="utf-8"))
    d["secoes"]["requisitos"] += " Tensão ≥ 600 V."
    entrada = _json(tmp_path, d)
    assert dp.main(["etp", str(entrada), "--saida", str(tmp_path / "o")]) == 0
    assert "≥" in capsys.readouterr().err


# ── Tarefa 7: documentação amarrada ao código ───────────────────────────────
REF = RAIZ / "skills" / "licitacao-publica" / "references"


def test_exemplo_tr_valida_sem_erro():
    d = dp.carregar(RAIZ / "examples" / "conteudo_tr_exemplo.json")
    itens = [dp._item(i, n) for n, i in enumerate(d["itens"], 1)]
    pend = dp.validar(d, total_anexo=dp.total_itens(itens))
    assert [p for p in pend if p["nivel"] == "ERRO"] == []


def test_conteudo_json_md_documenta_todas_as_chaves():
    texto = (REF / "conteudo-json.md").read_text(encoding="utf-8")
    for tipo, est in dp.ESTRUTURA.items():
        for chave, *_ in est["secoes"]:
            assert f"`{chave}`" in texto, f"{tipo}.{chave} não documentada"


def test_referencia_etp_tem_13_elementos_da_in58():
    texto = (REF / "etp.md").read_text(encoding="utf-8")
    assert "IN SEGES/ME nº 58/2022, art. 9º" in texto
    for _, titulo, *_ in dp.ESTRUTURA["etp"]["secoes"]:
        assert titulo in texto, titulo


def test_skill_usa_arial_e_docs_processo():
    skill = (RAIZ / "skills" / "licitacao-publica" / "SKILL.md").read_text(encoding="utf-8")
    assert "Calibri" not in skill
    assert "Arial 12" in skill and "docs_processo.py" in skill


def test_planilha_prevalece_sobre_itens_do_json(tmp_path, capsys):
    # a planilha do processo é a fonte atualizada da pesquisa; itens do JSON
    # ficam para trás com AVISO, e o valor_total é conferido contra a planilha
    sm = pytest.importorskip("srp_main")
    from test_docs_anexo import _item
    planilha = tmp_path / "SRP.xlsx"
    sm.gerar_planilha([_item(1, 2, 10.0, mediana=15.0)], str(planilha))   # total 30
    entrada = _json(tmp_path, _tr())                                        # JSON diz 24
    rc = dp.main(["tr", str(entrada), "--planilha", str(planilha), "--saida", str(tmp_path / "o")])
    err = capsys.readouterr().err
    assert rc == 1
    assert "--planilha" in err and "ignorados" in err
    assert "[ERRO] valor_total" in err
