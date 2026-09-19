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
    return {"id_item": None, "catmat": None, "candidatos_testados": [],
            "id_fonte_manual": None, "composicao": [], "mediana": None,
            "etapa": ETAPAS[0]}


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
    """
    descricao = _descricao_do_tr(item)
    unidade = item.get("un_otm") or item.get("un") or "UN"
    return {
        "codigo": _catmat_inteiro(item),
        "descricao": _corta(descricao, MAX_DESCRICAO),
        "tipo": TIPO_MATERIAL,
        "quantidade": _quantidade_a_cotar(item),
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
        "dataCotacao": (data or hoje
                        or datetime.date.today().strftime("%d/%m/%Y")),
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


def _falhou(rotulo, resposta):
    return ErroDoCompras("%s: HTTP %s %s" % (rotulo, resposta["status"],
                                             resposta.get("erro") or ""))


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


def _sem_reenviar(razao, em_curso):
    return ErroDoCompras(
        "o envio dos itens %s à cotação %s ficou sem resposta que permitisse "
        "casar os ids (queda, erro do servidor ou resposta inesperada): eles "
        "podem ter entrado, e reenviar duplicaria a lista inteira no registro do "
        "governo. Abra a cotação no Compras.gov, apague os itens que entraram e "
        "recomece a cotação"
        % (", ".join(str(n) for n in em_curso), razao.dados.get("id_cotacao")))


def lancar_itens(sessao, razao, itens):
    """
    Manda a lista inteira do MCP numa chamada e casa os ids devolvidos com os
    itens pela ordem. Idempotente: item que já tem id no razão não é relançado.

    Casar pela ordem é o que o backend permite, e por isso a contagem tem que
    bater: com uma diferença, todo passo seguinte — CATMAT, fontes, composição,
    mediana — cairia no item errado, e a mediana errada voltaria calada para o
    MCP aprovado. Igual cuidado com id ausente no meio de uma contagem certa.

    Os números enviados ficam marcados no razão ANTES do POST. Se a resposta
    não permitir casar os ids, a marca sobrevive à queda e a execução seguinte
    se recusa a reenviar: os itens provavelmente entraram, e a lista duplicada
    numa cotação oficial é o pior resultado que este script pode produzir.
    Recusa do próprio servidor (4xx — token vencido no meio, que é o caso
    normal aqui) apaga a marca: aí nada entrou e reenviar é o certo.

    O corpo de cada item já foi conferido contra o contrato em
    `corpos_dos_itens`, que nomeia o item de onde veio cada reclamação — aqui
    só existe o array, e conferir de novo daria um erro que ninguém sabe onde
    consertar.
    """
    pendentes = [i for i in sorted(itens, key=lambda i: i["num"])
                 if not razao.item(i["num"])["id_item"]]
    if not pendentes:
        return
    em_curso = razao.dados.get("envio_em_curso")
    if em_curso:
        raise _sem_reenviar(razao, em_curso)
    corpos = corpos_dos_itens(pendentes)
    razao.dados["envio_em_curso"] = [i["num"] for i in pendentes]
    razao.salvar()
    r = sessao.post("/v1/itens-cotacao/cotacao/%s" % razao.dados["id_cotacao"], corpos)
    if not _ok(r):
        if _recusou(r):
            razao.dados["envio_em_curso"] = []
            razao.salvar()
        raise _falhou("lançar itens", r)
    devolvidos = r["corpo"] if isinstance(r["corpo"], list) else []
    if len(devolvidos) != len(pendentes):
        raise ErroDoCompras(
            "o Compras.gov devolveu %d ids para %d itens enviados: sem contagem "
            "igual não dá para casar id com item pela ordem — confira a cotação "
            "na tela antes de continuar" % (len(devolvidos), len(pendentes)))
    ids = [_id_da_resposta(d, "idItemCotacao") for d in devolvidos]
    faltando = [item["num"] for item, id_item in zip(pendentes, ids) if not id_item]
    if faltando:
        raise ErroDoCompras(
            "o Compras.gov devolveu resposta sem id para o(s) item(ns) %s: "
            "confira a cotação na tela antes de continuar"
            % ", ".join(str(n) for n in faltando))
    for item, id_item in zip(pendentes, ids):
        razao.marcar(item["num"], id_item=id_item, etapa="itens")
    razao.dados["envio_em_curso"] = []
    razao.salvar()
