from django.urls import path
from . import views

urlpatterns = [
    path('', views.homepage, name='homepage'),
    path('api/indicadores/', views.indicadores_todos, name='indicadores_todos'),
    path('indicadores/<str:uf>/', views.indicadores_estado, name='indicadores_estado'),
]
