from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET

from .ibge import ESTADOS, carregar_indicadores


def _pct(valor, casas):
    """6.8 -> '6,8%'"""
    if valor is None:
        return "Dados indisponíveis"
    return f"{valor:.{casas}f}".replace(".", ",") + "%"


def homepage(request):
    return render(request, "main.html")


@require_GET
def indicadores_todos(request):
    """Todos os estados de uma vez. É o que alimenta o mapa e o ranking."""
    return JsonResponse(carregar_indicadores())


@require_GET
def indicadores_estado(request, uf):
    """Um estado só. Mantém os campos de texto da primeira versão e acrescenta os números."""
    uf = uf.upper()
    if uf not in ESTADOS:
        return JsonResponse({"erro": "UF inválida"}, status=404)

    dados = carregar_indicadores()
    desemprego, inflacao = dados["desemprego"], dados["inflacao"]
    return JsonResponse({
        "uf": uf,
        "nome": dados["estados"][uf],
        "desemprego": _pct(desemprego["valores"][uf], 1),
        "inflacao": _pct(inflacao["valores"][uf], 2),
        "desemprego_valor": desemprego["valores"][uf],
        "inflacao_valor": inflacao["valores"][uf],
        "periodo_desemprego": desemprego["periodo"] or "N/D",
        "periodo_inflacao": inflacao["periodo"] or "N/D",
        "referencia_inflacao": inflacao["referencias"].get(uf),
        "inflacao_de_amostra": uf in inflacao["amostra"],
    })
