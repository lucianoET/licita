"""
conftest.py — configuração de import para a suíte pytest da raiz do repo.

Insere no sys.path o diretório dos scripts da skill licitacao-publica, para
que `import precos_abertos` e `import srp_main` funcionem a partir da raiz
do repo (mesmo padrão de sys.path.insert já usado em produção por
srp_main.py, que importa precos_abertos como `pa`).
"""
import os
import sys

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "skills", "licitacao-publica", "scripts"),
)
