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
import datetime
import json
import math
import os
import statistics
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


class RazaoIlegivel(Exception):
    """
    O razão existe mas não serve para retomar: corrompido, de outra versão ou
    editado à mão.

    É erro, e não motivo para começar do zero: um razão descartado faz o
    --continuar perder o id_cotacao, abrir outra cotação e relançar todos os
    itens no registro do governo.
    """


class EtapaDesconhecida(Exception):
    """Etapa fora de ETAPAS: razão de outra versão, ou nome errado na chamada."""


def caminho_do_razao(caminho_mcp):
    """`<mcp sem extensão>.cotacao.json`, ao lado da planilha."""
    p = Path(caminho_mcp)
    return p.with_name(p.stem + ".cotacao.json")


def _item_vazio():
    """
    Estado inicial de um item.

    É função, e não constante copiada rasa, de propósito: as listas têm que ser
    novas a cada item. Compartilhadas, o item 2 apareceria com os candidatos de
    CATMAT testados pelo item 1, o ciclo pularia a busca e o CATMAT errado
    entraria no MCP aprovado.
    """
    return {"id_item": None, "catmat": None, "catmat_no_sistema": None,
            "candidatos_testados": [], "filtro": None, "id_fonte_manual": None,
            "composicao": [], "mediana": None, "mediana_oficial": None,
            "delta_pct": None, "aviso": None, "etapa": ETAPAS[0]}


def _recado_ilegivel(caminho, motivo):
    return ("o livro-razão %s %s: não dá para retomar a cotação por ele. "
            "Recupere à mão, pelo número da cotação no Compras.gov — apagar o "
            "razão faria o --continuar abrir outra cotação e duplicar os itens "
            "no registro do governo" % (caminho, motivo))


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

        Razão ilegível também levanta, em vez de virar razão novo: recomeçar
        calado é o caminho da duplicação.
        """
        caminho = caminho_do_razao(caminho_mcp)
        if caminho.exists():
            return cls(caminho, cls._ler(caminho, assinatura))
        return cls(caminho, {"versao": VERSAO_RAZAO,
                             "mcp": Path(caminho_mcp).name,
                             "assinatura_mcp": assinatura,
                             "id_cotacao": None,
                             "itens": {}})

    @staticmethod
    def _ler(caminho, assinatura):
        """Lê e confere o razão do disco antes de deixar o ciclo confiar nele."""
        try:
            dados = json.loads(caminho.read_text(encoding="utf-8"))
        except ValueError as e:
            raise RazaoIlegivel(_recado_ilegivel(caminho, "não é JSON válido (%s)" % e))
        if not isinstance(dados, dict):
            raise RazaoIlegivel(_recado_ilegivel(caminho, "não tem a forma de um razão"))
        if dados.get("versao") != VERSAO_RAZAO:
            raise RazaoIlegivel(_recado_ilegivel(
                caminho, "é da versão %r, e este script só lê a versão %s"
                % (dados.get("versao"), VERSAO_RAZAO)))
        if not isinstance(dados.get("itens"), dict):
            raise RazaoIlegivel(_recado_ilegivel(caminho, "está sem o mapa de itens"))
        gravada = dados.get("assinatura_mcp")
        if gravada != assinatura:
            raise McpAlterado(
                "o MCP mudou depois que a cotação começou (assinatura %s no "
                "razão, %s na planilha): aprove o MCP de novo e recomece a "
                "cotação, ou restaure a versão aprovada" % (gravada, assinatura))
        return dados

    def salvar(self):
        """
        Grava em temporário e troca de uma vez, como compras_sessao.gravar_sessao.

        write_text direto zera o arquivo antes do primeiro byte: um Ctrl-C nessa
        janela — e o ciclo salva depois de cada passo de rede, então a janela
        aparece dezenas de vezes por execução — deixaria o razão ilegível. Sem
        razão não há id_cotacao, o --continuar abre outra cotação e relança todos
        os itens no registro do governo.
        """
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        temporario = self.caminho.with_name(self.caminho.name + ".tmp")
        temporario.write_text(
            json.dumps(self.dados, ensure_ascii=False, indent=2), encoding="utf-8")
        temporario.replace(self.caminho)
        return self.caminho

    def item(self, num):
        """Estado do item, criando a entrada vazia se for a primeira vez."""
        return self.dados["itens"].setdefault(str(num), _item_vazio())

    def marcar(self, num, **campos):
        """Atualiza campos do item sem apagar o que já estava."""
        self.item(num).update(campos)
        return self.item(num)

    def concluiu(self, num, etapa):
        """
        True se o item já alcançou (ou passou de) essa etapa.

        Consulta não grava: perguntar por um item que nunca existiu deixaria no
        razão uma entrada fantasma, que o --continuar seguinte trataria como
        trabalho pendente de verdade.
        """
        atual = self.dados["itens"].get(str(num), _item_vazio())["etapa"]
        return self._posicao(atual, num) >= self._posicao(etapa)

    def _posicao(self, etapa, num=None):
        """
        Posição da etapa no ciclo.

        Nome fora de ETAPAS levanta com item e etapa no texto: o ValueError nu
        do tuple.index não diz nem qual item nem qual razão, e tratar o nome
        desconhecido como "ainda não" faria o ciclo refazer no sistema do
        governo passos que já deu.
        """
        if etapa not in ETAPAS:
            onde = ("o item %s do razão %s está na" % (num, self.caminho)
                    if num is not None else "consulta a")
            raise EtapaDesconhecida(
                "%s etapa desconhecida %r; as do ciclo são: %s"
                % (onde, etapa, ", ".join(ETAPAS)))
        return ETAPAS.index(etapa)


# ---------------------------------------------------------------- montagem

MAX_DESCRICAO = 1000
MAX_SIGLA_UN = 7
MAX_NOME_UN = 20
TIPO_MATERIAL = "M"


def _corta(texto, limite):
    return (texto or "")[:limite] or None


def _inteiro_para_cima(valor):
    """A API só aceita quantidade inteira; para baixo compraria menos que o pedido."""
    return int(math.ceil(float(valor)))


def _quantidade_a_cotar(item):
    """
    Quantidade da cotação: a otimizada quando preenchida, senão a do pedido.

    Não existe valor padrão: quantidade inventada entraria calada num registro
    oficial de pesquisa de preços. Ausência nas duas colunas, zero nas duas,
    negativo e valor não numérico são recusados nomeando o item e a coluna —
    o erro nu do float() não diria qual linha do MCP consertar nem qual célula.
    Zero na coluna otimizada é célula não preenchida e cai para a do pedido;
    negativo é dado corrompido em qualquer uma das duas, e não cai para lugar
    nenhum: a unidade otimizada continuaria valendo, e a cotação sairia com a
    quantidade do pedido na embalagem errada.
    """
    escolhida = None
    for chave in ("qtd_otm", "qtd"):
        bruto = item.get(chave)
        if bruto is None or str(bruto).strip() == "":
            continue
        try:
            valor = float(bruto)
        except (TypeError, ValueError):
            raise ValueError(
                "item %s com quantidade inválida em %s (%r): não dá para cotar"
                % (item.get("num"), chave, bruto))
        if valor < 0:
            raise ValueError(
                "item %s com quantidade negativa em %s (%s): não dá para cotar"
                % (item.get("num"), chave, bruto))
        if valor > 0 and escolhida is None:
            escolhida = valor
    if escolhida is None:
        raise ValueError("item %s sem quantidade: não dá para cotar"
                         % item.get("num"))
    return _inteiro_para_cima(escolhida)


def _otimizada_em_uso(item):
    """
    True quando a quantidade que vai para a cotação é a otimizada.

    Mesma leitura de `_quantidade_a_cotar`: célula vazia e zero são coluna não
    preenchida. Valor inválido ou negativo não se decide aqui —
    `_quantidade_a_cotar` roda antes e para o item nomeando a coluna.
    """
    bruto = item.get("qtd_otm")
    if bruto is None or str(bruto).strip() == "":
        return False
    try:
        return float(bruto) > 0
    except (TypeError, ValueError):
        return False


def _unidade_a_cotar(item):
    """
    A unidade de fornecimento da cotação: a otimizada quando existe.

    QTD OTIM. preenchida com UN OTIM. vazia é recusa, e não queda para a unidade
    do pedido. A quantidade otimizada é contada NA embalagem: 3 com UN OTIM.
    "CX" são três caixas; caindo para "PC", a cotação sai com três peças onde
    deviam ir três caixas de 250. Não derruba nada, não aparece na tela e entra
    assim num registro oficial de pesquisa de preços — é o erro mais caro que
    esta montagem pode cometer, e por isso é o único par que ela recusa.

    Faltando as duas unidades vale "UN": `validar_mcp` trata unidade ausente
    como AVISO, não ERRO, e um MCP legitimamente aprovado chega aqui sem ela.
    """
    un_otm = str(item.get("un_otm") or "").strip()
    if un_otm:
        return un_otm
    if _otimizada_em_uso(item):
        raise ValueError(
            "item %s com QTD OTIM. preenchida e UN OTIM. vazia: a cotação "
            "sairia com a quantidade otimizada na embalagem do pedido — não dá "
            "para cotar" % item.get("num"))
    return str(item.get("un") or "").strip() or "UN"


def _descricao_do_tr(item):
    """
    A descrição aprovada pelo usuário, sem os espaços da célula.

    Não existe reserva: a do pedido é rastro da requisição — texto de anúncio
    de loja, que ninguém aprovou. Sem DESCRIÇÃO (TR) o item para aqui, nomeado,
    em vez de levar esse texto para o registro oficial. Vale para o item da
    cotação e para a fonte manual, que entram no mesmo lugar.
    """
    descricao = (item.get("desc_tr") or "").strip()
    if not descricao:
        raise ValueError("item %s sem descrição (TR): não dá para cotar"
                         % item.get("num"))
    return descricao


def _catmat_inteiro(item):
    """
    CATMAT como inteiro, ou None quando a coluna está vazia.

    A planilha devolve o código com casa decimal quando a célula é numérica
    ("150413.0"): é a mesma grafia do mesmo código e converte-se — inclusive na
    notação exponencial ("1.5e5"), que é o mesmo inteiro escrito de outro jeito.
    Fração de verdade, texto, zero e negativo são dado corrompido, e param o
    item nomeando-o: o contrato aceita 0 e -5 calado, e o ValueError nu do int()
    não diria qual linha do MCP consertar nem qual valor derrubou o ciclo.

    Célula vazia devolve None — item sem CATMAT é lícito, e a pesquisa sugere um
    depois. Só não se confunde célula vazia com o zero escrito nela: `0` e "0"
    são o mesmo código inválido, e nenhum dos dois é ausência.
    """
    bruto = item.get("catmat")
    bruto = "" if bruto is None else str(bruto).strip()
    if not bruto:
        return None
    try:
        numero = float(bruto)
    except ValueError:
        numero = None
    if numero is None or not numero.is_integer() or numero <= 0:
        raise ValueError("item %s com CATMAT inválido (%s): não dá para cotar"
                         % (item.get("num"), bruto))
    return int(numero)


def corpo_do_item(item):
    """
    NovoItemCotacaoCommand a partir de uma linha do MCP.

    A descrição é a do usuário (DESCRIÇÃO (TR)) e só ela. A do pedido é rastro
    da requisição — texto de anúncio de loja, que ninguém aprovou — e não serve
    de reserva: sem DESCRIÇÃO (TR) o item para aqui, nomeado, em vez de levar
    para um registro oficial um texto que o usuário nunca leu. O MCP aprovado
    não chega nesse estado (a validação reprova e a assinatura protege a
    coluna), mas esta função é pública e é o último ponto antes do POST.

    A quantidade e a unidade são as otimizadas quando existem — o item foi
    convertido para embalagem e a cotação tem que refletir isso. Faltando as
    duas unidades vale "UN", e isso não é inventar dado como seria inventar
    quantidade: `validar_mcp` trata unidade ausente como AVISO, não como ERRO,
    então um MCP legitimamente aprovado chega aqui sem ela, e recusá-lo no
    último passo antes do POST reprovaria o que o usuário aprovou de propósito.
    "UN" é a leitura convencional de uma contagem nua e não muda o quanto se
    compra; quantidade ausente muda, e por isso aquela para o item.

    O par otimizado é indivisível: QTD OTIM. preenchida com UN OTIM. vazia para
    o item em `_unidade_a_cotar`, porque a quantidade otimizada é contada na
    embalagem e sem ela a cotação sairia com a quantidade certa na unidade
    errada.

    A quantidade é resolvida antes da unidade: coluna otimizada inválida ou
    negativa é o erro mais específico dos dois, e é ele que o usuário precisa
    ler.
    """
    descricao = _descricao_do_tr(item)
    quantidade = _quantidade_a_cotar(item)
    unidade = _unidade_a_cotar(item)
    return {
        "codigo": _catmat_inteiro(item),
        "descricao": _corta(descricao, MAX_DESCRICAO),
        "tipo": TIPO_MATERIAL,
        "quantidade": quantidade,
        "siglaUnidadeFornecimento": _corta(unidade, MAX_SIGLA_UN),
        "nomeUnidadeFornecimento": _corta(unidade, MAX_NOME_UN),
    }


def corpos_dos_itens(itens):
    """
    A lista inteira do MCP, na ordem do número do item — o POST recebe um
    array. Item que não monta derruba a lista toda antes de qualquer escrita:
    meia cotação é pior que nenhuma.

    Cada corpo passa pelo contrato aqui, e não no POST: aqui ainda se sabe de
    qual item veio a reclamação, enquanto lá só há um array e o mapeamento de
    volta para a linha do MCP se perde. Hoje `_corta` já limita todo campo de
    texto que o schema limita, então esta conferência não deveria reprovar
    nada — ela existe para o dia em que alguém acrescentar um campo sem corte,
    mudar um limite ou trocar o contrato versionado: não é peso morto, é o que
    transforma "conferido nos testes" em conferido antes de sair.
    """
    corpos = []
    for item in sorted(itens, key=lambda i: i["num"]):
        corpo = corpo_do_item(item)
        problemas = cs.conferir_corpo("NovoItemCotacaoCommand", corpo)
        if problemas:
            raise ValueError("item %s reprovado pelo contrato: %s"
                             % (item.get("num"), "; ".join(problemas)))
        corpos.append(corpo)
    return corpos


# ------------------------------------------------------------- fonte manual

MAX_NOME_FONTE = 150
MAX_MARCA = 80
MAX_REFERENCIA = 500


def _preco_web_do_item(item):
    """
    O preço de loja do MCP como número positivo.

    Ausente, não numérico, zero ou negativo param o item nomeando-o. O contrato
    aceita 0 e -1,5 calado, e esse preço não ficaria só na fonte: entra na
    composição, puxa a mediana e a mediana volta para o MCP aprovado. O
    ValueError nu do float() não diria qual linha da planilha consertar.
    """
    bruto = item.get("preco_web")
    if bruto is None or str(bruto).strip() == "":
        raise ValueError("item %s sem preço de loja: não há fonte manual a lançar"
                         % item.get("num"))
    try:
        preco = float(bruto)
    except (TypeError, ValueError):
        raise ValueError("item %s com preço de loja inválido (%r): não dá para "
                         "lançar a fonte" % (item.get("num"), bruto))
    if preco <= 0:
        raise ValueError("item %s com preço de loja %r: valor não positivo não é "
                         "cotação" % (item.get("num"), bruto))
    return preco


FORMATOS_DE_DATA = ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d/%m/%y")


def _data_iso(bruta, num=None):
    """
    A data da coleta no formato que o backend aceita: ISO **com hora**.

    Descoberto na primeira execução real (2026-09-21): `21/09/2026` e
    `2026-09-21` são recusados com HTTP 400 seco — erro de desserialização, sem
    a chave `mensagem` que as regras de negócio trazem, então não há o que ler
    na resposta. Só `2026-09-21T00:00:00` passa.

    A hora é zero de propósito: o MCP registra o dia da coleta, não a hora, e
    inventar um horário seria precisão que o dado não tem.
    """
    if isinstance(bruta, datetime.datetime):
        return bruta.replace(microsecond=0).isoformat()
    if isinstance(bruta, datetime.date):
        return datetime.datetime.combine(bruta, datetime.time()).isoformat()
    texto = str(bruta or "").strip()
    if not texto:
        raise ValueError("item %s sem data de coleta do preço" % num)
    if "T" in texto:                      # já veio ISO com hora
        return texto
    for formato in FORMATOS_DE_DATA:
        try:
            return datetime.datetime.strptime(texto, formato).isoformat()
        except ValueError:
            continue
    raise ValueError("item %s com data de coleta em formato que não reconheço "
                     "(%r): use dd/mm/aaaa na coluna DATA WEB" % (num, texto))


def corpo_da_fonte_manual(item, hoje=None):
    """
    NovaCotacaoManualCommand com o preço de internet do MCP.

    Entra como fonte 'S' — Sítios Eletrônicos Especializados, IN SEGES/ME
    65/2021 art. 5º III — com o link da loja em 'referencia'. O inciso é como o
    sistema registra de onde veio o preço, e a referência é o que deixa um
    auditor conferi-lo: juntos, são o que faz o MCP e a cotação contarem a mesma
    história. 'C' não serve de substituto: é a compra homologada que o próprio
    Compras.gov insere.

    O preço lançado é o PREÇO WEB, nunca o preço-alvo: o alvo é o preço web mais
    o overprice e vira o teto dos documentos do processo; lançá-lo como cotação
    de mercado seria inventar preço.

    `hoje` é a data da execução, usada só quando o MCP não trouxe a data da
    coleta. A do MCP tem precedência: foi o dia em que aquele preço existiu, e
    datar a fonte de hoje diria à pesquisa que a coleta é mais recente do que é.
    """
    preco = _preco_web_do_item(item)
    if not (item.get("link") or "").strip():
        raise ValueError("item %s sem link da loja: fonte sem referência não se "
                         "sustenta e o contrato a exige" % item.get("num"))
    data = item.get("data_web")
    data = data.strip() if isinstance(data, str) else data
    return {
        "nome": _corta(_descricao_do_tr(item), MAX_NOME_FONTE),
        "marca": _corta(item.get("loja"), MAX_MARCA),
        "quantidade": _quantidade_a_cotar(item),
        "precoUnitario": preco,
        "dataCotacao": _data_iso(data or hoje or
                                 datetime.date.today().strftime("%d/%m/%Y"),
                                 item.get("num")),
        "referencia": _corta(item.get("link").strip(), MAX_REFERENCIA),
        "fonte": cs.FONTE_INTERNET,
    }


# ---------------------------------------------------------------- composição

PISO_PREFERIDO = 3      # abaixo disso a mediana fica frágil se o processo for questionado
PISO_MINIMO = 2         # o usuário admite 2 quando é o único jeito de alcançar o alvo
TOLERANCIA_ALVO = 0.10  # 10%: dentro disso a mediana já serve, e não se corta mais


def _mediana(selecionadas):
    return statistics.median([f["preco"] for f in selecionadas])


def _distancia(selecionadas, alvo):
    return abs(_mediana(selecionadas) - alvo)


def _no_alvo(selecionadas, alvo, tolerancia=TOLERANCIA_ALVO):
    # alvo positivo é pré-condição de escolher_composicao, o único caminho até aqui
    return _distancia(selecionadas, alvo) <= alvo * tolerancia


def _cortar_ate(selecionadas, alvo, piso):
    """
    Tira pelos extremos enquanto a mediana estiver fora da tolerância do alvo,
    o corte aproximar e houver folga acima do piso. Devolve a nova seleção
    (ordenada por preço).

    A tolerância governa todo corte, não só o último degrau: mediana que já
    serve não compra fonte nenhuma. Sete cotações honestas em torno do alvo,
    com a mediana a 1% dele, ficam as sete — descartar duas para zerar esse 1%
    é gastar a sustentação da pesquisa sem levar nada em troca.

    Olha um corte à frente, e só um. Quando as duas observações centrais de uma
    seleção par são iguais, nenhum dos dois cortes move a mediana, os dois
    empatam com a distância atual e o laço para — mesmo que dois cortes do mesmo
    lado fossem aproximar bastante. A parada é deliberada: errar aqui é ficar
    com fontes demais, não com fontes de menos, e o afastamento que sobra
    aparece no `delta_pct` para quem revisa. Não é defeito a consertar.
    """
    atual = list(selecionadas)
    while len(atual) > piso and not _no_alvo(atual, alvo):
        antes = _distancia(atual, alvo)
        candidatas = [atual[1:], atual[:-1]]          # tira o menor / tira o maior
        melhor = min(candidatas, key=lambda s: _distancia(s, alvo))
        if _distancia(melhor, alvo) >= antes:
            break
        atual = melhor
    return atual


def escolher_composicao(fontes, alvo, piso=PISO_PREFERIDO, minimo=PISO_MINIMO):
    """
    Quais fontes ficam na composição da mediana.

    Mantém o máximo e vai tirando pelos extremos até a mediana chegar perto do
    alvo. Para no piso preferido.

    Descer ao mínimo é exceção, não continuação do mesmo movimento: só acontece
    quando a composição no piso preferido ficou FORA da tolerância do alvo e a
    composição reduzida entra DENTRO dela. Não basta aproximar: a fonte cortada
    tem que comprar o alvo, não centímetros de caminho até ele. Largar uma fonte
    para levar a mediana de 4,00 a 4,50 contra um alvo de 100,00 é sacrifício
    sem contrapartida — quando nem duas fontes alcançam o alvo, o certo é manter
    tudo e deixar o `delta_pct` grande à vista: o item precisa de gente, não de
    composição mais magra.

    A ordenação por preço não é apresentação: `atual[1:]` e `atual[:-1]` só são
    "os extremos" numa lista ordenada, e `fontes_do_item` devolve o que o
    sistema do governo escolheu devolver. Ordenar é o que torna verdadeiro todo
    o resto do procedimento. `dentro` e `fora` saem na mesma ordem de preço.

    Alvo tem que ser positivo. Preço-alvo nulo ou negativo é coluna não
    preenchida ou dado corrompido, nunca um preço: sem ele não há critério de
    corte, e seguir em frente produziria um `delta_pct` de fantasia.

    fontes: [{"id": int, "preco": float}]
    Devolve {"dentro": [id], "fora": [id], "mediana": float, "delta_pct": float,
             "aviso": str|None} ou None.
    """
    if not fontes or alvo is None or alvo <= 0:
        return None
    ordenadas = sorted(fontes, key=lambda f: f["preco"])
    dentro = _cortar_ate(ordenadas, alvo, piso)
    aviso = None
    if piso > minimo and len(dentro) == piso and not _no_alvo(dentro, alvo):
        tentativa = _cortar_ate(dentro, alvo, minimo)
        # entrar na tolerância já implica aproximar: `dentro` está fora dela
        if _no_alvo(tentativa, alvo):
            dentro = tentativa
            aviso = ("composição com %d fontes: com %d a mediana não chegava ao "
                     "preço-alvo" % (len(tentativa), piso))
    ids_dentro = [f["id"] for f in dentro]
    med = _mediana(dentro)
    return {"dentro": ids_dentro,
            "fora": [f["id"] for f in ordenadas if f["id"] not in set(ids_dentro)],
            "mediana": round(med, 4),
            "delta_pct": round((med / alvo - 1) * 100, 1),
            "aviso": aviso}


# ---------------------------------------------------------------- ida

TAMANHO_PAGINA = 100
LIMITE_PAGINAS = 500   # trava de laço: cotação nenhuma tem 50 mil itens


class ErroDoCompras(Exception):
    """O backend do Compras.gov recusou uma escrita."""


def _ok(resposta):
    return 200 <= resposta["status"] < 300


def _recusou(resposta):
    """
    O servidor respondeu e disse não (4xx): nada entrou, e reenviar é seguro.

    Não é o mesmo que 5xx ou status 0 (falha de transporte), onde a escrita
    pode ter sido gravada antes de a resposta se perder.
    """
    return 400 <= resposta["status"] < 500


def _motivo_do_backend(corpo):
    """
    O que o Compras.gov disse, quando disse alguma coisa.

    Regra de negócio recusada vem em `mensagem` ("Um período precisa ser
    especificado para a execução da pesquisa"); erro de desserialização vem no
    formato do Spring, com `error` e sem explicação. Os dois valem repetir: sem
    eles, um 400 obriga a reproduzir a chamada à mão para descobrir o motivo —
    e cada tentativa custa uma janela de 600 s.
    """
    if isinstance(corpo, dict):
        for chave in ("mensagem", "message", "error"):
            texto = corpo.get(chave)
            if texto:
                return str(texto)
        formulario = corpo.get("erros") or corpo.get("errors")
        if isinstance(formulario, list) and formulario:
            return "; ".join(
                str(e.get("mensagem") or e.get("message") or e)
                for e in formulario[:5])
    elif isinstance(corpo, str) and corpo.strip():
        return corpo.strip()[:300]
    return ""


def _falhou(rotulo, resposta):
    partes = [p for p in (resposta.get("erro"),
                          _motivo_do_backend(resposta.get("corpo"))) if p]
    return ErroDoCompras("%s: HTTP %s%s" % (rotulo, resposta["status"],
                                            " — " + " | ".join(partes) if partes else ""))


def _id_da_resposta(corpo, chave):
    """O backend às vezes devolve o objeto, às vezes só o id."""
    if isinstance(corpo, dict):
        return corpo.get(chave) or corpo.get("id")
    if isinstance(corpo, int):
        return corpo
    return None


def _gravar_basicas(sessao, razao, id_cotacao, processo):
    """
    Título e NUP da cotação, com marca própria no razão.

    A marca é separada do id de propósito: o id é gravado assim que a cotação
    nasce, e sem a marca uma retomada depois de o PUT falhar veria o id, daria
    o serviço por feito e deixaria para sempre no registro do governo um
    rascunho sem título e sem o NUP que o liga ao processo.
    """
    basicas = {"titulo": _corta("Pesquisa de preços - %s"
                                % (processo.get("objeto") or "processo"), 100),
               "observacao": _corta("NUP %s" % (processo.get("nup") or "-"), 500)}
    r = sessao.put("/v1/cotacoes/%s/informacoes-basicas" % id_cotacao, basicas)
    if not _ok(r):
        raise _falhou("gravar informações básicas", r)
    razao.dados["basicas_gravadas"] = True
    razao.salvar()


def criar_cotacao(sessao, razao, processo):
    """
    Cria a cotação e grava o título e o NUP. Idempotente pelo razão: com id
    já gravado, não abre uma segunda cotação vazia no sistema do governo.

    O id vai para o disco antes do PUT das informações básicas, e não depois:
    entre o POST e o salvamento existe uma janela em que uma queda perderia o
    número de uma cotação que já existe na conta do usuário, e o --continuar
    abriria outra.
    """
    id_cotacao = razao.dados.get("id_cotacao")
    if not id_cotacao:
        r = sessao.post("/v1/cotacoes", None)
        if not _ok(r):
            raise _falhou("criar cotação", r)
        id_cotacao = _id_da_resposta(r["corpo"], "idCotacao")
        if not id_cotacao:
            raise ErroDoCompras("cotação criada sem id na resposta: %r" % (r["corpo"],))
        razao.dados["id_cotacao"] = id_cotacao
        razao.salvar()
    if not razao.dados.get("basicas_gravadas"):
        _gravar_basicas(sessao, razao, id_cotacao, processo)
    return id_cotacao


# ------------------------------------------------- leitura de volta dos itens

def itens_lancados(sessao, id_cotacao, tamanho=TAMANHO_PAGINA):
    """
    Todos os itens que a cotação tem agora, seguindo a paginação até o fim.

    `POST /v1/itens-cotacao/cotacao/{id}` devolve `PesquisaComprasRepresentation`
    — só uma mensagem, sem id nenhum. Os ids dos itens só existem aqui, na
    leitura de volta, e é por isso que esta função é parte do caminho de
    escrita e não uma conveniência de consulta.

    A resposta é página do Spring: reconciliar contra a página 0 de uma cotação
    de três páginas faria os itens das outras duas parecerem não ter entrado, e
    o ciclo os reenviaria. O laço vai até `totalElements`/`totalPages` e confere
    a contagem no fim — ler menos do que o servidor diz existir é erro, não
    resultado parcial.
    """
    coletados = []
    pagina = 0
    total = None
    while True:
        r = sessao.itens_da_cotacao(id_cotacao, pagina, tamanho)
        if not _ok(r):
            raise _falhou("ler os itens da cotação %s" % id_cotacao, r)
        corpo = r["corpo"] if isinstance(r["corpo"], dict) else {}
        conteudo = corpo.get("content")
        conteudo = conteudo if isinstance(conteudo, list) else []
        coletados.extend(conteudo)
        if isinstance(corpo.get("totalElements"), int):
            total = corpo["totalElements"]
        paginas = corpo.get("totalPages")
        pagina += 1
        if not conteudo:
            break
        if total is not None:
            if len(coletados) >= total:
                break
        elif isinstance(paginas, int):
            if pagina >= paginas:
                break
        elif len(conteudo) < tamanho:
            break
        if pagina >= LIMITE_PAGINAS:
            raise ErroDoCompras(
                "a leitura dos itens da cotação %s passou de %d páginas: o "
                "servidor não está sinalizando o fim da lista"
                % (id_cotacao, LIMITE_PAGINAS))
    if total is not None and len(coletados) != total:
        raise ErroDoCompras(
            "a cotação %s diz ter %s itens e a leitura trouxe %d: sem a lista "
            "inteira não dá para saber o que entrou"
            % (id_cotacao, total, len(coletados)))
    return coletados


def _chave(descricao, codigo, quantidade):
    """
    Chave de reconciliação: descrição, CATMAT e quantidade, do jeito que foram
    enviados.

    Compara-se contra o corpo montado por `corpos_dos_itens`, e não contra a
    linha do MCP: quem foi para o sistema foi o corpo, já cortado no limite do
    contrato, e é ele que tem que reaparecer na leitura de volta.
    """
    texto = descricao.strip() if isinstance(descricao, str) else descricao
    return (texto, codigo, quantidade)


def _chave_enviada(corpo):
    return _chave(corpo.get("descricao"), corpo.get("codigo"), corpo.get("quantidade"))


def _chave_devolvida(item):
    return _chave(item.get("descricao"), item.get("codigo"), item.get("quantidade"))


def conciliar_itens(numeros, corpos, devolvidos):
    """
    Casa os itens enviados com os que a cotação passou a ter.

    Devolve `({num: id_item}, [problema])` e não levanta: a retomada precisa
    distinguir "não entrou nada" (reenviar é seguro) de "entrou e não bate"
    (ninguém reenvia).

    Duas linhas do MCP podem ter a mesma descrição — `validar_mcp` não proíbe,
    e o mesmo material em duas embalagens é pedido legítimo. Por isso a chave
    agrupa em vez de exigir unicidade: com N enviados e N devolvidos na mesma
    chave, casa-se pela ordem dentro do grupo, e qualquer permutação aí dá o
    mesmo resultado porque os corpos são idênticos. Com contagens diferentes
    ninguém adivinha qual é qual: o grupo inteiro vira problema, nomeando os
    itens. Errar aqui é pôr a mediana de um item na linha de outro no MCP
    aprovado — o mesmo estrago que a contagem cega faria.
    """
    enviados = {}
    for num, corpo in zip(numeros, corpos):
        enviados.setdefault(_chave_enviada(corpo), []).append(num)
    achados = {}
    for item in devolvidos:
        achados.setdefault(_chave_devolvida(item), []).append(item)
    pares, problemas = {}, []
    for chave, nums in sorted(enviados.items(), key=lambda par: par[1][0]):
        lote = achados.get(chave, [])
        if len(lote) != len(nums):
            problemas.append(
                "item(ns) %s: %d enviado(s) com descrição %r, CATMAT %r e "
                "quantidade %r, e a cotação tem %d assim"
                % (", ".join(str(n) for n in nums), len(nums),
                   chave[0], chave[1], chave[2], len(lote)))
            continue
        for num, item in zip(nums, lote):
            id_item = _id_da_resposta(item, "idItemCotacao")
            if not id_item:
                problemas.append("item %s: a cotação devolveu esse item sem "
                                 "idItemCotacao" % num)
                continue
            pares[num] = id_item
    return pares, problemas


# ------------------------------------------------------- lançamento dos itens

def _limpar_marca(razao):
    razao.dados["envio_em_curso"] = []
    razao.dados["ids_previos"] = []
    razao.salvar()


def _nao_bateu(razao, numeros, problemas):
    return ErroDoCompras(
        "a cotação %s não bate com os itens %s que este ciclo enviou: %s. O "
        "POST não devolve id nenhum — eles vêm da leitura de volta —, então "
        "sem reconciliar não dá para saber qual id é de qual item, e reenviar "
        "duplicaria a lista no registro do governo. Abra a cotação no "
        "Compras.gov, apague os itens que entraram e recomece a cotação"
        % (razao.dados.get("id_cotacao"), ", ".join(str(n) for n in numeros),
           "; ".join(problemas) or "a leitura de volta não trouxe todos"))


def _itens_novos(sessao, razao, id_cotacao):
    """
    O que há na cotação e não estava antes do envio.

    A cotação pode não estar vazia quando o ciclo começa: hoje o usuário as
    monta à mão. Item que já estava lá não é deste ciclo, e reclamá-lo poria no
    MCP a mediana de um item que ninguém pediu — pior ainda quando o item
    alheio tem descrição, CATMAT e quantidade iguais aos de uma linha nossa,
    caso em que a chave sozinha não os distingue. Por isso se lê a cotação
    ANTES do POST também, e os ids vistos ali ficam no razão: o custo é uma
    chamada a mais por lançamento, uma vez por execução e não por item.
    """
    previos = set(razao.dados.get("ids_previos") or ())
    return [i for i in itens_lancados(sessao, id_cotacao)
            if _id_da_resposta(i, "idItemCotacao") not in previos]


def _recuperar_envio(sessao, razao, itens, em_curso):
    """
    Retomada com marca de envio: quem diz se os itens entraram é a cotação.

    A marca é gravada antes do POST justamente para esta pergunta sobreviver à
    queda. Com ela, a leitura de volta responde: os itens estão lá — casa os
    ids e segue; não está nada lá — o POST não chegou a entrar, a marca cai e
    o envio recomeça. Só o caso ambíguo (a leitura falha, ou traz parte da
    lista, ou traz coisa que não reconcilia) para o ciclo, porque aí reenviar
    pode duplicar a lista inteira numa cotação oficial.
    """
    por_num = {i["num"]: i for i in itens}
    ausentes = [n for n in em_curso if n not in por_num]
    if ausentes:
        raise ErroDoCompras(
            "o razão diz que os itens %s foram enviados à cotação %s, e eles "
            "não estão mais no MCP: não dá para reconciliar o que não se sabe "
            "o que era" % (", ".join(str(n) for n in ausentes),
                           razao.dados.get("id_cotacao")))
    numeros = sorted(em_curso)
    corpos = corpos_dos_itens([por_num[n] for n in numeros])
    novos = _itens_novos(sessao, razao, razao.dados["id_cotacao"])
    if not novos:
        # o POST não chegou a entrar: reenviar é seguro, e é o que se espera
        _limpar_marca(razao)
        return
    pares, problemas = conciliar_itens(numeros, corpos, novos)
    if problemas or len(pares) != len(numeros):
        raise _nao_bateu(razao, numeros, problemas)
    for num, id_item in pares.items():
        razao.marcar(num, id_item=id_item, etapa="itens")
    _limpar_marca(razao)


def lancar_itens(sessao, razao, itens):
    """
    Manda a lista inteira do MCP numa chamada e descobre os ids relendo a
    cotação. Idempotente: item que já tem id no razão não é relançado.

    `POST /v1/itens-cotacao/cotacao/{id}` responde só
    `{"mensagemPesquisaCompras": ...}` — nenhum id, nenhuma ordem. Os ids vêm
    de `GET /v1/itens-cotacao/cotacao/{id}`, e casam com o que foi enviado pela
    tripla (descrição, CATMAT, quantidade), que é exatamente o que se mandou.
    Casar errado aqui poria o CATMAT, as fontes e a mediana de um item na linha
    de outro do MCP aprovado, então o que não reconcilia para o ciclo.

    Os números enviados e os ids que a cotação já tinha vão para o razão ANTES
    do POST. Isso é o que faz a retomada conseguir responder se o envio entrou,
    em vez de só se recusar a repeti-lo.

    O corpo de cada item já foi conferido contra o contrato em
    `corpos_dos_itens`, que nomeia o item de onde veio cada reclamação — aqui
    só existe o array, e conferir de novo daria um erro que ninguém sabe onde
    consertar.
    """
    em_curso = razao.dados.get("envio_em_curso")
    if em_curso:
        _recuperar_envio(sessao, razao, itens, em_curso)
    pendentes = [i for i in sorted(itens, key=lambda i: i["num"])
                 if not razao.item(i["num"])["id_item"]]
    if not pendentes:
        return
    numeros = [i["num"] for i in pendentes]
    corpos = corpos_dos_itens(pendentes)
    id_cotacao = razao.dados["id_cotacao"]
    razao.dados["ids_previos"] = [_id_da_resposta(i, "idItemCotacao")
                                  for i in itens_lancados(sessao, id_cotacao)]
    razao.dados["envio_em_curso"] = numeros
    razao.salvar()
    r = sessao.post("/v1/itens-cotacao/cotacao/%s" % id_cotacao, corpos)
    if not _ok(r):
        if _recusou(r):
            _limpar_marca(razao)
        raise _falhou("lançar itens", r)
    pares, problemas = conciliar_itens(numeros, corpos,
                                       _itens_novos(sessao, razao, id_cotacao))
    if problemas or len(pares) != len(numeros):
        raise _nao_bateu(razao, numeros, problemas)
    for num, id_item in pares.items():
        razao.marcar(num, id_item=id_item, etapa="itens")
    _limpar_marca(razao)


# ---------------------------------------------------------------- item a item

MARGEM_FAIXA = 3.0   # mesma faixa de precos_abertos.compor_mediana
MAX_CANDIDATOS = 4


def _codigo_sugerido(candidato):
    """
    O código dentro de um candidato do sugeridor.

    `precos_abertos.sugerir_catmat` devolve [{'catmat', 'descricao', 'pdm', ...}]
    — é 'catmat' que traz o código. 'codigo' fica aceito porque é o nome que o
    contrato da cotação usa para o mesmo número, e um sugeridor injetado pode
    falar essa língua. Lendo a chave errada o candidato viraria a string 'None',
    o backend recusaria todos e o item sairia sem CATMAT sem explicação.
    """
    if isinstance(candidato, dict):
        bruto = candidato.get("catmat") or candidato.get("codigo")
    else:
        bruto = candidato
    return "" if bruto is None else str(bruto).strip()


def candidatos_catmat(item, sugerir=None):
    """
    CATMAT a testar, em ordem: o que o usuário já pôs no MCP primeiro, depois
    os sugeridos pela descrição. Sem repetição e no máximo MAX_CANDIDATOS — o
    token dura 10 min e cada candidato custa três chamadas.
    """
    sugerir = sugerir or pa.sugerir_catmat
    ordem = []
    if str(item.get("catmat") or "").strip():
        ordem.append(str(item["catmat"]).strip())
    for candidato in (sugerir(item.get("desc_tr") or item.get("desc_pedido") or "")
                      or []):
        codigo = _codigo_sugerido(candidato)
        if codigo and codigo not in ordem:
            ordem.append(codigo)
    return ordem[:MAX_CANDIDATOS]


def candidato_serve(fontes, alvo, margem=MARGEM_FAIXA):
    """
    O candidato presta se pelo menos um preço cai na faixa do alvo. Fora da
    faixa é outro item: aceitar isso "acerta" o alvo com preço que não
    representa o que se compra, e essa mediana volta para o MCP aprovado como
    preço de referência do processo.

    Alvo ausente ou não positivo não é critério nenhum: sem ele todo candidato
    passaria, que é o contrário do que esta função existe para fazer. É a mesma
    pré-condição de `escolher_composicao`.
    """
    if not fontes or alvo is None or alvo <= 0:
        return False
    return any(alvo / margem <= f["preco"] <= alvo * margem for f in fontes)


def _fontes_normalizadas(linhas):
    """
    [{'id', 'preco', 'compoe'}] a partir das linhas de fonte do item.

    'compoe' é o estado atual do checkbox "Compor": com ele, `aplicar_composicao`
    só chama o backend para o que precisa mudar. Campo ausente ou nulo vale
    True, que é como a fonte recém-buscada entra na tela — assumir o contrário
    faria o ciclo religar uma a uma fontes que já estavam ligadas.
    """
    saida = []
    for linha in linhas:
        preco = linha.get("precoUnitario")
        id_fonte = linha.get("idItemCotacaoFonte")
        if preco is None or id_fonte is None:
            continue
        compoe = linha.get("compoeConsolidacao")
        saida.append({"id": id_fonte, "preco": float(preco),
                      "compoe": True if compoe is None else bool(compoe)})
    return saida


def fontes_do_item(sessao, id_item, tamanho=TAMANHO_PAGINA):
    """
    Todas as fontes do item, seguindo a paginação até o fim.

    `GET /v1/itens-cotacao-fonte/item-cotacao/{id}` devolve
    `PageItemCotacaoFonteRepresentation` — página do Spring, não array nu. Parar
    na página 0 comporia a mediana sobre parte dos preços do item, e é essa
    mediana que vira preço de referência no MCP aprovado e nos documentos do
    processo: o mesmo erro que `itens_lancados` evita do outro lado do ciclo.

    A chamada é montada aqui, e não por `Sessao.fontes_do_item`, porque aquele
    atalho não passa page/size. Ler menos do que o servidor diz existir é erro,
    não resultado parcial.
    """
    coletadas = []
    pagina = 0
    total = None
    while True:
        r = sessao.get("/v1/itens-cotacao-fonte/item-cotacao/%s" % id_item,
                       {"page": pagina, "size": tamanho})
        if not _ok(r):
            raise _falhou("ler as fontes do item %s" % id_item, r)
        corpo = r["corpo"] if isinstance(r["corpo"], dict) else {}
        conteudo = corpo.get("content")
        conteudo = conteudo if isinstance(conteudo, list) else []
        coletadas.extend(conteudo)
        if isinstance(corpo.get("totalElements"), int):
            total = corpo["totalElements"]
        paginas = corpo.get("totalPages")
        pagina += 1
        if not conteudo:
            break
        if total is not None:
            if len(coletadas) >= total:
                break
        elif isinstance(paginas, int):
            if pagina >= paginas:
                break
        elif len(conteudo) < tamanho:
            break
        if pagina >= LIMITE_PAGINAS:
            raise ErroDoCompras(
                "a leitura das fontes do item %s passou de %d páginas: o "
                "servidor não está sinalizando o fim da lista"
                % (id_item, LIMITE_PAGINAS))
    if total is not None and len(coletadas) != total:
        raise ErroDoCompras(
            "o item %s diz ter %s fontes e a leitura trouxe %d: compor a "
            "mediana sobre meia lista é fabricar o preço de referência"
            % (id_item, total, len(coletadas)))
    return _fontes_normalizadas(coletadas)


def _trocar_catmat(sessao, id_item, catmat):
    """
    Põe o CATMAT candidato no próprio item; True quando o código passou.

    Trocar o código é uma chamada, então não se cria nem se exclui item para
    testar um candidato — o item só fica com o CATMAT que ficou.

    404 é o backend dizendo que aquele código não serve para este item: o
    candidato cai e o próximo é tentado. Qualquer outra recusa — 401 do token
    vencido, 400, 5xx, queda de transporte — para o ciclo. Tratá-las como
    "candidato ruim" faria percorrer todos os candidatos calado e gravar no
    razão que nenhum CATMAT serve: conclusão falsa que vai para o MCP aprovado
    como célula vazia e que o --continuar nem tentaria de novo.

    O corpo é um array vazio de `BuscaItemCatalogoUnidadeCommand`. O contrato
    exige corpo nesta rota (`required: true`) e o array vazio é o corpo válido
    que não restringe unidade nenhuma; `srp_main.py` a chama sem corpo e só
    registra aviso quando ela reclama, `fase1_carpintaria_precos.py` manda o
    próprio item relido. Se o backend recusar o array vazio, a recusa para o
    ciclo em vez de virar "nenhum CATMAT serve" — é o primeiro uso real que
    resolve a divergência, e ele tem que ser barulhento.
    """
    r = sessao.put("/v1/itens-cotacao/%s/%s/%s" % (id_item, catmat, TIPO_MATERIAL),
                   [])
    if not _ok(r):
        if r["status"] == 404:
            return False
        raise _falhou("aplicar o CATMAT %s ao item %s" % (catmat, id_item), r)
    # Verificado em 2026-10-15 (cotação 1489284): esta rota é, no frontend,
    # `buscarUnidadeFornecimentoCatalogoComQuantidade` — CONSULTA as unidades do
    # catálogo e responde 200 SEM gravar código nenhum no item. O CATMAT do item
    # é o da criação (POST com `codigo`). Confiar no 200 mandou 33 itens sem
    # código para a busca de compras, que sem código devolve a mesma lista
    # genérica para todos (mediana 57,00 repetida em CATMATs diferentes). Quem
    # diz qual código o item tem é a releitura do item.
    lido = sessao.get("/v1/itens-cotacao/%s" % id_item)
    if not _ok(lido):
        raise _falhou("reler o item %s depois de aplicar o CATMAT %s"
                      % (id_item, catmat), lido)
    codigo = (lido.get("corpo") or {}).get("codigo")
    if codigo in (None, ""):
        raise ErroDoCompras(
            "o item %s está SEM CATMAT no Compras.gov: o código só entra na criação "
            "do item, e a busca de compras sem código devolve uma lista genérica que "
            "não representa o item. Preencha a coluna CATMAT do MCP antes de criar a "
            "cotação" % id_item)
    return str(codigo).strip() == str(catmat).strip()


def _tirar_da_composicao(sessao, fontes):
    """
    Desliga o que sobrou de candidato anterior.

    Ninguém confirmou ainda se trocar o CATMAT apaga as fontes já buscadas. Se
    não apagar, os preços do candidato recusado continuariam compondo a mediana
    oficial do item — preços de outro artigo, que é o que a recusa existe para
    impedir. Se apagar, não sobra nada e nenhuma chamada é feita.

    É o toggle "Compor", reversível e sem justificativa; não a exclusão lógica.

    404 é "essa fonte não está mais lá", e segue-se em frente — como em
    `_trocar_catmat`, onde o mesmo status é recusa do candidato e não do ciclo.
    Os ids desta lista foram lidos ANTES da busca do candidato aceito; se a
    troca de CATMAT (ou a própria busca) refizer a lista de fontes do item, eles
    já não existem e o PUT responde 404. Tratá-lo como erro deixava o item em
    laço permanente: a etapa não avançava, o --continuar retestava os mesmos
    candidatos na mesma ordem, tomava o mesmo 404 e gastava outra captura de
    token de 600 s — sem nunca chegar ao item seguinte. Fonte que não existe
    não compõe mediana nenhuma, que é o que esta função existe para garantir.

    Qualquer outra recusa continua parando o ciclo: 401 do token vencido, 400 e
    5xx engolidos deixariam preços de outro artigo na mediana oficial do item.
    """
    for f in fontes:
        if not f["compoe"]:
            continue
        r = sessao.compor_fonte(f["id"], False)
        if not _ok(r) and r["status"] != 404:
            raise _falhou("tirar da composição a fonte %s" % f["id"], r)
        f["compoe"] = False


# --------------------------------------------------------- filtro da busca

# IN SEGES/ME 65/2021, art. 5º, §1º: os preços da pesquisa têm que ser de
# contratações celebradas no ano anterior à data da pesquisa. Quem diz isso ao
# backend são `quantidadeTempo` + `unidadeTempo` do FiltroPesquisaComprasDTO, e
# é a mesma regra que faz o sistema marcar `compraMaisDeAno` nas fontes que
# estouram a janela: ele sabe, e só não filtra porque ninguém pediu.
JANELA_PADRAO_MESES = 12
# Teto imposto pelo próprio backend, não escolha nossa: janela maior responde
# HTTP 400 "A pesquisa deve ser aplicada nas compras concluídas até 12 meses /
# 365 dias." (observado em 2026-09-21). Coincide com a IN 65/2021, art. 5º §1º.
JANELA_MAXIMA_MESES = 12
UNIDADE_TEMPO_MES = "M"      # o enum do contrato é D|M
SCHEMA_FILTRO = "FiltroPesquisaComprasDTO"


def conferir_filtro(filtro):
    """
    O filtro do POST da busca, conferido contra o contrato. Devolve uma cópia.

    Filtro vazio é recusado: `{}` é o corpo que saía antes deste conserto, e com
    ele a mediana oficial do item — que vira preço de referência no ETP e no TR
    — se compõe de compras de qualquer idade, contra a IN SEGES/ME 65/2021,
    art. 5º, §1º. É também o que deixa sem teto a única grandeza sem teto do
    custo por item: quantas fontes a busca devolve, e com ela quantas capturas
    de token de 600 s um MCP inteiro custa.

    Campo com nome fora do schema é o pior caso e por isso a conferência é
    contra o contrato, e não contra uma lista escrita à mão: `uf` em vez de
    `siglaUF` não é erro para o backend, que ignora o que não conhece — a busca
    sai sem restrição nenhuma, os preços voltam, e quem pediu acha que
    pesquisou só a sua UF.

    A cópia é para o razão: o mesmo dicionário gravado em todos os itens faria
    uma edição em um deles reescrever o rastro de todos.
    """
    if not isinstance(filtro, dict) or not filtro:
        raise ValueError(
            "a busca de compras não sai sem filtro: sem janela de tempo a "
            "mediana oficial se compõe de compras de qualquer idade, contra a "
            "IN SEGES/ME 65/2021, art. 5º, §1º")
    problemas = cs.conferir_corpo(SCHEMA_FILTRO, filtro)
    if problemas:
        raise ValueError("filtro da busca reprovado pelo contrato: %s"
                         % "; ".join(problemas))
    return dict(filtro)


def filtro_da_busca(meses=JANELA_PADRAO_MESES, uf=None):
    """
    Monta o filtro da busca de compras: janela em meses e, se pedida, a UF.

    A janela tem padrão porque a lei tem padrão; a UF não, porque restringir a
    pesquisa a um estado é decisão do processo, não regra geral.
    """
    try:
        janela = int(meses)
    except (TypeError, ValueError):
        raise ValueError("janela da pesquisa inválida (%r): informe o número de "
                         "meses" % (meses,))
    if janela <= 0:
        raise ValueError("a janela da pesquisa tem que ser de pelo menos 1 mês "
                         "(recebi %r)" % (meses,))
    if janela > JANELA_MAXIMA_MESES:
        # O backend recusa: "A pesquisa deve ser aplicada nas compras concluídas
        # até 12 meses / 365 dias." (observado em 2026-09-21, HTTP 400). O teto
        # é o da IN 65/2021 art. 5º §1º, e recusar aqui é mais barato do que
        # gastar uma chamada do token para ouvir a mesma coisa do servidor.
        raise ValueError("a janela da pesquisa não passa de %d meses: o "
                         "Compras.gov recusa período maior (IN SEGES/ME 65/2021, "
                         "art. 5º, §1º). Recebi %r"
                         % (JANELA_MAXIMA_MESES, meses))
    filtro = {"quantidadeTempo": janela, "unidadeTempo": UNIDADE_TEMPO_MES}
    sigla = str(uf or "").strip().upper()
    if sigla:
        filtro["siglaUF"] = sigla
    return conferir_filtro(filtro)


def texto_do_filtro(filtro):
    """O filtro como se lê na tela: '12 meses, UF RJ'."""
    if not isinstance(filtro, dict) or not filtro:
        return "sem filtro"
    conhecidos = ("quantidadeTempo", "unidadeTempo", "siglaUF")
    partes = []
    if filtro.get("quantidadeTempo") and filtro.get("unidadeTempo"):
        unidade = {"M": "meses", "D": "dias"}.get(filtro["unidadeTempo"],
                                                  filtro["unidadeTempo"])
        partes.append("%s %s" % (filtro["quantidadeTempo"], unidade))
    if filtro.get("siglaUF"):
        partes.append("UF %s" % filtro["siglaUF"])
    partes.extend("%s=%r" % (c, filtro[c]) for c in sorted(filtro)
                  if c not in conhecidos)
    return ", ".join(partes) or "sem filtro"


def buscar_fontes_do_item(sessao, razao, item, filtro, sugerir=None):
    """
    Testa os candidatos de CATMAT no próprio item e devolve as fontes do
    primeiro que traz preço na faixa do alvo. Nenhum servindo, devolve [] e o
    item fica sem CATMAT no razão, para que uma pessoa o resolva.

    A conta é sempre das fontes que AQUELE candidato trouxe: o que já estava na
    lista antes dele fica de fora do julgamento e sai da composição. Assim a
    mediana não se forma sobre uma pilha acumulada entre candidatos, apague a
    troca de código as fontes anteriores ou não.

    O razão guarda dois códigos: `catmat`, o aceito (None quando nenhum serviu),
    e `catmat_no_sistema`, o que de fato ficou no item lá. Eles divergem quando
    nada serviu — o item continua com o último código que o backend aceitou, e
    quem revisar o rascunho precisa saber disso.

    Item sem preço-alvo não tem critério de faixa: nenhum candidato passa, e ele
    cai na mesma trilha do item que precisa de gente.

    O filtro é conferido aqui, e não só em `rodar_ciclo`: esta função é pública
    e é o último ponto antes do POST da busca. O filtro usado vai para o razão
    junto com o primeiro candidato testado, ANTES do POST — sob a IN 65/2021 ele
    é parte do rastro da pesquisa, e um ciclo que caia no meio tem que deixar no
    disco de que janela vieram os preços que já entraram.
    """
    filtro = conferir_filtro(filtro)
    num = item["num"]
    id_item = razao.item(num)["id_item"]
    if not id_item:
        raise ErroDoCompras(
            "o item %s não tem idItemCotacao no razão: a troca de CATMAT iria "
            "para /v1/itens-cotacao/None e a busca não teria onde entrar" % num)
    vistas = {}
    if razao.item(num)["candidatos_testados"]:
        # execução anterior parou no meio da busca deste item: as fontes que já
        # estão lá são dela, e entrariam na conta do primeiro candidato desta
        vistas = {f["id"]: f for f in fontes_do_item(sessao, id_item)}
    testados = []
    # razão gravado por versão anterior não tem a chave: a leitura é com .get()
    no_sistema = razao.item(num).get("catmat_no_sistema")
    for catmat in candidatos_catmat(item, sugerir):
        testados.append(catmat)
        if not _trocar_catmat(sessao, id_item, catmat):
            continue
        no_sistema = catmat
        # o registro da tentativa vai para o disco ANTES da busca: se o ciclo
        # cair aqui, é ele que faz a próxima execução separar as fontes desta
        # tentativa das do seu próprio primeiro candidato. A etapa não avança,
        # então o item continua pendente
        razao.marcar(num, candidatos_testados=list(testados),
                     catmat_no_sistema=no_sistema, filtro=filtro)
        razao.salvar()
        r = sessao.post("/v1/itens-cotacao-fonte-compra/item-cotacao/%s" % id_item,
                        filtro)
        if not _ok(r):
            raise _falhou("buscar as compras do item %s com o CATMAT %s"
                          % (num, catmat), r)
        atuais = fontes_do_item(sessao, id_item)
        novas = [f for f in atuais if f["id"] not in vistas]
        for f in atuais:
            vistas.setdefault(f["id"], f)
        if candidato_serve(novas, item.get("alvo")):
            aceitas = {f["id"] for f in novas}
            _tirar_da_composicao(sessao, [f for f in vistas.values()
                                          if f["id"] not in aceitas])
            razao.marcar(num, catmat=catmat, catmat_no_sistema=no_sistema,
                         candidatos_testados=list(testados), etapa="fontes")
            razao.salvar()
            return novas
    _tirar_da_composicao(sessao, list(vistas.values()))
    razao.marcar(num, catmat=None, catmat_no_sistema=no_sistema,
                 candidatos_testados=list(testados), etapa="fontes")
    razao.salvar()
    return []


def aplicar_composicao(sessao, razao, num, fontes, alvo):
    """
    Liga/desliga fontes para que a mediana chegue perto do alvo e devolve a
    escolha — inclusive o `delta_pct`, que é o que denuncia o item cujos preços
    não alcançam o alvo: nesse caso a composição volta inteira e SEM aviso
    (`aviso` só marca a descida a 2 fontes), e sem o delta à vista o item passa
    calado. Por isso ele também fica no razão.

    Só mexe no que precisa mudar: chamada à toa gasta a janela de 10 min do
    token. Recusa do backend para o ciclo antes de marcar — razão com
    composição que o sistema do governo não tem faria a mediana de uma
    composição que ninguém aplicou virar preço de referência no MCP aprovado.
    """
    escolha = escolher_composicao(fontes, alvo)
    if not escolha:
        return None
    dentro = set(escolha["dentro"])
    for f in fontes:
        desejado = f["id"] in dentro
        if desejado == f.get("compoe", True):
            continue
        r = sessao.compor_fonte(f["id"], desejado)
        if not _ok(r):
            raise _falhou("%s a fonte %s do item %s na composição"
                          % ("ligar" if desejado else "desligar", f["id"], num), r)
        f["compoe"] = desejado
    razao.marcar(num, composicao=escolha["dentro"], mediana=escolha["mediana"],
                 delta_pct=escolha["delta_pct"], aviso=escolha["aviso"],
                 etapa="composto")
    razao.salvar()
    return escolha


# ---------------------------------------------------------------- ciclo

METODO_MEDIANA = "MEDIANA"

# s de token que um item precisa ter pela frente para ser começado.
#
# Um item custa hoje, no pior caso: até 4 candidatos de CATMAT × (1 PUT do
# código + 1 POST da busca de compras + 1 GET das fontes, mais uma página) = 12;
# 1 PUT por fonte que sai da composição ao trocar de candidato — sem teto, uma
# busca traz dezenas; 1 POST da fonte manual; 1 PUT por fonte que muda de estado
# na composição; e 2 PUTs para fixar o método e recalcular. O item típico fica
# em torno de 10 chamadas e o ruim passa de 30 — o "até 6 chamadas" do plano é
# de quando o candidato de CATMAT ainda não era testado no próprio item.
#
# 90 s é folga deliberadamente larga sobre os 600 s do token. Errar para mais
# custa uma retomada a mais, que o razão resolve; errar para menos deixa meio
# item no registro do governo, que só uma pessoa desfaz na tela.
FOLGA_POR_ITEM = 90

OBS_SEM_CATMAT = ("nenhum CATMAT candidato deu preço na faixa do preço-alvo; "
                  "resolver na tela")


class McpNaoAprovado(Exception):
    """O MCP não está aprovado — nada é escrito no sistema do governo."""


class SessaoAcabando(Exception):
    """
    O token não dura mais um item. O razão está no disco e o que já foi cotado
    já foi para o MCP: `resumo` traz o mesmo dicionário que uma execução
    completa devolveria, para o chamador relatar o parcial.
    """

    def __init__(self, mensagem, resumo=None):
        super().__init__(mensagem)
        self.resumo = resumo


def _lancar_fonte_manual(sessao, razao, item):
    """
    Lança o preço de internet do MCP como fonte do item e devolve essa fonte
    para a composição (None quando não há fonte a lançar).

    O corpo passa pelo contrato aqui: `corpo_da_fonte_manual` monta, não
    confere, e `corpos_dos_itens` era a única montagem com essa guarda. Sem ela
    um campo fora do contrato só apareceria como 400 do backend, sem dizer de
    qual linha do MCP veio.

    A fonte volta com `compoe=None` de propósito: o POST devolve só o id
    (`ItemCotacaoFonteManualPersistidoRepresentation`) e o contrato não diz com
    que estado de "Compor" a fonte nasce. None não casa com desejado nenhum, de
    modo que `aplicar_composicao` AFIRMA o estado com uma chamada em vez de
    supô-lo — é o preço do MCP, e é ele que a mediana oficial do item vai
    refletir ou não.

    Item sem preço de loja ou sem link não tem fonte manual a lançar, e isso não
    é erro: a etapa avança para a retomada não tentar de novo, e o item se
    compõe só com as compras que a busca trouxe.
    """
    num = item["num"]
    if razao.concluiu(num, "manual"):
        return None
    try:
        corpo = corpo_da_fonte_manual(item)
    except ValueError:
        razao.marcar(num, etapa="manual")
        razao.salvar()
        return None
    problemas = cs.conferir_corpo("NovaCotacaoManualCommand", corpo)
    if problemas:
        raise ErroDoCompras("fonte manual do item %s reprovada pelo contrato: %s"
                            % (num, "; ".join(problemas)))
    id_item = razao.item(num)["id_item"]
    r = sessao.post("/v1/itens-cotacao-fonte-manual/item-cotacao/%s" % id_item, corpo)
    if not _ok(r):
        raise _falhou("lançar a fonte manual do item %s" % num, r)
    id_fonte = _id_da_resposta(r["corpo"], "idItemCotacaoFonteCriado")
    if not id_fonte:
        raise ErroDoCompras(
            "a fonte manual do item %s entrou sem id na resposta (%r): sem ele "
            "não dá para dizer se ela compõe a mediana" % (num, r["corpo"]))
    razao.marcar(num, id_fonte_manual=id_fonte, etapa="manual")
    razao.salvar()
    return {"id": id_fonte, "preco": corpo["precoUnitario"], "compoe": None}


def _fontes_para_compor(sessao, razao, num):
    """
    As fontes que entram na conta da mediana, relidas do sistema.

    Serve a retomada de um item que já passou da busca: `buscar_fontes_do_item`
    não pode rodar de novo, e é o sistema quem sabe quais fontes são do
    candidato aceito — depois da busca, as que compõem são exatamente elas
    (todas as outras foram desligadas ali). A fonte manual entra mesmo desligada,
    por id: ela é o preço do MCP, e quem decide se fica dentro ou fora é a
    composição desta etapa, não o estado em que a retomada a encontrou.
    """
    estado = razao.item(num)
    manual = estado.get("id_fonte_manual")
    return [f for f in fontes_do_item(sessao, estado["id_item"])
            if f["compoe"] or (manual is not None and f["id"] == manual)]


# um centavo: abaixo disso a divergência é arredondamento, e não dois números
TOLERANCIA_MEDIANA = 0.01


def _mediana_da_resposta(corpo):
    """
    A `mediana` de um `ItemCotacaoRepresentation`, ou None quando não veio.

    Zero não é mediana de preço: é item sem nada consolidado. Aceitá-lo poria
    R$ 0,00 na célula com STATUS COTADO — preço de referência zerado nos autos.
    Vale como "não li", que é o que ele é.
    """
    if not isinstance(corpo, dict):
        return None
    valor = corpo.get("mediana")
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        return None
    return float(valor) if valor > 0 else None


def _mediana_diverge(oficial, calculada):
    """As duas medianas discordam em mais de um centavo."""
    return (oficial is not None and calculada is not None
            and round(abs(oficial - calculada), 4) > TOLERANCIA_MEDIANA)


def _definir_metodo(sessao, razao, num):
    """
    Fixa a MEDIANA como método do item, manda recalcular e LÊ a mediana oficial.

    Nenhuma das duas rotas declara `requestBody` no contrato: o PUT vai sem
    corpo. O recálculo é o que põe o número na tela de quem vai revisar o
    rascunho, e por isso a falha dele também para o ciclo — a etapa não avança,
    e a retomada refaz os dois PUTs, que são idempotentes.

    `PUT /v1/itens-cotacao/{id}/metodo/MEDIANA` responde 200 com
    `ItemCotacaoRepresentation` (`mediana`, `media`, `menorPreco`, `maiorPreco`),
    e é de lá que sai a mediana que vai para a planilha. Até aqui o ciclo
    afirmava a sua: `_mediana()` faz a média das duas observações centrais de
    uma seleção par, enquanto um `median()` de Java pode tomar a menor; o
    backend tem `indiceAplicado`, `compraAtualizada`, `compraMaisDeAno` e
    `compraAnuladaRevogada`, que `_fontes_normalizadas` nem lê; e o razão
    arredonda a 4 casas contra as 2 da célula. Era o único número do ciclo
    afirmado em vez de lido, e é justamente o que vira preço de referência no
    ETP e no TR.

    A calculada não é descartada: ela é o critério do corte da composição, e
    fica no razão ao lado da oficial. Divergindo em mais de um centavo, a
    diferença sai na OBS — não é para o usuário descobrir na tela.

    A confirmação por `GET /v1/itens-cotacao/{id}` só acontece quando a resposta
    do PUT não trouxe mediana ou trouxe uma que diverge: aquela resposta é
    ANTERIOR ao recálculo, então divergir pode ser só isso. Conferindo, um GET
    por item dentro da janela de 600 s confirmaria o que dois cálculos
    independentes já dizem.
    """
    id_item = razao.item(num)["id_item"]
    r = sessao.put("/v1/itens-cotacao/%s/metodo/%s" % (id_item, METODO_MEDIANA), None)
    if not _ok(r):
        raise _falhou("definir o método do item %s" % num, r)
    oficial = _mediana_da_resposta(r["corpo"])
    r = sessao.put("/v1/itens-cotacao/recalculo/%s" % id_item, None)
    if not _ok(r):
        raise _falhou("recalcular o item %s" % num, r)
    calculada = razao.item(num).get("mediana")
    if oficial is None or _mediana_diverge(oficial, calculada):
        # a leitura vale a chamada, e vem DEPOIS do recálculo. Falha dela não
        # para o ciclo: a cotação já está montada, e `_resultado_do_item` diz na
        # OBS que o número da planilha é o calculado
        r = sessao.get("/v1/itens-cotacao/%s" % id_item)
        if _ok(r):
            lida = _mediana_da_resposta(r["corpo"])
            if lida is not None:
                oficial = lida
    razao.marcar(num, mediana_oficial=oficial, etapa="pronto")
    razao.salvar()


def _encerrar_sem_catmat(razao, num):
    """
    Nenhum candidato serviu: o item está resolvido para o ciclo e pendente para
    uma pessoa. Marcar pronto é o que impede o --continuar de gastar de novo,
    em toda execução, as até 12 chamadas de uma busca cuja resposta já se sabe.
    """
    razao.marcar(num, etapa="pronto")
    razao.salvar()


def _processar_item(sessao, razao, item, filtro, sugerir):
    """
    Um item, do CATMAT ao método, retomável em qualquer ponto.

    Cada etapa é guardada pelo razão porque nenhuma delas é idempotente sozinha:
    `buscar_fontes_do_item`, repetida, testa os candidatos outra vez e trata as
    fontes já aceitas como sobra de tentativa anterior, desligando-as;
    `aplicar_composicao`, repetida sobre a composição já reduzida, cortaria mais
    fontes ainda, porque a lista que ela recebe passaria a ser só o que ficou
    dentro.
    """
    num = item["num"]
    if not razao.concluiu(num, "composto"):
        if razao.concluiu(num, "fontes"):
            if razao.item(num)["catmat"] is None:
                return _encerrar_sem_catmat(razao, num)
            fontes = _fontes_para_compor(sessao, razao, num)
        else:
            fontes = buscar_fontes_do_item(sessao, razao, item, filtro, sugerir)
            if not fontes:
                return _encerrar_sem_catmat(razao, num)
        manual = _lancar_fonte_manual(sessao, razao, item)
        if manual is not None:
            fontes = fontes + [manual]
        aplicar_composicao(sessao, razao, num, fontes, item.get("alvo"))
    _definir_metodo(sessao, razao, num)


def _resultado_do_item(estado):
    """
    O que vai para a planilha e para o relatório, lido SÓ do razão.

    Ler do razão, e não do que esta execução calculou, é o que faz a retomada
    sincronizar o MCP inteiro: o item pronto numa execução anterior não é
    reprocessado e mesmo assim precisa chegar à planilha. Sincronizar só o que
    esta execução tocou deixaria sem mediana, no MCP, tudo o que foi cotado
    antes da queda.

    A OBS diz o que a planilha não calcula. A distância entre a mediana e o
    preço-alvo já é a coluna Δ%, então ela só vira texto quando estoura a
    tolerância — aí a frase é a conclusão, não a repetição do número. E `aviso`
    sozinho não serve de alarme: `escolher_composicao` só o preenche ao descer a
    2 fontes, enquanto o item cujos preços não alcançam o alvo volta com a
    composição inteira, sem aviso nenhum e com `delta_pct` grande.
    """
    catmat = estado.get("catmat")
    calculada = estado.get("mediana")
    oficial = estado.get("mediana_oficial")
    # a que vai para a célula é a do Compras.gov; a calculada só entra quando
    # não deu para ler aquela, e aí a OBS diz que é ela
    mediana = oficial if oficial is not None else calculada
    delta = estado.get("delta_pct")
    notas = []
    if catmat is None:
        notas.append(OBS_SEM_CATMAT)
        no_sistema = estado.get("catmat_no_sistema")
        if no_sistema:
            notas.append("o item ficou com o CATMAT %s no Compras.gov" % no_sistema)
    elif mediana is None:
        notas.append("CATMAT %s aceito, mas a composição não foi aplicada; "
                     "resolver na tela" % catmat)
    else:
        if estado.get("aviso"):
            notas.append(estado["aviso"])
        if oficial is None:
            notas.append("não deu para ler a mediana oficial do Compras.gov: o "
                         "valor é o calculado pelo ciclo; conferir na tela")
        elif _mediana_diverge(oficial, calculada):
            notas.append("mediana oficial do Compras.gov R$ %s, contra R$ %s "
                         "calculada pelo ciclo" % (_reais(oficial),
                                                   _reais(calculada)))
        if delta is not None and abs(delta) > TOLERANCIA_ALVO * 100:
            notas.append("mediana fora da tolerância do preço-alvo (%+.1f%%)" % delta)
    return {"catmat": catmat, "mediana": mediana, "delta_pct": delta,
            "obs": "; ".join(notas) or None}


def rodar_ciclo(sessao, caminho_mcp, filtro=None, sugerir=None):
    """
    O ciclo inteiro, retomável: MCP aprovado → cotação no Compras.gov → MCP.

    Devolve o resumo. Levanta SessaoAcabando quando o token não dá para mais um
    item — e só DEPOIS de sincronizar o que já foi cotado: a interrupção é o
    caso normal (600 s, sem renovação), e adiar a escrita para o fim feliz faria
    o usuário recapturar o token sem sinal nenhum de progresso na planilha.

    Nada é escrito no Compras.gov com o MCP fora de aprovação, e a pergunta vem
    antes da primeira requisição: cotação aberta a partir de MCP não aprovado é
    registro oficial que ninguém autorizou, e este script não a desfaz.

    Erro de verdade (ErroDoCompras, McpAlterado) sobe sem sincronizar: ali o
    estado do sistema do governo ficou em dúvida, e a planilha não deve afirmar
    nada sobre ele antes de a dúvida ser resolvida. Nada se perde — o razão
    guarda o que ficou pronto, e a execução seguinte o leva ao MCP.

    Concluir a cotação continua sendo ato do usuário, na tela. O ciclo para no
    rascunho pronto.

    Sem `filtro`, a busca de compras sai com a janela de um ano da IN SEGES/ME
    65/2021, art. 5º, §1º — e não com `{}`, que é o backend devolvendo compra de
    qualquer idade. O filtro efetivamente usado fica no razão item a item e no
    resumo, porque sob a IN 65 ele é parte do rastro da pesquisa.
    """
    filtro = filtro_da_busca() if filtro is None else conferir_filtro(filtro)
    dados = mp.ler_mcp(caminho_mcp)
    ok, motivo = mp.conferir_aprovacao(dados)
    if not ok:
        raise McpNaoAprovado("o MCP %s não está em condição de virar cotação: %s"
                             % (caminho_mcp, motivo))

    sem_catmat = [i["num"] for i in dados["itens"] if not str(i.get("catmat") or "").strip()]
    if sem_catmat:
        # o CATMAT só entra no item na criação; item sem ele vai para a busca sem
        # filtro de catálogo (ver _trocar_catmat). Parar ANTES da primeira escrita
        raise ErroDoCompras(
            "itens sem CATMAT no MCP: %s. O Compras.gov só aceita o código na criação "
            "do item; preencha a coluna CATMAT antes de criar a cotação"
            % ", ".join(str(n) for n in sem_catmat))

    razao = Razao.abrir(caminho_mcp, mp.assinatura_itens(dados["itens"]))
    criar_cotacao(sessao, razao, dados["processo"])
    lancar_itens(sessao, razao, dados["itens"])

    resultados = {}
    parou_em = None
    for item in sorted(dados["itens"], key=lambda i: i["num"]):
        num = item["num"]
        if not razao.concluiu(num, "pronto"):
            if parou_em is None and not sessao.valida(folga=FOLGA_POR_ITEM):
                parou_em = num
            if parou_em is not None:
                continue      # o que não coube fica para o --continuar
            _processar_item(sessao, razao, item, filtro, sugerir)
        # o laço varre a lista inteira mesmo depois de parar: o item pronto por
        # uma execução anterior não é reprocessado e ainda assim tem que chegar
        # à planilha, venha ele antes ou depois do ponto em que o token acabou
        resultados[num] = _resultado_do_item(razao.item(num))
    razao.salvar()

    resumo = {"id_cotacao": razao.dados["id_cotacao"], "itens": resultados,
              "razao": str(razao.caminho), "parou_em": parou_em,
              "filtro": filtro}
    if resultados:
        mp.sincronizar_pesquisa(caminho_mcp, resultados)
    if parou_em is not None:
        raise SessaoAcabando(
            "o token não dura mais um item: o ciclo parou antes do item %s. O "
            "que já foi cotado está no MCP e no razão %s. Rode "
            "compras_sessao.py --capturar e depois --continuar"
            % (parou_em, razao.caminho), resumo)
    return resumo


# ---------------------------------------------------------------- fechamento

PDF_DETALHADO = "true"   # `detalhado` é required no contrato; é ele que traz
                         # as fontes item a item, que é o que se comprova


def caminho_do_pdf(caminho_mcp):
    """`<mcp sem extensão>.cotacao.pdf`, ao lado da planilha e do razão."""
    p = Path(caminho_mcp)
    return p.with_name(p.stem + ".cotacao.pdf")


def _reais(valor):
    """1234.5 -> '1.234,50'. Grafia brasileira, que é a da tela do Compras.gov."""
    return "{:,.2f}".format(valor).translate(str.maketrans({",": ".", ".": ","}))


def _linha_valor(valor):
    return "valor total da cotação: R$ %s" % _reais(valor)


def fechar(sessao, id_cotacao, caminho_mcp):
    """
    O fim do ciclo: valor total da cotação e relatório em PDF ao lado do MCP.

    `GET /v1/itens-cotacao/cotacao/{id}/valorTotal` devolve
    `ValorTotalRepresentation` — `valorTotalCotacao` e `possuiItemSemMetodo`.
    A segunda é a que importa: item sem método de cálculo NÃO entra no valor
    total, e concluir a pesquisa nesse estado entrega ao processo um valor que
    não cobre a lista inteira. É o caso do item que terminou sem CATMAT, que
    este ciclo deixa de propósito para uma pessoa resolver.

    `GET /v1/cotacoes/{id}/relatorio/pdf` exige o parâmetro `detalhado`
    (`required: true` no contrato — a spec e o plano o omitem). O corpo vem em
    application/pdf, então a chamada é `Sessao.baixar`: `Sessao.pedir`
    decodifica como texto e devolveria um arquivo que não abre.

    Nada aqui levanta. Quando esta função roda, a cotação já está montada no
    sistema do governo: derrubar a execução por causa de um GET apagaria da
    tela o relatório por item, que é o que o usuário precisa ler. O que não deu
    para saber sai dito como não sabido — `sem_metodo` volta None, e não False,
    porque "não li" não é "não há".

    Devolve {"linhas", "valor_total", "sem_metodo", "pdf"}.
    """
    linhas, valor, sem_metodo = [], None, None
    r = sessao.get("/v1/itens-cotacao/cotacao/%s/valorTotal" % id_cotacao)
    corpo = r["corpo"] if isinstance(r.get("corpo"), dict) else {}
    if _ok(r) and isinstance(corpo.get("valorTotalCotacao"), (int, float)):
        valor = float(corpo["valorTotalCotacao"])
        sem_metodo = bool(corpo.get("possuiItemSemMetodo"))
        linhas.append(_linha_valor(valor))
    else:
        linhas.append("não deu para ler o valor total da cotação (HTTP %s %s)"
                      % (r.get("status"), r.get("erro") or ""))

    destino = caminho_do_pdf(caminho_mcp)
    pdf = None
    r = sessao.baixar("/v1/cotacoes/%s/relatorio/pdf" % id_cotacao,
                      {"detalhado": PDF_DETALHADO})
    if _ok(r) and isinstance(r.get("corpo"), bytes) and r["corpo"]:
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(r["corpo"])
        pdf = destino
        linhas.append("relatório em PDF: %s" % destino)
    else:
        linhas.append("o relatório em PDF não veio (HTTP %s %s); baixe-o na tela "
                      "do Compras.gov — a cotação em si está montada"
                      % (r.get("status"), r.get("erro") or ""))
    return {"linhas": linhas, "valor_total": valor, "sem_metodo": sem_metodo,
            "pdf": pdf}


# ---------------------------------------------------------------- relatório

def _ordem(num):
    """
    Ordena por número de item, com o não numérico no fim.

    `sorted` cru quebra com `int` e `str` misturados, e o relatório é a última
    coisa que pode derrubar a execução: a cotação já está no sistema.
    """
    try:
        return (0, float(num), "")
    except (TypeError, ValueError):
        return (1, 0.0, str(num))


def _texto_mediana(mediana):
    """
    Preço com duas casas, que é como preço se lê; mais casas só quando o valor
    as tem. `%g` cru põe "12" ao lado de "1.62" na mesma coluna de preço.
    """
    if mediana is None:
        return "PENDENTE"
    return "%.2f" % mediana if round(mediana, 2) == round(mediana, 4) \
        else "%g" % mediana


def _texto_delta(delta):
    return "-" if delta is None else "%+.1f" % delta


def _fora_da_tolerancia(delta):
    return delta is not None and abs(delta) > TOLERANCIA_ALVO * 100


def _a_revisar(resumo, fecho=None):
    """
    O que precisa de gente, nomeando os itens.

    Item sem mediana e item com Δ% estourado são coisas diferentes e vão em
    linhas diferentes: o primeiro não tem preço nenhum na pesquisa, o segundo
    tem preço que não se parece com o preço-alvo. Misturá-los faria o usuário
    procurar a mesma coisa nos dois.

    `obs` não serve de critério único. `escolher_composicao` só preenche
    `aviso` ao descer a 2 fontes; o item cujos preços nunca alcançaram o alvo
    volta com a composição inteira e pode voltar sem observação nenhuma —
    quem o denuncia é o Δ%.
    """
    itens = resumo.get("itens") or {}
    pendentes, fora, notados = [], [], []
    for num in sorted(itens, key=_ordem):
        r = itens[num]
        if r.get("mediana") is None:
            pendentes.append(str(num))
        elif _fora_da_tolerancia(r.get("delta_pct")):
            fora.append(str(num))
        elif r.get("obs"):
            notados.append(str(num))
    avisos = []
    if fecho and fecho.get("sem_metodo") is True:
        avisos.append("há item sem método de cálculo na cotação: ele NÃO entra "
                      "no valor total, e concluir assim entrega pesquisa pela "
                      "metade")
    if fecho and fecho.get("sem_metodo") is None:
        avisos.append("não deu para ler o valor total nem saber se há item sem "
                      "método: confira na tela antes de concluir")

    if not itens:
        # "nada a revisar" sobre lista vazia é falso sossego: não há item bom,
        # há ausência de item, e é isso que o usuário precisa ir olhar
        return ["não há item nenhum neste relatório: confira o MCP e a cotação."]
    if not (pendentes or fora or notados or avisos):
        return ["nada a revisar: os %d itens saíram com mediana dentro da "
                "tolerância do preço-alvo." % len(itens)]
    quantos = len(set(pendentes) | set(fora) | set(notados))
    linhas = ["A REVISAR — %d de %d itens:" % (quantos, len(itens))]
    if pendentes:
        linhas.append("  sem mediana (PENDENTE), resolver na tela: %s"
                      % ", ".join(pendentes))
    if fora:
        linhas.append("  mediana fora da tolerância do preço-alvo: %s"
                      % ", ".join(fora))
    if notados:
        linhas.append("  com observação na tabela acima: %s" % ", ".join(notados))
    for aviso in avisos:
        linhas.append("  " + aviso)
    return linhas


TELA_DA_COTACAO = (cs.ORIGEM
                   + "/pesquisa-precos-frontend/manter-cotacao-basica/%s")


def url_da_cotacao(id_cotacao):
    """
    O endereço da cotação na tela do Compras.gov, ou "" sem id.

    Vale a linha porque o relatório termina dizendo quais itens precisam de
    gente, e a pessoa que lê isso vai para a tela — sem o endereço, procura a
    cotação na lista à mão.
    """
    return TELA_DA_COTACAO % id_cotacao if id_cotacao else ""


def relatorio(resumo, fecho=None):
    """
    Linhas do relatório por item — é o que o usuário lê antes de concluir.

    A tabela é o dado; o bloco final é a tarefa. Numa lista de 80 itens o olho
    não acha os quatro que precisam de gente, e por isso eles saem nomeados no
    fim, depois do valor total: é a última coisa na tela antes da frase que
    lembra que concluir a cotação é ato do usuário.
    """
    itens = resumo.get("itens") or {}
    cabecalho = "cotação %s | razão em %s" % (resumo.get("id_cotacao"),
                                              resumo.get("razao"))
    endereco = url_da_cotacao(resumo.get("id_cotacao"))
    if resumo.get("parou_em") is not None:
        # a mesma tabela sai na execução completa e na interrompida; sem esta
        # marca, o relatório salvo num arquivo não diz que é parcial, e a lista
        # de itens que "não têm mediana" incluiria os que nem chegaram a ser
        # cotados
        cabecalho += " | PARCIAL: o token acabou antes do item %s" \
            % resumo["parou_em"]
    linhas = [cabecalho]
    if resumo.get("filtro"):
        # o filtro é rastro de auditoria da IN 65/2021: quem lê o relatório
        # antes de concluir tem que ver de que janela saíram os preços
        linhas.append("busca de compras: %s" % texto_do_filtro(resumo["filtro"]))
    linhas += ["",
               "%-5s %-10s %-10s %8s  %s"
               % ("item", "CATMAT", "mediana", "Δ%", "observação")]
    for num in sorted(itens, key=_ordem):
        r = itens[num]
        linhas.append(("%-5s %-10s %-10s %8s  %s"
                       % (num, r.get("catmat") or "-",
                          _texto_mediana(r.get("mediana")),
                          _texto_delta(r.get("delta_pct")),
                          r.get("obs") or "")).rstrip())
    if fecho:
        linhas.append("")
        linhas.extend(fecho["linhas"])
    linhas.append("")
    linhas.extend(_a_revisar(resumo, fecho))
    if endereco:
        # o relatório nomeia os itens que precisam de gente; o endereço é para
        # onde essa gente vai. Sem ele, quem leu "item 37 fora da tolerância"
        # ainda tem que caçar a cotação na tela do Compras.gov
        linhas += ["", "a cotação na tela: %s" % endereco]
    return linhas


# ------------------------------------------------- o MCP que não dá para cotar

def itens_impedidos(caminho_mcp):
    """
    TODOS os itens do MCP que não montam, com a linha da planilha.

    `corpos_dos_itens` para no primeiro item ruim, e tem que parar: ela roda no
    caminho da escrita, onde meia cotação é pior que nenhuma. Mas um MCP de 80
    linhas com oito defeitos custaria oito execuções para revelá-los, e cada
    execução custa uma captura de token de 600 s — para descobrir o que já
    estava todo na planilha antes da primeira chamada.

    Esta função é o outro lado: roda só depois que o ciclo já parou, relê o MCP
    do disco (nenhuma rede, nenhuma escrita) e devolve a lista inteira. Nomeia
    pela LINHA além do número do item, porque é a linha que o usuário procura
    no Excel — a mensagem de `corpos_dos_itens` só tem o número.
    """
    try:
        itens = mp.ler_mcp(caminho_mcp)["itens"]
    except Exception as e:
        # captura larga de propósito: esta função só roda depois que o ciclo já
        # parou, e existe para enriquecer um recado. Deixar escapar aqui uma
        # falha de leitura da planilha trocaria o erro que o usuário precisa ver
        # por outro, que não tem nada a ver com o item que derrubou o ciclo
        return ["não deu para reler o MCP para listar os demais itens: %s" % e]
    problemas = []
    for item in sorted(itens, key=lambda i: _ordem(i.get("num"))):
        onde = "linha %s" % item.get("linha")
        try:
            corpo = corpo_do_item(item)
        except ValueError as e:
            problemas.append("%s: %s" % (onde, e))
            continue
        for p in cs.conferir_corpo("NovoItemCotacaoCommand", corpo):
            problemas.append("%s: item %s reprovado pelo contrato: %s"
                             % (onde, item.get("num"), p))
    return problemas


# ---------------------------------------------------------------------- CLI

RECADO_CAPTURA = "Rode: python3 compras_sessao.py --capturar"
RECADO_CONCLUIR = ("rascunho pronto. Concluir a cotação NÃO é deste script: "
                   "revise item a item na tela do Compras.gov e conclua você "
                   "mesmo.")


def _status(caminho_mcp, saida=None):
    """
    O razão como está no disco. Não toca na rede e não escreve nada.

    A leitura é do JSON cru, e não por `Razao.abrir`: aquela exige a assinatura
    do MCP (logo, abrir a planilha) e `Razao.item` cria a entrada ao ser lida —
    um --status que passasse por ali deixaria no razão itens fantasmas, que o
    --continuar seguinte trataria como trabalho pendente de verdade.

    Razão ilegível sai como recado, não como traceback: --status é justamente o
    comando de quem já viu algo dar errado.
    """
    # o padrão é resolvido na chamada, e não na assinatura: ligado ao sys.stdout
    # do momento em que o módulo foi importado, o --status escreveria num
    # descritor que já não é a tela de quem rodou o comando
    saida = sys.stdout if saida is None else saida
    try:
        caminho, dados = _ler_razao_cru(caminho_mcp)
    except (SemCotacao, RazaoIlegivel) as e:
        print(str(e), file=saida)
        return 1

    itens = dados.get("itens") or {}
    print("cotação %s | razão em %s | %d itens"
          % (dados.get("id_cotacao"), caminho, len(itens)), file=saida)
    print("%-5s %-10s %-10s %-10s %8s"
          % ("item", "etapa", "CATMAT", "mediana", "Δ%"), file=saida)
    faltam, prontos, filtros = [], {}, []
    for num in sorted(itens, key=_ordem):
        item = itens[num] or {}
        etapa = item.get("etapa") or "?"
        if etapa == ETAPAS[-1]:
            prontos[num] = _resultado_do_item(item)
        else:
            faltam.append(str(num))
        filtro = item.get("filtro")
        if filtro and filtro not in filtros:
            filtros.append(filtro)
        print("%-5s %-10s %-10s %-10s %8s"
              % (num, etapa, item.get("catmat") or "-",
                 _texto_mediana(item.get("mediana")),
                 _texto_delta(item.get("delta_pct"))), file=saida)
    # o filtro é rastro de auditoria da IN 65/2021, e o --status é o comando de
    # quem volta dias depois: mais de um filtro na lista quer dizer que uma
    # retomada pesquisou com outra janela, e isso precisa aparecer
    for filtro in filtros:
        print("busca de compras: %s" % texto_do_filtro(filtro), file=saida)
    if faltam:
        print("%s para o rascunho ficar pronto: %s. Rode --continuar com token "
              "novo." % ("falta 1 item" if len(faltam) == 1
                         else "faltam %d itens" % len(faltam),
                         ", ".join(faltam)), file=saida)
    # o bloco do que precisa de gente sai também aqui, e não só na execução que
    # cotou: o usuário volta a este comando dias depois, quando a tela daquela
    # execução já rolou para fora do terminal. Só os itens prontos entram — no
    # item ainda em andamento, falta mediana é trabalho pendente, não defeito
    if prontos:
        for linha in _a_revisar({"itens": prontos}):
            print(linha, file=saida)
    endereco = url_da_cotacao(dados.get("id_cotacao"))
    if endereco:
        print("\na cotação na tela: %s" % endereco, file=saida)
    return 0


# ------------------------------------------------------------ painel de revisão

class SemCotacao(Exception):
    """Não há razão no disco: a cotação deste MCP ainda não começou."""


# etapa de item que está na planilha e ainda não entrou no razão. Não é o mesmo
# que item sem mediana: ali falta preço, aqui falta trabalho
ETAPA_NAO_LANCADO = "não lançado"

ATENCAO_PENDENTE = "pendente"
ATENCAO_FORA = "fora"
ATENCAO_OBS = "obs"
ATENCAO_OK = "ok"
ATENCAO_ANDAMENTO = "andamento"

ROTULO_ATENCAO = {
    ATENCAO_PENDENTE: "sem mediana",
    ATENCAO_FORA: "fora do alvo",
    ATENCAO_OBS: "com observação",
    ATENCAO_OK: "ok",
    ATENCAO_ANDAMENTO: "em andamento",
}


def caminho_do_painel(caminho_mcp):
    """`<mcp sem extensão>.painel.html`, ao lado da planilha, do razão e do PDF."""
    p = Path(caminho_mcp)
    return p.with_name(p.stem + ".painel.html")


def _ler_razao_cru(caminho_mcp):
    """
    O razão como está no disco, sem `Razao.abrir`.

    Único leitor cru do módulo: `--status` e `--painel` leem o mesmo arquivo com
    o mesmo cuidado. `Razao.abrir` exige a assinatura do MCP (logo, abrir a
    planilha) e `Razao.item` CRIA a entrada ao ser lida — um comando de leitura
    que passasse por ali deixaria no razão itens fantasmas, que o `--continuar`
    seguinte trataria como trabalho pendente de verdade.
    """
    caminho = caminho_do_razao(caminho_mcp)
    if not caminho.exists():
        raise SemCotacao("a cotação deste MCP ainda não começou (sem %s). "
                         "Rode --criar." % caminho.name)
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
        if not isinstance(dados, dict) or not isinstance(dados.get("itens"), dict):
            raise ValueError("não tem a forma de um razão")
    except (ValueError, OSError) as e:
        raise RazaoIlegivel(_recado_ilegivel(caminho,
                                             "não pôde ser lido (%s)" % e))
    return caminho, dados


def _atencao(estado, resultado):
    """
    O que a linha pede de gente — o MESMO critério de `_a_revisar`, por item.

    Item que ainda não chegou ao fim do ciclo sai em andamento, e não pendente:
    ali falta trabalho do `--continuar`, não falta preço na pesquisa. Misturar
    os dois mandaria o usuário resolver na tela do Compras.gov um item que
    ainda nem foi lançado lá.
    """
    if (estado.get("etapa") or "") != ETAPAS[-1]:
        return ATENCAO_ANDAMENTO
    if resultado.get("mediana") is None:
        return ATENCAO_PENDENTE
    if _fora_da_tolerancia(resultado.get("delta_pct")):
        return ATENCAO_FORA
    if resultado.get("obs"):
        return ATENCAO_OBS
    return ATENCAO_OK


def _sem_planilha(problema=None):
    return {"linha": None, "grupo": None, "alvo": None, "status_mcp": None,
            "desc": None, "un": None, "qtd": None, "problema": problema}


def _campos_da_planilha(item):
    """
    Descrição, unidade, quantidade e alvo como a cotação os usa.

    A unidade e a quantidade saem de `_unidade_a_cotar` e `_quantidade_a_cotar`,
    as mesmas de `corpo_do_item`: é a coluna OTIMIZADA que virou item no
    Compras.gov, e mostrar a do pedido esconderia justamente o erro de
    embalagem que esta página existe para pegar.

    As três levantam ValueError em linha torta, e aqui isso é diagnóstico, não
    interrupção: o painel é leitura, e uma linha ruim não pode apagar da tela as
    outras trinta e nove.
    """
    campos = _sem_planilha()
    campos.update({"linha": item.get("linha"), "grupo": item.get("grupo"),
                   "alvo": item.get("alvo"), "status_mcp": item.get("status")})
    problemas = []
    for chave, funcao in (("desc", _descricao_do_tr),
                          ("un", _unidade_a_cotar),
                          ("qtd", _quantidade_a_cotar)):
        try:
            campos[chave] = funcao(item)
        except ValueError as e:
            problemas.append(str(e))
    campos["problema"] = "; ".join(problemas) or None
    return campos


def dados_do_painel(caminho_mcp):
    """
    Tudo o que o painel mostra, calculado AQUI.

    O HTML só desenha. É a regra da página: o que a tela diz sobre um registro
    oficial de pesquisa de preços sai das mesmas funções que o terminal usa
    (`_resultado_do_item`, `_fora_da_tolerancia`, `_a_revisar`), e não de uma
    segunda implementação em JavaScript. Painel e terminal discordarem sobre
    quais itens faltam revisar é pior que não ter painel.

    Não toca na rede e não escreve nada. Planilha ilegível não derruba a
    página — sai como aviso, porque o razão sozinho já diz mediana e Δ%.
    """
    caminho_razao, razao = _ler_razao_cru(caminho_mcp)
    estados = razao.get("itens") or {}

    avisos = []
    por_num, mcp_lido = {}, False
    try:
        itens_mcp = mp.ler_mcp(caminho_mcp)["itens"]
    except Exception as e:
        # captura larga de propósito: openpyxl falha de muitas formas (arquivo
        # aberto no LibreOffice, aba renomeada, cabeçalho mexido) e nenhuma
        # delas justifica negar ao usuário a revisão do que já foi cotado
        avisos.append("não deu para abrir a planilha %s (%s): a página mostra "
                      "só o que está no razão — sem descrição, unidade nem "
                      "preço-alvo" % (Path(caminho_mcp).name, e))
    else:
        mcp_lido = True
        por_num = {str(i.get("num")): i for i in itens_mcp}
        gravada, agora = razao.get("assinatura_mcp"), mp.assinatura_itens(itens_mcp)
        if gravada != agora:
            # o `--continuar` recusaria este par; o painel não pode recusar,
            # porque é ele que o usuário abre para entender o que houve. Mas
            # desenhar descrição e alvo de uma planilha editada depois da
            # cotação, calado, é mostrar um processo que não existe
            avisos.append("o MCP mudou depois que a cotação começou (assinatura "
                          "%s no razão, %s na planilha): a descrição e o "
                          "preço-alvo abaixo podem não ser os que foram cotados"
                          % (gravada, agora))

    linhas, prontos, filtros = [], {}, []
    for num in sorted(set(estados) | set(por_num), key=_ordem):
        estado = estados.get(num) or {}
        item = por_num.get(num)
        if item is not None:
            campos = _campos_da_planilha(item)
        elif mcp_lido:
            campos = _sem_planilha("o item está no razão e não está na "
                                   "planilha: linha apagada depois da cotação?")
        else:
            campos = _sem_planilha()

        if estado:
            resultado = _resultado_do_item(estado)
            etapa = estado.get("etapa") or "?"
        else:
            # `_resultado_do_item` sobre item que nunca foi lançado diria
            # "nenhum CATMAT candidato deu preço" — acusação de um trabalho que
            # ainda não foi feito
            resultado = {"catmat": None, "mediana": None, "delta_pct": None,
                         "obs": None}
            etapa = ETAPA_NAO_LANCADO
        if etapa == ETAPAS[-1]:
            prontos[num] = resultado
        filtro = estado.get("filtro")
        if filtro and filtro not in filtros:
            filtros.append(filtro)

        campos.update({
            "num": num,
            "etapa": etapa,
            "catmat": resultado["catmat"],
            "catmat_no_sistema": estado.get("catmat_no_sistema"),
            "candidatos": list(estado.get("candidatos_testados") or []),
            "mediana": resultado["mediana"],
            "delta_pct": resultado["delta_pct"],
            "obs": resultado["obs"],
            "fontes": len(estado.get("composicao") or []),
            "fonte_manual": bool(estado.get("id_fonte_manual")),
            "atencao": _atencao(estado, resultado),
        })
        linhas.append(campos)

    contagem = {chave: 0 for chave in ROTULO_ATENCAO}
    for linha in linhas:
        contagem[linha["atencao"]] += 1

    return {
        "mcp": Path(caminho_mcp).name,
        "razao": str(caminho_razao),
        "id_cotacao": razao.get("id_cotacao"),
        "url_cotacao": url_da_cotacao(razao.get("id_cotacao")),
        "gerado_em": datetime.datetime.now().strftime("%d/%m/%Y %H:%M"),
        "filtros": [texto_do_filtro(f) for f in filtros],
        "avisos": avisos,
        # o bloco do terminal, palavra por palavra. Só os itens prontos entram:
        # no item em andamento, falta de mediana é trabalho pendente
        "a_revisar": _a_revisar({"itens": prontos}) if prontos else [],
        "contagem": contagem,
        "rotulos": ROTULO_ATENCAO,
        "itens": linhas,
    }


def _json_para_script(dados):
    """
    JSON que pode morar dentro de <script> sem fechar a tag.

    A descrição vem da planilha e é texto do usuário: um `</script>` numa célula
    — colado de um anúncio de loja, o que acontece — fecharia a tag e deixaria
    a página em branco. O escape é de sintaxe de HTML, não de JSON: `<\\/` é o
    mesmo caractere para o parser de JavaScript.
    """
    bruto = json.dumps(dados, ensure_ascii=False)
    return (bruto.replace("</", "<\\/")
                 .replace(" ", "\\u2028")
                 .replace(" ", "\\u2029"))


def html_do_painel(dados):
    """A página inteira: um arquivo, sem rede, sem dependência externa."""
    return MOLDE_PAINEL.replace("__DADOS__", _json_para_script(dados))


def gerar_painel(caminho_mcp):
    """Escreve `<mcp>.painel.html` ao lado da planilha e devolve o caminho."""
    destino = caminho_do_painel(caminho_mcp)
    destino.write_text(html_do_painel(dados_do_painel(caminho_mcp)),
                       encoding="utf-8")
    return destino


def _painel(caminho_mcp, saida=None):
    """O `--painel` do CLI. Não toca na rede e não escreve na planilha."""
    saida = sys.stdout if saida is None else saida
    try:
        destino = gerar_painel(caminho_mcp)
    except (SemCotacao, RazaoIlegivel) as e:
        print(str(e), file=saida)
        return 1
    except OSError as e:
        print("não deu para escrever o painel: %s" % e, file=saida)
        return 1
    print("painel em %s" % destino, file=saida)
    print("abra com o navegador (duplo clique no arquivo).", file=saida)
    return 0

# O molde da página. Um arquivo só, sem <script src> e sem folha de estilo de
# fora: o painel é aberto por file:// numa máquina da OM, onde CDN bloqueado
# deixaria a tela em branco exatamente onde ela precisa funcionar. O JavaScript
# daqui filtra, ordena e desenha — nenhuma conta, nenhum critério. Tudo o que a
# página AFIRMA sobre a pesquisa vem pronto de `dados_do_painel`.
MOLDE_PAINEL = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Painel de revisão da cotação</title>
<style>
:root{
  --tinta:#1a1a1a; --fraca:#5d6470; --linha:#d7dbe0; --fundo:#f4f6f8;
  --papel:#ffffff; --pendente:#b3261e; --fora:#a15c00; --obs:#1a5fb4; --ok:#1c7430;
}
*{box-sizing:border-box}
body{margin:0;background:var(--fundo);color:var(--tinta);
     font:14px/1.5 Arial,Helvetica,sans-serif;-webkit-text-size-adjust:100%}
.folha{max-width:1180px;margin:0 auto;padding:24px 16px 64px}
h1{font-size:20px;margin:0 0 2px}
.sub{color:var(--fraca);font-size:13px;margin:0 0 18px}
.sub a{color:var(--obs)}
.cartao{background:var(--papel);border:1px solid var(--linha);border-radius:6px;
        padding:14px 16px;margin-bottom:16px}
.aviso{border-left:4px solid var(--pendente)}
.aviso p{margin:0 0 8px;font-weight:bold}
.aviso p:last-child{margin-bottom:0}
.revisar p{margin:0 0 4px;white-space:pre-wrap}
.revisar p:first-child{font-weight:bold}
.revisar p:last-child{margin-bottom:0}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 12px}
.chip{border:1px solid var(--linha);background:var(--papel);border-radius:999px;
      padding:5px 12px;font:inherit;color:var(--tinta);cursor:pointer}
.chip[aria-pressed="true"]{background:var(--tinta);color:var(--papel);
                           border-color:var(--tinta)}
.chip .n{color:var(--fraca);margin-left:6px}
.chip[aria-pressed="true"] .n{color:#c9ced6}
.busca{width:100%;padding:8px 10px;border:1px solid var(--linha);border-radius:4px;
       font:inherit;margin-bottom:12px;background:var(--papel);color:var(--tinta)}
.rolo{overflow-x:auto;background:var(--papel);border:1px solid var(--linha);
      border-radius:6px}
table{border-collapse:collapse;width:100%;font-size:13px}
th,td{padding:8px 10px;text-align:left;vertical-align:top;
      border-bottom:1px solid var(--linha)}
th{background:#eef1f4;font-weight:bold;white-space:nowrap;position:sticky;top:0}
th.ord{cursor:pointer}
td.n,th.n{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
tbody tr:hover{background:#f7f9fb}
tr.pendente td:first-child{box-shadow:inset 3px 0 var(--pendente)}
tr.fora td:first-child{box-shadow:inset 3px 0 var(--fora)}
tr.obs td:first-child{box-shadow:inset 3px 0 var(--obs)}
tr.ok td:first-child{box-shadow:inset 3px 0 var(--ok)}
tr.andamento td:first-child{box-shadow:inset 3px 0 var(--fraca)}
.sit{font-weight:bold;white-space:nowrap}
.sit.pendente{color:var(--pendente)} .sit.fora{color:var(--fora)}
.sit.obs{color:var(--obs)} .sit.ok{color:var(--ok)}
.sit.andamento{color:var(--fraca)}
.desc{min-width:220px;max-width:340px}
.nota{color:var(--fraca);font-size:12px;max-width:300px}
.prob{color:var(--pendente);font-size:12px;font-weight:bold}
.vazio{padding:24px;text-align:center;color:var(--fraca)}
.rodape{color:var(--fraca);font-size:12px;margin-top:16px}
@media print{
  body{background:#fff} .chips,.busca{display:none}
  .rolo,.cartao{border:none} th{position:static}
  tr td:first-child{box-shadow:none}
}
</style>
</head>
<body>
<div class="folha">
  <h1 id="titulo">Painel de revisão</h1>
  <p class="sub" id="sub"></p>
  <div id="avisos"></div>
  <div id="revisar"></div>
  <input class="busca" id="busca" type="search"
         placeholder="filtrar por descrição, CATMAT ou número do item">
  <div class="chips" id="chips"></div>
  <div class="rolo">
    <table>
      <thead><tr>
        <th class="n ord" data-ord="num">Item</th>
        <th class="n">Linha</th>
        <th class="desc">Descrição (TR)</th>
        <th>UN</th>
        <th class="n">Qtd</th>
        <th class="n ord" data-ord="alvo">Preço-alvo</th>
        <th class="n">CATMAT</th>
        <th class="n ord" data-ord="mediana">Mediana</th>
        <th class="n ord" data-ord="delta_pct">&#916;%</th>
        <th class="n">Fontes</th>
        <th>Situação</th>
        <th class="nota">Observação</th>
      </tr></thead>
      <tbody id="corpo"></tbody>
    </table>
  </div>
  <div id="nada"></div>
  <p class="rodape" id="rodape"></p>
</div>
<script id="dados" type="application/json">__DADOS__</script>
<script>
(function(){
  "use strict";
  var D = JSON.parse(document.getElementById("dados").textContent);
  var itens = D.itens || [];
  var filtro = "todos", busca = "", ordem = null, invertida = false;

  function txt(v){ return (v === null || v === undefined) ? "" : String(v); }
  function reais(v){
    if (v === null || v === undefined) return "";
    return v.toLocaleString("pt-BR", {minimumFractionDigits: 2,
                                      maximumFractionDigits: 2});
  }
  function quantia(v){
    // quantidade não é preço: 5 rolos se escrevem "5", não "5,00"
    if (v === null || v === undefined) return "";
    return v.toLocaleString("pt-BR", {maximumFractionDigits: 3});
  }
  function delta(v){
    if (v === null || v === undefined) return "";
    return (v > 0 ? "+" : "") + v.toFixed(1) + "%";
  }
  function el(tag, classe, texto){
    var e = document.createElement(tag);
    if (classe) { e.className = classe; }
    if (texto !== undefined) { e.textContent = texto; }
    return e;
  }

  function cabecalho(){
    document.getElementById("titulo").textContent =
      "Revisão da cotação " + txt(D.id_cotacao) + " — " + txt(D.mcp);
    var sub = document.getElementById("sub");
    sub.appendChild(document.createTextNode(
      itens.length + " itens · gerado em " + txt(D.gerado_em)));
    if (D.filtros && D.filtros.length) {
      sub.appendChild(document.createTextNode(
        " · busca de compras: " + D.filtros.join(" / ")));
    }
    if (D.url_cotacao) {
      sub.appendChild(document.createTextNode(" · "));
      var a = el("a", null, "abrir a cotação no Compras.gov");
      a.href = D.url_cotacao;
      a.target = "_blank";
      a.rel = "noopener";
      sub.appendChild(a);
    }
    document.title = "Revisão da cotação " + txt(D.id_cotacao);
  }

  function blocos(){
    if (D.avisos && D.avisos.length) {
      var c = el("div", "cartao aviso");
      D.avisos.forEach(function(a){ c.appendChild(el("p", null, a)); });
      document.getElementById("avisos").appendChild(c);
    }
    if (D.a_revisar && D.a_revisar.length) {
      var r = el("div", "cartao revisar");
      D.a_revisar.forEach(function(l){ r.appendChild(el("p", null, l)); });
      document.getElementById("revisar").appendChild(r);
    }
  }

  function chips(){
    var caixa = document.getElementById("chips");
    var lista = [["todos", "todos"]];
    ["pendente", "fora", "obs", "andamento", "ok"].forEach(function(k){
      if (D.contagem && D.contagem[k]) { lista.push([k, D.rotulos[k]]); }
    });
    lista.forEach(function(par){
      var b = el("button", "chip");
      b.type = "button";
      b.appendChild(document.createTextNode(par[1]));
      var n = par[0] === "todos" ? itens.length : D.contagem[par[0]];
      b.appendChild(el("span", "n", String(n)));
      b.setAttribute("aria-pressed", par[0] === filtro ? "true" : "false");
      b.addEventListener("click", function(){
        filtro = par[0];
        Array.prototype.forEach.call(caixa.children, function(o){
          o.setAttribute("aria-pressed", o === b ? "true" : "false");
        });
        desenhar();
      });
      caixa.appendChild(b);
    });
  }

  function ordenar(){
    document.querySelectorAll("th.ord").forEach(function(th){
      th.addEventListener("click", function(){
        var chave = th.getAttribute("data-ord");
        invertida = (ordem === chave) ? !invertida : false;
        ordem = chave;
        desenhar();
      });
    });
  }

  function visiveis(){
    var lista = itens.filter(function(i){
      if (filtro !== "todos" && i.atencao !== filtro) { return false; }
      if (!busca) { return true; }
      var alvo = [i.num, i.desc, i.catmat, i.catmat_no_sistema, i.linha]
                   .map(txt).join(" ").toLowerCase();
      return alvo.indexOf(busca) >= 0;
    });
    if (ordem) {
      lista = lista.slice().sort(function(a, b){
        var x = a[ordem], y = b[ordem];
        if (x === null || x === undefined) { return 1; }
        if (y === null || y === undefined) { return -1; }
        if (ordem === "num") { x = parseFloat(x) || 0; y = parseFloat(y) || 0; }
        return x < y ? -1 : (x > y ? 1 : 0);
      });
      if (invertida) { lista.reverse(); }
    }
    return lista;
  }

  function celula(tr, classe, texto, titulo){
    var td = el("td", classe, texto);
    if (titulo) { td.title = titulo; }
    tr.appendChild(td);
    return td;
  }

  function desenhar(){
    var corpo = document.getElementById("corpo");
    corpo.textContent = "";
    var lista = visiveis();
    lista.forEach(function(i){
      var tr = el("tr", i.atencao);
      celula(tr, "n", txt(i.num));
      celula(tr, "n", txt(i.linha));
      celula(tr, "desc", i.desc === null ? "(sem descrição na planilha)"
                                         : txt(i.desc));
      celula(tr, null, txt(i.un));
      celula(tr, "n", quantia(i.qtd));
      celula(tr, "n", reais(i.alvo));
      celula(tr, "n", txt(i.catmat) || txt(i.catmat_no_sistema),
             i.candidatos && i.candidatos.length
               ? "CATMAT testados: " + i.candidatos.join(", ") : "");
      celula(tr, "n", i.mediana === null ? "PENDENTE" : reais(i.mediana));
      celula(tr, "n", delta(i.delta_pct));
      celula(tr, "n", i.fontes ? String(i.fontes) + (i.fonte_manual ? "*" : "")
                               : "");
      celula(tr, "sit " + i.atencao, D.rotulos[i.atencao] || i.atencao,
             i.etapa ? "etapa: " + i.etapa : "");
      var nota = el("td", "nota");
      if (i.problema) { nota.appendChild(el("div", "prob", i.problema)); }
      if (i.obs) { nota.appendChild(el("div", null, i.obs)); }
      tr.appendChild(nota);
      corpo.appendChild(tr);
    });
    var nada = document.getElementById("nada");
    nada.textContent = "";
    if (!lista.length) {
      nada.appendChild(el("div", "vazio", "nenhum item com esse filtro."));
    }
    document.getElementById("rodape").textContent =
      "razão: " + txt(D.razao) + " · a coluna Fontes traz quantas compras "
      + "compõem a mediana; * marca o item que tem a fonte manual do preço de "
      + "internet. Concluir a cotação é ato seu, na tela do Compras.gov.";
  }

  document.getElementById("busca").addEventListener("input", function(e){
    busca = e.target.value.trim().toLowerCase();
    desenhar();
  });

  cabecalho();
  blocos();
  chips();
  ordenar();
  desenhar();
})();
</script>
</body>
</html>"""


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser(
        description="Ciclo MCP -> cotação no Compras.gov -> MCP.",
        epilog="O script para no rascunho pronto: concluir a cotação é ato do "
               "usuário, na tela.",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--arquivo", required=True, help="caminho do .xlsx do MCP aprovado")
    # as três ações se excluem: --criar --continuar juntos não têm leitura
    # honesta, e adivinhar qual vale é adivinhar sobre registro oficial
    acao = p.add_mutually_exclusive_group()
    acao.add_argument("--criar", action="store_true",
                      help="começa a cotação no Compras.gov a partir do MCP")
    acao.add_argument("--continuar", action="store_true",
                      help="retoma de onde o razão parou (token novo)")
    acao.add_argument("--status", action="store_true",
                      help="mostra o razão; não toca na rede")
    acao.add_argument("--painel", action="store_true",
                      help="escreve <mcp>.painel.html com razão e planilha "
                           "juntos; não toca na rede")
    # o filtro da busca de compras. O padrão é a janela de um ano da IN SEGES/ME
    # 65/2021, art. 5º, §1º — não há opção de rodar sem filtro, porque não há
    # pesquisa legítima sem janela
    p.add_argument("--meses", default=JANELA_PADRAO_MESES,
                   help="janela da busca de compras, em meses (padrão: %d, a "
                        "janela de um ano da IN SEGES/ME 65/2021 art. 5º §1º)"
                        % JANELA_PADRAO_MESES)
    p.add_argument("--uf", default=None,
                   help="restringe a busca de compras a uma UF (ex.: RJ)")
    a = p.parse_args(argv)

    if a.painel:
        return _painel(a.arquivo)
    if a.status or not (a.criar or a.continuar):
        return _status(a.arquivo)

    razao_existe = caminho_do_razao(a.arquivo).exists()
    if a.continuar and not razao_existe:
        # seguir aqui abriria uma cotação NOVA na conta do usuário, que é o
        # contrário de retomar — e este script não desfaz registro oficial
        print("a cotação deste MCP ainda não começou (sem %s): não há o que "
              "continuar. Rode --criar." % caminho_do_razao(a.arquivo).name,
              file=sys.stderr)
        return 1
    if a.criar and razao_existe:
        print("a cotação deste MCP já começou (%s): retomando de onde parou, "
              "sem abrir outra." % caminho_do_razao(a.arquivo).name)

    # o filtro é montado antes de capturar a sessão e antes da primeira
    # requisição: abrir a cotação no registro do governo para só então descobrir
    # que `--meses 0` não é janela deixa um rascunho que este script não desfaz
    try:
        filtro = filtro_da_busca(meses=a.meses, uf=a.uf)
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 1

    try:
        sessao = cs.Sessao.do_arquivo()
    except (cs.SemSessao, cs.SessaoExpirada) as e:
        print("%s\n%s" % (e, RECADO_CAPTURA), file=sys.stderr)
        return 1

    try:
        resumo = rodar_ciclo(sessao, a.arquivo, filtro=filtro)
    except SessaoAcabando as e:
        # o caso normal: 600 s de token. O que já foi cotado está no resumo da
        # exceção e no MCP; fechar a cotação agora só tomaria 401
        if e.resumo:
            for linha in relatorio(e.resumo):
                print(linha)
        print("\n%s\n%s" % (e, RECADO_CAPTURA), file=sys.stderr)
        return 1
    except McpNaoAprovado as e:
        print(str(e), file=sys.stderr)
        return 1
    except McpAlterado as e:
        print(str(e), file=sys.stderr)
        return 1
    except RazaoIlegivel as e:
        print(str(e), file=sys.stderr)
        return 1
    except EtapaDesconhecida as e:
        print("%s\nRecupere à mão, pelo número da cotação no Compras.gov: "
              "apagar o razão faria o --continuar abrir outra cotação e "
              "duplicar os itens no registro do governo." % e, file=sys.stderr)
        return 1
    except ErroDoCompras as e:
        print("o Compras.gov recusou: %s" % e, file=sys.stderr)
        return 1
    except ValueError as e:
        problemas = itens_impedidos(a.arquivo) or [str(e)]
        print("o MCP tem item que não dá para cotar:", file=sys.stderr)
        for problema in problemas:
            print("  %s" % problema, file=sys.stderr)
        print("Conserte essas linhas na planilha e rode --continuar: o que já "
              "entrou na cotação não é refeito.", file=sys.stderr)
        return 1

    fecho = fechar(sessao, resumo["id_cotacao"], a.arquivo)
    for linha in relatorio(resumo, fecho):
        print(linha)
    print("\n%s" % RECADO_CONCLUIR)
    return 0


if __name__ == "__main__":
    sys.exit(main())
