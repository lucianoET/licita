#!/usr/bin/env python3
"""
compras_sessao.py — sessão autenticada no Pesquisa de Preços (Compras.gov.br / SERPRO).

A pesquisa de preços do Compras.gov (pesqpreco.estaleiro.serpro.gov.br) não tem
API pública: o frontend Angular fala com o backend usando um JWT que só nasce do
login gov.br, fica no localStorage do navegador e vale 600 s (10 min).

Este módulo resolve duas coisas:

  1. Trazer o token do navegador para o script sem cópia manual e sem passar
     pelo histórico do terminal. `--capturar` sobe um ouvinte em 127.0.0.1 e
     imprime uma linha de JS para colar no console do navegador já logado; o
     token vai direto do navegador para o arquivo de sessão.

  2. Falar com o backend usando esse token, sabendo quando ele expirou.

Arquivo de sessão: ~/.config/dev_licita/compras_sessao.json (modo 600).
Nunca dentro do repositório — o token é credencial do usuário.

Uso:
  python3 compras_sessao.py --capturar
  python3 compras_sessao.py --status
  python3 compras_sessao.py --sondar 1445924
  python3 compras_sessao.py --renovar

Sem dependências externas (stdlib).
"""
import argparse
import base64
import http.server
import json
import os
import secrets
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ORIGEM = "https://pesqpreco.estaleiro.serpro.gov.br"
BASE = ORIGEM + "/pesquisa-precos-backend"
REFERER = ORIGEM + "/pesquisa-precos-frontend/"
TIMEOUT = 30
PORTA_PADRAO = 8777
ESPERA_CAPTURA = 300  # s: tempo que o ouvinte espera pela colagem no navegador
FOLGA_PADRAO = 30     # s: margem antes de considerar o token vencido

# O backend publica o próprio contrato em /v3/api-docs (confirmado 2026-09-18).
# A cópia fica versionada no repo para conferir corpo de requisição sem rede e
# sem token — ver docs/apis_governo.md, seção 5.
CONTRATO_LOCAL = (Path(__file__).resolve().parents[3]
                  / "docs" / "serpro_pesqpreco_openapi.json")

# caminhos onde um backend Spring costuma publicar o contrato; se algum
# responder, some a necessidade de adivinhar corpo de requisição
CAMINHOS_CONTRATO = (
    "/v3/api-docs",
    "/v3/api-docs/swagger-config",
    "/v2/api-docs",
    "/swagger-resources",
    "/openapi.json",
    "/actuator/mappings",
)

# Fontes de preço aceitas pelo sistema, com o inciso da IN SEGES/ME 65/2021 a
# que cada uma corresponde. Rótulos e mapa letra->inciso lidos do bundle do
# frontend (main.b4e043ad.js, 2026-09-18): 'fontes' e trocarLetraPorInciso().
# O preço de internet do MCP entra como 'S' (inciso III).
FONTES = {
    # 'C' não está no combo manual: é a fonte que o próprio sistema insere ao
    # buscar compras homologadas. O inciso I é inferência — o rótulo de 'O'
    # ("exceto Compras.gov.br") é o que fecha a leitura.
    "C": ("Compras.gov.br (compra homologada, fonte automática)", "I"),
    "F": ("Fornecedores", "IV"),
    "O": ("Sistemas Oficiais de Governo - exceto Compras.gov.br", "I"),
    "B": ("Banco de Preços em Saúde", "I"),
    "A": ("Contratações Similares pela Administração Pública", "II"),
    "M": ("Mídias Especializadas", "III"),
    "T": ("Tabelas de Referência", "III"),
    "S": ("Sítios Eletrônicos Especializados", "III"),
}
FONTE_INTERNET = "S"

# Motivos de EXCLUSÃO de preço (DELETE da fonte). Não confundir com tirar o
# preço da composição, que é o toggle compor_fonte() e não pede motivo.
MOTIVOS_EXCLUSAO = {
    1: "Valor Inexequível",
    2: "Valor inconsistente",
    3: "Valor excessivamente elevado",
    4: "Local de entrega não compatível",
    5: "Prazo de entrega não compatível",
    6: "Item diferente do edital",
    7: "Outros",
}
MAX_JUSTIFICATIVA = 500   # o contrato aceita 1000; a tela corta em 500
MAX_MOTIVO_OUTROS = 50

# Candidatos a rota de renovação. O contrato de 2026-09-18 não traz nenhuma:
# provavelmente o refreshToken é consumido pelo gov.br, fora deste backend.
# Enquanto não houver renovação, a janela de trabalho é de 10 min por captura
# e o pipeline da etapa 3 tem que ser reentrante.
CAMINHOS_RENOVACAO = (
    "/v1/auth/refresh",
    "/v1/auth/refresh-token",
    "/v1/token/refresh",
    "/auth/refresh",
)


class SemSessao(Exception):
    """Não há token guardado (rode --capturar)."""


class SessaoExpirada(Exception):
    """O token guardado já venceu (rode --capturar de novo)."""


# ---------------------------------------------------------------- JWT / arquivo

def _payload(token):
    """Payload do JWT como dict. Dict vazio se o token não for decodificável."""
    try:
        parte = token.split(".")[1]
        parte += "=" * (-len(parte) % 4)
        return json.loads(base64.urlsafe_b64decode(parte))
    except Exception:
        return {}


def expira_em(token, agora=None):
    """Segundos até o token vencer. Negativo = vencido. None = JWT sem 'exp'."""
    exp = _payload(token).get("exp")
    if not isinstance(exp, (int, float)):
        return None
    return int(exp - (time.time() if agora is None else agora))


def arquivo_sessao():
    env = os.environ.get("DEV_LICITA_SESSAO")
    if env:
        return Path(env)
    return Path.home() / ".config" / "dev_licita" / "compras_sessao.json"


def gravar_sessao(dados, arquivo=None):
    """Grava a sessão com permissão 600 (o token é credencial do usuário)."""
    caminho = Path(arquivo or arquivo_sessao())
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temporario = caminho.with_name(caminho.name + ".tmp")
    temporario.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    os.chmod(temporario, 0o600)
    temporario.replace(caminho)
    return caminho


def ler_sessao(arquivo=None):
    caminho = Path(arquivo or arquivo_sessao())
    if not caminho.exists():
        return None
    try:
        return json.loads(caminho.read_text(encoding="utf-8"))
    except Exception:
        return None


# ---------------------------------------------------------------- captura

def linha_js(porta, nonce):
    """A linha que o usuário cola no console do navegador logado."""
    return (
        "fetch('http://127.0.0.1:%d/%s',{method:'POST',mode:'no-cors',"
        "headers:{'Content-Type':'text/plain'},body:JSON.stringify({"
        "access:localStorage.getItem('accessToken'),"
        "refresh:localStorage.getItem('refreshToken')})})" % (porta, nonce)
    )


class _Coletor(http.server.BaseHTTPRequestHandler):
    """Ouvinte de uso único em 127.0.0.1; só aceita POST no caminho do nonce."""

    nonce = ""
    recebido = None
    protocol_version = "HTTP/1.1"

    def _cabecalhos(self):
        # Uma resposta por conexão. O ouvinte atende uma requisição de cada vez,
        # e o Chrome manda o preflight de Private Network Access numa conexão
        # keep-alive: mantendo-a aberta, o servidor fica preso nela esperando
        # uma segunda requisição que não vem, e o POST com o token — que o
        # navegador abre em OUTRA conexão — nunca chega a ser aceito. A captura
        # travava sem erro nenhum, dos dois lados.
        self.close_connection = True
        self.send_header("Connection", "close")
        # o navegador exige CORS + Private Network Access para falar com o
        # localhost a partir de uma página https
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Private-Network", "true")
        self.send_header("Content-Length", "0")

    def do_OPTIONS(self):
        self.send_response(204)
        self._cabecalhos()
        self.end_headers()

    def do_POST(self):
        if self.path.strip("/") != _Coletor.nonce:
            self.send_response(404)
            self._cabecalhos()
            self.end_headers()
            return
        tamanho = int(self.headers.get("Content-Length") or 0)
        corpo = self.rfile.read(tamanho) if tamanho else b""
        self.send_response(204)
        self._cabecalhos()
        self.end_headers()
        try:
            _Coletor.recebido = json.loads(corpo or b"{}")
        except Exception:
            _Coletor.recebido = {"_erro": "corpo recebido não é JSON"}

    def log_message(self, *args):
        pass  # silencia o log do http.server


def capturar(porta=PORTA_PADRAO, espera=ESPERA_CAPTURA, saida=sys.stdout):
    """
    Sobe o ouvinte, imprime a linha de JS e espera a colagem.
    Devolve o dict gravado, ou None se estourar o tempo.
    """
    nonce = secrets.token_urlsafe(12)
    _Coletor.nonce = nonce
    _Coletor.recebido = None
    servidor = http.server.HTTPServer(("127.0.0.1", porta), _Coletor)
    servidor.timeout = 1

    print("1) abra o Pesquisa de Precos ja logado (aba do pesqpreco)", file=saida)
    print("2) F12 -> Console -> digite  allow pasting  se o Chrome pedir", file=saida)
    print("3) cole esta linha e de Enter:\n", file=saida)
    print(linha_js(porta, nonce), file=saida)
    print("\naguardando o token (%d s)..." % espera, file=saida)
    saida.flush()

    limite = time.time() + espera
    try:
        while _Coletor.recebido is None and time.time() < limite:
            servidor.handle_request()
    finally:
        servidor.server_close()

    recebido = _Coletor.recebido
    if not recebido or not recebido.get("access"):
        return None

    dados = {
        "access": recebido["access"],
        "refresh": recebido.get("refresh"),
        "capturado_em": int(time.time()),
        "expira_em": expira_em(recebido["access"]),
        "uasg": _payload(recebido["access"]).get("numero_uasg"),
    }
    gravar_sessao(dados)
    return dados


# ---------------------------------------------------------------- cliente HTTP

def _json_ou_texto(texto):
    if not texto:
        return None
    try:
        return json.loads(texto)
    except Exception:
        return texto[:2000]


class Sessao:
    """Cliente HTTP do backend do Pesquisa de Preços, autenticado por JWT."""

    def __init__(self, access, refresh=None, base=BASE):
        self.access = access
        self.refresh = refresh
        self.base = base

    @classmethod
    def do_arquivo(cls, arquivo=None, folga=FOLGA_PADRAO):
        dados = ler_sessao(arquivo)
        if not dados or not dados.get("access"):
            raise SemSessao("nenhum token guardado; rode: compras_sessao.py --capturar")
        sessao = cls(dados["access"], dados.get("refresh"))
        if not sessao.valida(folga):
            raise SessaoExpirada(
                "token vencido ha %d s; rode: compras_sessao.py --capturar"
                % abs(sessao.segundos or 0)
            )
        return sessao

    @property
    def segundos(self):
        """Segundos restantes do token (None se o JWT não trouxer 'exp')."""
        return expira_em(self.access)

    def valida(self, folga=FOLGA_PADRAO):
        restante = self.segundos
        return restante is None or restante > folga

    def _montar(self, caminho, metodo, params, corpo, base,
                aceita="application/json, text/plain, */*"):
        """A requisição autenticada, sem executá-la — comum a `pedir` e `baixar`."""
        url = (base or self.base) + caminho
        if params:
            limpos = {k: v for k, v in params.items() if v is not None and v != ""}
            if limpos:
                url += "?" + urllib.parse.urlencode(limpos)
        dados = None if corpo is None else json.dumps(corpo).encode("utf-8")
        cabecalhos = {
            "Authorization": "Bearer " + self.access,
            "Accept": aceita,
            "Origin": ORIGEM,
            "Referer": REFERER,
            "User-Agent": "dev-licita/1.0",
        }
        if dados is not None:
            cabecalhos["Content-Type"] = "application/json"
        return urllib.request.Request(url, data=dados, method=metodo,
                                      headers=cabecalhos)

    def pedir(self, caminho, metodo="GET", params=None, corpo=None, base=None):
        """
        Devolve sempre um dict {status, corpo, erro} — nunca levanta por HTTP.
        status 0 significa falha de transporte (o motivo vai em 'erro').
        """
        req = self._montar(caminho, metodo, params, corpo, base)
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                texto = r.read().decode("utf-8", "replace")
                return {"status": getattr(r, "status", r.getcode()),
                        "corpo": _json_ou_texto(texto), "erro": None}
        except urllib.error.HTTPError as e:
            texto = (e.read() or b"").decode("utf-8", "replace")
            return {"status": e.code, "corpo": _json_ou_texto(texto), "erro": e.reason}
        except Exception as e:
            return {"status": 0, "corpo": None, "erro": str(e)}

    def baixar(self, caminho, params=None, base=None,
               aceita="application/pdf, application/octet-stream, */*"):
        """
        GET que devolve os BYTES da resposta, sem decodificar nem interpretar.

        `pedir` lê a resposta como UTF-8 com 'replace' e ainda tenta JSON: um
        PDF passado por ali volta com cada byte inválido trocado por U+FFFD, e
        o arquivo salvo não abre. É o caso do relatório da cotação
        (`GET /v1/cotacoes/{id}/relatorio/pdf`, 200 em application/pdf).

        Mesmo contrato dos demais métodos: {status, corpo, erro}, nunca levanta
        por HTTP. Só o 2xx traz bytes em 'corpo'; erro devolve None, porque um
        corpo de erro gravado como .pdf é anexo que parece existir e não abre.
        """
        req = self._montar(caminho, "GET", params, None, base, aceita=aceita)
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                return {"status": getattr(r, "status", r.getcode()),
                        "corpo": r.read(), "erro": None}
        except urllib.error.HTTPError as e:
            e.read()
            return {"status": e.code, "corpo": None, "erro": e.reason}
        except Exception as e:
            return {"status": 0, "corpo": None, "erro": str(e)}

    # atalhos
    def get(self, caminho, params=None):
        return self.pedir(caminho, "GET", params=params)

    def post(self, caminho, corpo, params=None):
        return self.pedir(caminho, "POST", params=params, corpo=corpo)

    def put(self, caminho, corpo, params=None):
        return self.pedir(caminho, "PUT", params=params, corpo=corpo)

    def delete(self, caminho, corpo=None, params=None):
        # o DELETE deste backend leva corpo JSON (ver excluirCompra no bundle)
        return self.pedir(caminho, "DELETE", params=params, corpo=corpo)

    # escritas da composição ------------------------------------------------
    def compor_fonte(self, id_fonte, compor):
        """
        Liga/desliga uma fonte da composição da mediana — é o checkbox
        "Compor" da tela. Corpo é um booleano puro, não um objeto.
        Reversível e sem justificativa: NÃO confundir com excluir_fonte().
        """
        return self.put("/v1/itens-cotacao-fonte/%s" % id_fonte, bool(compor))

    def excluir_fonte(self, id_fonte, motivo, justificativa, outros=None):
        """
        Exclusão lógica da fonte ("Excluir Preço"), com motivo obrigatório
        (MOTIVOS_EXCLUSAO). Não é o que o fluxo do MCP usa — tirar preço da
        composição é compor_fonte(id, False).
        """
        corpo = {"motivoExclusaoCotacao": str(motivo),
                 "justificativaExclusaoCotacao": justificativa,
                 "descricaoOutrosExclusaoCotacao": outros}
        return self.delete("/v1/itens-cotacao-fonte/%s" % id_fonte, corpo)

    # leituras já mapeadas -------------------------------------------------
    def quem_sou_eu(self):
        return self.get("/v1/info")

    def cotacao(self, id_cotacao):
        # GET /v1/cotacoes/{id} não existe (405): a cotação vem por aqui
        return self.get("/v1/cotacoes/%s/informacoes-basicas" % id_cotacao)

    def itens_da_cotacao(self, id_cotacao, pagina=0, tamanho=50):
        return self.get("/v1/itens-cotacao/cotacao/%s" % id_cotacao,
                        {"page": pagina, "size": tamanho})

    def fontes_do_item(self, id_item):
        return self.get("/v1/itens-cotacao-fonte/item-cotacao/%s" % id_item)


# ---------------------------------------------------------------- sondagem

def contrato_local(caminho=None):
    """
    O OpenAPI versionado no repo. Serve para conferir corpo de requisição sem
    rede e sem token — o contrato do backend muda pouco, mas quando mudar é
    este arquivo que tem que ser atualizado (compras_sessao.py --sondar).
    Devolve None se o arquivo não estiver no lugar.
    """
    alvo = Path(caminho or CONTRATO_LOCAL)
    if not alvo.exists():
        return None
    try:
        return json.loads(alvo.read_text(encoding="utf-8"))
    except Exception:
        return None


def campos_do_corpo(nome_schema, contrato=None):
    """
    Campos declarados por um schema do contrato: {campo: {tipo, obrigatorio,
    maxLength, enum}}. Usado para validar o que o script monta ANTES de
    mandar para o sistema do governo.
    """
    doc = contrato or contrato_local()
    if not doc:
        return {}
    esquema = (doc.get("components", {}).get("schemas", {}) or {}).get(nome_schema)
    if not esquema:
        return {}
    obrigatorios = set(esquema.get("required") or ())
    saida = {}
    for campo, definicao in (esquema.get("properties") or {}).items():
        saida[campo] = {
            "tipo": definicao.get("type") or "objeto",
            "obrigatorio": campo in obrigatorios,
            "maxLength": definicao.get("maxLength"),
            "enum": definicao.get("enum"),
        }
    return saida


# Sentinela: None é resposta legítima de contrato_local() quando o arquivo não
# está no lugar, e não pode ser confundida com "o chamador não passou contrato".
_CONTRATO_NAO_INFORMADO = object()


def conferir_corpo(nome_schema, corpo, contrato=_CONTRATO_NAO_INFORMADO):
    """
    Problemas do corpo em relação ao contrato, como lista de mensagens. Lista
    vazia = passou. Sem contrato local, devolve vazio: não se inventa reprovação
    a partir de arquivo ausente.
    """
    doc = contrato_local() if contrato is _CONTRATO_NAO_INFORMADO else contrato
    if not doc:
        return []
    campos = campos_do_corpo(nome_schema, doc)
    if not campos:
        return []
    problemas = []
    for campo, definicao in campos.items():
        if definicao["obrigatorio"] and corpo.get(campo) in (None, ""):
            problemas.append("%s: campo obrigatório ausente" % campo)
    for campo, valor in corpo.items():
        if campo not in campos:
            problemas.append("%s: campo não existe em %s" % (campo, nome_schema))
            continue
        if valor is None:
            continue
        definicao = campos[campo]
        limite = definicao["maxLength"]
        if limite and isinstance(valor, str) and len(valor) > limite:
            problemas.append("%s: %d caracteres, o limite é %d"
                             % (campo, len(valor), limite))
        if definicao["enum"] and valor not in definicao["enum"]:
            problemas.append("%s: valor %r fora de %s"
                             % (campo, valor, definicao["enum"]))
    return problemas


def buscar_contrato(sessao):
    """
    Procura o OpenAPI do backend. Achando, some a necessidade de adivinhar o
    corpo das requisições de escrita — e a sondagem destrutiva fica dispensada.
    """
    achados = []
    for caminho in CAMINHOS_CONTRATO:
        r = sessao.get(caminho)
        achados.append((caminho, r["status"], type(r["corpo"]).__name__))
        if r["status"] == 200 and isinstance(r["corpo"], (dict, list)):
            return caminho, r["corpo"], achados
    return None, None, achados


def tentar_renovar(sessao):
    """Testa os candidatos a rota de renovação. Devolve (caminho, info)."""
    if not sessao.refresh:
        return None, {"erro": "sessão sem refreshToken"}
    tentativas = []
    for caminho in CAMINHOS_RENOVACAO:
        for corpo in ({"refreshToken": sessao.refresh}, {"refresh_token": sessao.refresh}):
            r = sessao.pedir(caminho, "POST", corpo=corpo)
            tentativas.append((caminho, list(corpo)[0], r["status"]))
            if r["status"] == 200:
                return caminho, {"resposta": r, "tentativas": tentativas}
    return None, {"tentativas": tentativas}


def sondar(sessao, id_cotacao, saida=sys.stdout):
    """Mapeia o que dá para fazer com o token, sem escrever nada."""
    def linha(rotulo, r):
        marca = "ok " if 200 <= r["status"] < 300 else "-- "
        print("%s%-46s HTTP %s%s" % (marca, rotulo, r["status"],
                                     "  " + str(r["erro"]) if r["erro"] else ""), file=saida)
        return r

    print("token: %s s restantes | UASG %s"
          % (sessao.segundos, _payload(sessao.access).get("numero_uasg")), file=saida)
    print("\n- contrato da API -", file=saida)
    caminho, contrato, achados = buscar_contrato(sessao)
    for c, status, tipo in achados:
        print("%s%-46s HTTP %s (%s)" % ("ok " if status == 200 else "-- ", c, status, tipo),
              file=saida)

    print("\n- leituras da cotacao %s -" % id_cotacao, file=saida)
    cot = linha("GET /v1/cotacoes/%s" % id_cotacao, sessao.cotacao(id_cotacao))
    itens = linha("GET /v1/itens-cotacao/cotacao/%s" % id_cotacao,
                  sessao.itens_da_cotacao(id_cotacao, tamanho=5))

    print("\n- tabelas de apoio -", file=saida)
    linha("GET /v1/uasgs-compras", sessao.get("/v1/uasgs-compras"))

    return {"contrato_em": caminho, "contrato": contrato,
            "cotacao": cot, "itens": itens}


# ---------------------------------------------------------------- CLI

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--capturar", action="store_true",
                   help="sobe o ouvinte local e recebe o token do navegador")
    p.add_argument("--porta", type=int, default=PORTA_PADRAO)
    p.add_argument("--espera", type=int, default=ESPERA_CAPTURA)
    p.add_argument("--status", action="store_true", help="mostra a sessao guardada")
    p.add_argument("--sondar", metavar="ID_COTACAO",
                   help="mapeia o contrato da API usando uma cotacao existente (so leitura)")
    p.add_argument("--renovar", action="store_true",
                   help="testa as rotas candidatas de renovacao com o refreshToken")
    p.add_argument("--salvar-contrato", metavar="ARQUIVO",
                   help="grava o OpenAPI encontrado em --sondar")
    a = p.parse_args(argv)

    if a.capturar:
        dados = capturar(a.porta, a.espera)
        if not dados:
            print("nada recebido - o token nao chegou.", file=sys.stderr)
            return 1
        print("\ntoken guardado em %s (%s s de validade, UASG %s)"
              % (arquivo_sessao(), dados["expira_em"], dados["uasg"]))
        return 0

    if a.status:
        dados = ler_sessao()
        if not dados:
            print("nenhuma sessao guardada em %s" % arquivo_sessao())
            return 1
        restante = expira_em(dados["access"])
        print("arquivo:  %s" % arquivo_sessao())
        print("UASG:     %s" % dados.get("uasg"))
        print("refresh:  %s" % ("sim" if dados.get("refresh") else "nao"))
        print("validade: %s s %s" % (restante, "(VENCIDO)" if (restante or 0) <= 0 else ""))
        return 0 if (restante or 0) > 0 else 1

    if a.sondar or a.renovar:
        try:
            sessao = Sessao.do_arquivo()
        except (SemSessao, SessaoExpirada) as e:
            print(str(e), file=sys.stderr)
            return 1
        if a.renovar:
            caminho, info = tentar_renovar(sessao)
            print("rota de renovacao: %s" % (caminho or "nenhuma das candidatas respondeu 200"))
            for t in info.get("tentativas", []):
                print("  %-28s %-14s HTTP %s" % t)
            return 0 if caminho else 1
        resultado = sondar(sessao, a.sondar)
        if a.salvar_contrato and resultado["contrato"]:
            Path(a.salvar_contrato).write_text(
                json.dumps(resultado["contrato"], ensure_ascii=False, indent=2),
                encoding="utf-8")
            print("\ncontrato gravado em %s" % a.salvar_contrato)
        return 0

    p.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
