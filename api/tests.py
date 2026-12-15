from unittest.mock import patch

import requests
from django.core.cache import cache
from django.test import SimpleTestCase

from . import ibge


def serie(loc_id, periodo, valor):
    return {"localidade": {"id": loc_id}, "serie": {periodo: valor}}


def resposta_ibge(series):
    return [{"resultados": [{"series": series}]}]


class FakeResponse:
    def __init__(self, dados):
        self._dados = dados

    def raise_for_status(self):
        pass

    def json(self):
        return self._dados


def ibge_ok(url, timeout=None):
    """Imita as respostas do IBGE com o formato real da API."""
    if url.endswith("/4093/periodos"):
        return FakeResponse([{"id": "202412"}, {"id": "202503"}, {"id": "202501"}])
    if url.endswith("/7060/periodos"):
        return FakeResponse([{"id": "202503"}, {"id": "202504"}])
    if "/4093/periodos/202503/" in url:
        series = [serie("1", "202503", "6.8")]
        series += [serie(str(info[1]), "202503", "7.5") for info in ibge.ESTADOS.values()]
        series[1 + list(ibge.ESTADOS).index("RJ")] = serie("33", "202503", "8.1")
        series[1 + list(ibge.ESTADOS).index("SC")] = serie("42", "202503", "...")
        return FakeResponse(resposta_ibge(series))
    if "/7060/periodos/202504/" in url:
        series = [serie("1", "202504", "0.43")]
        series += [serie(loc, "202504", "0.30") for _, loc in ibge.IPCA_AREAS.values()]
        series[1 + list(ibge.IPCA_AREAS).index("sao_paulo")] = serie("3501", "202504", "0.71")
        return FakeResponse(resposta_ibge(series))
    raise AssertionError(f"URL inesperada: {url}")


class ConversaoTests(SimpleTestCase):
    def test_numero(self):
        self.assertEqual(ibge._numero("6.8"), 6.8)
        self.assertEqual(ibge._numero("0,53"), 0.53)
        self.assertIsNone(ibge._numero("..."))
        self.assertIsNone(ibge._numero(None))

    def test_periodos(self):
        self.assertEqual(ibge.formatar_periodo("202503"), "03/2025")
        self.assertIsNone(ibge.formatar_periodo("x"))
        self.assertEqual(ibge.rotulo_trimestre("202503"), "jan a mar 2025")
        self.assertEqual(ibge.rotulo_trimestre("202501"), "nov 2024 a jan 2025")

    def test_todos_os_estados_tem_area_do_ipca(self):
        self.assertEqual(len(ibge.ESTADOS), 27)
        for uf, (_, _, area) in ibge.ESTADOS.items():
            self.assertIn(area, ibge.IPCA_AREAS, uf)

    def test_amostra_cobre_todas_as_areas(self):
        for nome, _ in ibge.IPCA_AREAS.values():
            self.assertIn(nome, ibge.MOCK_VALORES)


class IndicadoresTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    def test_dados_do_ibge(self):
        with patch("requests.Session.get", side_effect=lambda url, timeout=None: ibge_ok(url)):
            r = self.client.get("/api/indicadores/")
        self.assertEqual(r.status_code, 200)
        d = r.json()
        self.assertEqual(d["desemprego"]["periodo"], "03/2025")
        self.assertEqual(d["desemprego"]["brasil"], 6.8)
        self.assertEqual(d["desemprego"]["valores"]["RJ"], 8.1)
        self.assertIsNone(d["desemprego"]["valores"]["SC"])  # "..." não vira texto
        self.assertEqual(d["inflacao"]["periodo"], "04/2025")
        self.assertEqual(d["inflacao"]["valores"]["SP"], 0.71)
        self.assertEqual(d["inflacao"]["amostra"], [])
        self.assertEqual(d["inflacao"]["referencias"]["SC"], "Curitiba (PR)")
        self.assertNotIn("SP", d["inflacao"]["referencias"])

    def test_ibge_fora_do_ar_usa_amostra_so_para_inflacao(self):
        with patch("requests.Session.get", side_effect=requests.ConnectionError("sem rede")):
            d = self.client.get("/api/indicadores/").json()
        self.assertFalse(d["desemprego"]["disponivel"])
        self.assertTrue(all(v is None for v in d["desemprego"]["valores"].values()))
        self.assertEqual(d["inflacao"]["periodo"], "03/2025")
        self.assertEqual(d["inflacao"]["valores"]["SP"], 0.71)
        self.assertEqual(len(d["inflacao"]["amostra"]), 27)
        self.assertEqual(d["inflacao"]["periodo_amostra"], "03/2025")

    def test_resposta_do_ibge_em_formato_inesperado_nao_derruba(self):
        with patch("requests.Session.get", return_value=FakeResponse([])):
            r = self.client.get("/api/indicadores/")
        self.assertEqual(r.status_code, 200)

    def test_cache_evita_nova_consulta(self):
        with patch("requests.Session.get", side_effect=lambda url, timeout=None: ibge_ok(url)) as get:
            self.client.get("/api/indicadores/")
            chamadas = get.call_count
            self.client.get("/api/indicadores/")
        self.assertEqual(get.call_count, chamadas)

    def test_endpoint_de_um_estado(self):
        with patch("requests.Session.get", side_effect=lambda url, timeout=None: ibge_ok(url)):
            d = self.client.get("/indicadores/rj/").json()
        self.assertEqual(d["uf"], "RJ")
        self.assertEqual(d["nome"], "Rio de Janeiro")
        self.assertEqual(d["desemprego"], "8,1%")
        self.assertEqual(d["inflacao"], "0,30%")
        self.assertEqual(d["periodo_desemprego"], "03/2025")

    def test_uf_invalida(self):
        self.assertEqual(self.client.get("/indicadores/XX/").status_code, 404)

    def test_pagina_inicial(self):
        self.assertEqual(self.client.get("/").status_code, 200)
