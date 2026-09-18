"""
conftest.py — configuração de import para a suíte pytest da raiz do repo.

Insere no sys.path o diretório dos scripts da skill licitacao-publica, para
que `import precos_abertos` e `import srp_main` funcionem a partir da raiz
do repo (mesmo padrão de sys.path.insert já usado em produção por
srp_main.py, que importa precos_abertos como `pa`).
"""
import os
import sys

import pytest

for _pasta in ("licitacao-publica", "analise-arp"):
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "skills", _pasta, "scripts"))


@pytest.fixture(autouse=True)
def _sem_rede(monkeypatch):
    """
    Nenhum teste acessa a rede: _get é o único ponto de saída HTTP da lib de
    preços. Quem precisa simular resposta faz seu próprio monkeypatch de _get
    (ou de coletar_precos/coletar_contratacoes), que sobrescreve este.
    """
    import precos_abertos as pa

    def bloqueado(path, params=None, base=None):
        raise AssertionError(f"teste tentou acessar a rede: {path}")

    monkeypatch.setattr(pa, "_get", bloqueado)
    # consultas ao catálogo (conferência/sugestão de CATMAT) ficam neutras por
    # padrão; o teste que as exercita faz seu próprio monkeypatch
    monkeypatch.setattr(pa, "conferir_catmat", lambda *a, **k: (None, ""))
    monkeypatch.setattr(pa, "sugerir_catmat", lambda *a, **k: [])
    # consulta SICAF do fornecedor (PRECO-03) idem: neutra por padrão
    monkeypatch.setattr(pa, "consultar_fornecedor", lambda *a, **k: None)
    # busca textual no PNCP (PRECO-01): neutra por padrão
    monkeypatch.setattr(pa, "coletar_pncp_texto", lambda *a, **k: [])
