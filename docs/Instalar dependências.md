# Instalar dependências (1x)
pip install openpyxl unidecode

# Processar pedido sem PNCP
python srp_main.py pedido.txt

# Processar + pesquisar PNCP
python srp_main.py pedido.txt --cotacao 1187422

# Só baixar CSV do PNCP
python srp_main.py --relatorio 1187422 --token "Bearer eyJ..."
