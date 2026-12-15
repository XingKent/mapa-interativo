"""Acesso à API de agregados do IBGE (SIDRA) e montagem dos indicadores por estado.

Duas tabelas são usadas:
- 4093 / variável 4099: taxa de desocupação (PNAD Contínua), disponível por UF (N3).
- 7060 / variável 63: IPCA, variação mensal. O IPCA não existe por estado: o IBGE
  mede 16 áreas (10 regiões metropolitanas, nível N7, e 6 municípios, nível N6).
  Cada UF usa a área mais próxima como referência.
"""
import json
import logging
import os
from concurrent.futures import ThreadPoolExecutor

import requests
from django.core.cache import cache

logger = logging.getLogger(__name__)

BASE_URL = "https://servicodados.ibge.gov.br/api/v3/agregados"
TIMEOUT = (3, 8)  # (conexão, leitura) em segundos

CACHE_KEY = "ibge:indicadores"
CACHE_OK = 60 * 60  # 1 hora: os dois indicadores são mensais/trimestrais
CACHE_FALHA = 60  # se algo falhou, tenta de novo em 1 minuto

# sigla: (nome, código IBGE da UF, área do IPCA usada como referência)
ESTADOS = {
    "AC": ("Acre", 12, "rio_branco"),
    "AL": ("Alagoas", 27, "aracaju"),
    "AP": ("Amapá", 16, "belem"),
    "AM": ("Amazonas", 13, "rio_branco"),
    "BA": ("Bahia", 29, "salvador"),
    "CE": ("Ceará", 23, "fortaleza"),
    "DF": ("Distrito Federal", 53, "brasilia"),
    "ES": ("Espírito Santo", 32, "vitoria"),
    "GO": ("Goiás", 52, "goiania"),
    "MA": ("Maranhão", 21, "sao_luis"),
    "MT": ("Mato Grosso", 51, "campo_grande"),
    "MS": ("Mato Grosso do Sul", 50, "campo_grande"),
    "MG": ("Minas Gerais", 31, "belo_horizonte"),
    "PA": ("Pará", 15, "belem"),
    "PB": ("Paraíba", 25, "recife"),
    "PR": ("Paraná", 41, "curitiba"),
    "PE": ("Pernambuco", 26, "recife"),
    "PI": ("Piauí", 22, "sao_luis"),
    "RJ": ("Rio de Janeiro", 33, "rio_de_janeiro"),
    "RN": ("Rio Grande do Norte", 24, "recife"),
    "RS": ("Rio Grande do Sul", 43, "porto_alegre"),
    "RO": ("Rondônia", 11, "rio_branco"),
    "RR": ("Roraima", 14, "belem"),
    "SC": ("Santa Catarina", 42, "curitiba"),
    "SP": ("São Paulo", 35, "sao_paulo"),
    "SE": ("Sergipe", 28, "aracaju"),
    "TO": ("Tocantins", 17, "goiania"),
}

# área: (nome no arquivo de amostra, id da localidade na tabela 7060)
# Regiões metropolitanas (N7) têm ids de 4 dígitos; municípios (N6), de 7.
IPCA_AREAS = {
    "belem": ("Belém (PA)", "1501"),
    "fortaleza": ("Fortaleza (CE)", "2301"),
    "recife": ("Recife (PE)", "2601"),
    "salvador": ("Salvador (BA)", "2901"),
    "belo_horizonte": ("Belo Horizonte (MG)", "3101"),
    "vitoria": ("Grande Vitória (ES)", "3201"),
    "rio_de_janeiro": ("Rio de Janeiro (RJ)", "3301"),
    "sao_paulo": ("São Paulo (SP)", "3501"),
    "curitiba": ("Curitiba (PR)", "4101"),
    "porto_alegre": ("Porto Alegre (RS)", "4301"),
    "brasilia": ("Brasília (DF)", "5300108"),
    "goiania": ("Goiânia (GO)", "5208707"),
    "campo_grande": ("Campo Grande (MS)", "5002704"),
    "rio_branco": ("Rio Branco (AC)", "1200401"),
    "sao_luis": ("São Luís (MA)", "2111300"),
    "aracaju": ("Aracaju (SE)", "2800308"),
}

MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]

# Amostra local (março/2025), usada só quando o IBGE não responde.
_MOCK_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "dados_mock_inflacao.json"
)
with open(_MOCK_PATH, encoding="utf-8") as _f:
    _MOCK = json.load(_f)["valuesMap"]
MOCK_PERIODO, MOCK_VALORES = next(iter(_MOCK.items()))  # ("março 2025", {...})
MOCK_PERIODO_ID = "202503"


# ---------------------------------------------------------------- helpers

def _numero(texto):
    """'6.8' -> 6.8. Valores do IBGE como '...', '-' ou 'X' viram None."""
    try:
        return float(str(texto).replace(",", "."))
    except (TypeError, ValueError):
        return None


def _numero_br(texto):
    """'0,53' (formato do arquivo de amostra) -> 0.53"""
    return _numero(texto)


def formatar_periodo(periodo_id):
    """'202503' -> '03/2025'"""
    if not periodo_id or len(periodo_id) != 6:
        return None
    return f"{periodo_id[4:]}/{periodo_id[:4]}"


def rotulo_trimestre(periodo_id):
    """O período da PNAD Contínua é o mês final de um trimestre móvel: '202503' -> 'jan a mar 2025'."""
    if not periodo_id or len(periodo_id) != 6:
        return None
    ano, mes = int(periodo_id[:4]), int(periodo_id[4:])
    inicio = mes - 2
    if inicio >= 1:
        return f"{MESES[inicio - 1]} a {MESES[mes - 1]} {ano}"
    return f"{MESES[inicio + 11]} {ano - 1} a {MESES[mes - 1]} {ano}"


def _get(session, url):
    resposta = session.get(url, timeout=TIMEOUT)
    resposta.raise_for_status()
    return resposta.json()


def _ultimo_periodo(session, agregado):
    periodos = _get(session, f"{BASE_URL}/{agregado}/periodos")
    return max(p["id"] for p in periodos)


def _series(session, agregado, variavel, periodo, localidades):
    """Devolve {id_da_localidade: valor_numerico_ou_None} para o período pedido."""
    url = f"{BASE_URL}/{agregado}/periodos/{periodo}/variaveis/{variavel}?localidades={localidades}"
    dados = _get(session, url)
    saida = {}
    for serie in dados[0]["resultados"][0]["series"]:
        saida[str(serie["localidade"]["id"])] = _numero(serie["serie"].get(periodo))
    return saida


# ---------------------------------------------------------------- indicadores

def _buscar_desemprego(session):
    periodo = _ultimo_periodo(session, "4093")
    por_id = _series(session, "4093", "4099", periodo, "N1[all]|N3[all]")
    valores = {uf: por_id.get(str(info[1])) for uf, info in ESTADOS.items()}
    return {
        "periodo": formatar_periodo(periodo),
        "rotulo": rotulo_trimestre(periodo),
        "brasil": por_id.get("1"),
        "valores": valores,
    }


def _buscar_inflacao(session):
    periodo = _ultimo_periodo(session, "7060")
    por_id = _series(session, "7060", "63", periodo, "N1[all]|N6[all]|N7[all]")
    por_area = {area: por_id.get(loc_id) for area, (_, loc_id) in IPCA_AREAS.items()}
    return {"periodo": formatar_periodo(periodo), "brasil": por_id.get("1"), "por_area": por_area}


def _montar_inflacao(bruto):
    """Junta a resposta do IBGE (se houver) com a amostra local, estado por estado."""
    ao_vivo = bruto or {"periodo": None, "brasil": None, "por_area": {}}
    valores, referencias, amostra = {}, {}, []

    for uf, (_, _, area) in ESTADOS.items():
        nome_area = IPCA_AREAS[area][0]
        valor = ao_vivo["por_area"].get(area)
        if valor is None:
            valor = _numero_br(MOCK_VALORES.get(nome_area))
            if valor is not None:
                amostra.append(uf)
        valores[uf] = valor
        if not nome_area.endswith(f"({uf})"):  # a área de referência fica em outro estado
            referencias[uf] = nome_area

    brasil = ao_vivo["brasil"]
    if brasil is None:
        brasil = _numero_br(MOCK_VALORES.get("Brasil"))
    usou_amostra = bool(amostra) or ao_vivo["brasil"] is None
    return {
        "periodo": ao_vivo["periodo"] if bruto else formatar_periodo(MOCK_PERIODO_ID),
        "brasil": brasil,
        "valores": valores,
        "referencias": referencias,
        "amostra": amostra,
        "periodo_amostra": formatar_periodo(MOCK_PERIODO_ID) if usou_amostra else None,
    }


def _montar_desemprego(bruto):
    if bruto:
        return {**bruto, "disponivel": True}
    return {
        "periodo": None,
        "rotulo": None,
        "brasil": None,
        "valores": {uf: None for uf in ESTADOS},
        "disponivel": False,
    }


def carregar_indicadores():
    """Retorna os indicadores de todos os estados, com cache."""
    em_cache = cache.get(CACHE_KEY)
    if em_cache is not None:
        return em_cache

    falhou = False
    with requests.Session() as session, ThreadPoolExecutor(max_workers=2) as pool:
        tarefas = {
            "desemprego": pool.submit(_buscar_desemprego, session),
            "inflacao": pool.submit(_buscar_inflacao, session),
        }
        brutos = {}
        for nome, tarefa in tarefas.items():
            try:
                brutos[nome] = tarefa.result()
            except (requests.RequestException, KeyError, IndexError, ValueError, TypeError) as erro:
                logger.warning("Falha ao buscar %s no IBGE: %s", nome, erro)
                brutos[nome] = None
                falhou = True

    resultado = {
        "estados": {uf: info[0] for uf, info in ESTADOS.items()},
        "desemprego": _montar_desemprego(brutos["desemprego"]),
        "inflacao": _montar_inflacao(brutos["inflacao"]),
    }
    if resultado["inflacao"]["amostra"]:
        falhou = True
    cache.set(CACHE_KEY, resultado, CACHE_FALHA if falhou else CACHE_OK)
    return resultado
