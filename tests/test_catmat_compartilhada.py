"""
Alerta de CATMAT compartilhada: quem erra é o item divergente, não o grupo.

Um item de pesquisa pode servir a vários itens do TR quando são variantes de preço
próximo (parafuso M2/M3/M4). O alerta antes marcava TODOS os itens do grupo quando
qualquer um divergia — ou quando um único item estava sem preço-alvo —, enchendo a
aba FONTES de acusação contra itens legítimos. Agora o alerta é por item.
"""
import srp_main as sm


def _reg(item, alvo, catalogo="322027"):
    return {"catalogo": catalogo, "item": item, "alvo": alvo, "alertas": [], "observacoes": []}


def _alertas(reg):
    return " ".join(reg["alertas"])


def test_variantes_proximas_seguem_como_justificativa():
    regs = [_reg(1, 10.0), _reg(2, 11.5), _reg(3, 12.0)]
    sm._alertar_catalogo_reutilizado(regs)
    for r in regs:
        assert not r["alertas"]
        assert any("compartilhado" in o for o in r["observacoes"])


def test_so_o_item_divergente_e_alertado():
    regs = [_reg(1, 10.0), _reg(2, 11.0), _reg(3, 585.0)]
    sm._alertar_catalogo_reutilizado(regs)
    assert not regs[0]["alertas"] and not regs[1]["alertas"]
    assert any("compartilhado" in o for o in regs[0]["observacoes"])
    assert "585" in _alertas(regs[2])          # diz o alvo do proprio item


def test_item_sem_alvo_nao_contamina_os_demais():
    regs = [_reg(1, 10.0), _reg(2, 11.0), _reg(3, None)]
    sm._alertar_catalogo_reutilizado(regs)
    assert not regs[0]["alertas"] and not regs[1]["alertas"]
    assert any("compartilhado" in o for o in regs[0]["observacoes"])
    assert "sem preço-alvo" in _alertas(regs[2])


def test_sem_nenhum_alvo_nao_vira_alerta_de_divergencia():
    regs = [_reg(1, None), _reg(2, None)]
    sm._alertar_catalogo_reutilizado(regs)
    for r in regs:
        assert "divergem" not in _alertas(r)


def test_catalogo_usado_por_um_item_so_nao_gera_nada():
    regs = [_reg(1, 10.0), _reg(2, 500.0, catalogo="999999")]
    sm._alertar_catalogo_reutilizado(regs)
    assert not regs[0]["alertas"] and not regs[1]["alertas"]
    assert not regs[0]["observacoes"] and not regs[1]["observacoes"]
