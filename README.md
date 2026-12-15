# 🗺️ Mapa Interativo de Indicadores Econômicos do Brasil

Este projeto é uma aplicação web que apresenta uma visualização interativa dos principais indicadores econômicos, como **inflação** e **taxa de desemprego**, para cada estado do Brasil. O objetivo é oferecer uma interface clara e dinâmica para que o usuário possa explorar e entender as nuances econômicas regionais do país de forma simples e direta.

Originalmente concebido como um trabalho acadêmico para a manipulação de dados via API, o projeto evoluiu para uma aplicação web completa, utilizando o Django para gerenciar o backend e fornecer os dados a um frontend moderno e responsivo.

## Funcionalidades

* **Mapa em escala de cor:** cada estado é pintado conforme o indicador escolhido (desemprego ou inflação), com legenda e marcador da média do Brasil.
* **Painel do estado:** mostra os dois indicadores e a diferença em relação ao Brasil.
* **Ranking:** lista dos 27 estados, ligada ao mapa (passar o mouse ou clicar em um destaca o outro).
* **Teclado e links:** os estados podem ser escolhidos com Tab e Enter, e o endereço guarda a seleção (`/#RJ`).

## Tecnologias

* **Backend:** Python e Django. A busca no IBGE fica em `api/ibge.py`, com cache de 1 hora.
* **Frontend:** HTML, CSS e JavaScript puro, fonte Archivo hospedada localmente.

### Rotas

* `GET /api/indicadores/`: todos os estados de uma vez (usada pelo mapa).
* `GET /indicadores/<UF>/`: um estado só.

### Testes

```
python manage.py test api
```

## 🚀 Como Executar

1.  Clone este repositório para a sua máquina local.
2.  Navegue até a pasta raiz do projeto.
3.  Execute o arquivo de script `start_site.bat`
4.  O script irá:
    * Criar um ambiente virtual (`venv`).
    * Ativar o ambiente.
    * Instalar todas as dependências listadas no `requirements.txt`.
    * Iniciar o servidor Django.
5.  Após alguns segundos, o seu navegador padrão será aberto automaticamente na página do projeto: `http://127.0.0.1:8000/`.

## Fonte dos Dados

Os dados vêm da API de agregados do IBGE (SIDRA): taxa de desocupação (tabela 4093) e IPCA mensal (tabela 7060). O IPCA é medido em 16 áreas, então cada estado usa a área mais próxima, e o painel avisa quando for outra. Se o IBGE estiver fora do ar, a inflação usa a amostra de março/2025 em `data/` e a página avisa.
