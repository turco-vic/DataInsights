"""Regras de validação do Python iguais às do Java (ClienteImportacaoDTO e ClienteValidacaoService).

Rodar na pasta analytics-python:  python -m pytest -v
"""
from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

PASTA = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PASTA))

import api  # noqa: E402
from limpeza import tratar  # noqa: E402

BASE = {"linha": 2, "codigo_cliente": "CTI001", "nome_cliente": "Empresa", "email": "contato@empresa.com.br",
        "consultor": "Ana Souza", "segmento": "Tecnologia", "nivel_cliente": "A", "faturamento_anual": 1000,
        "servicos_contratados": "Backup", "data_contratacao": "2025-01-15", "cidade": "Campinas", "uf": "SP"}


def erros(*linhas: dict, exigir_email: bool = False) -> list[tuple[int, str, str]]:
    res = tratar(pd.DataFrame(list(linhas)), exigir_email=exigir_email)
    return [(i["linha"], i["campo"], i["erro"]) for i in res.inconsistencias]


def uma(**campos) -> list[tuple[str, str]]:
    return [(c, e) for _, c, e in erros({**BASE, **campos})]


# ---------------------------------------------------------------- regras de uma linha
@pytest.mark.parametrize("campos, esperado", [
    ({"email": "contato@empresa"}, ("email", "O e-mail não é válido (ex.: contato@empresa.com.br)")),
    ({"email": "fabrica delta@gmail.com"}, ("email", "O e-mail não é válido (ex.: contato@empresa.com.br)")),
    ({"email": "a@b.c"}, ("email", "O e-mail não é válido (ex.: contato@empresa.com.br)")),
    ({"email": ""}, ("email", "O e-mail é obrigatório")),
    ({"codigo_cliente": "CTI-014"}, ("codigo_cliente", "O código do cliente deve seguir o padrão CTI001")),
    ({"codigo_cliente": "CTI01"}, ("codigo_cliente", "O código do cliente deve seguir o padrão CTI001")),
    ({"codigo_cliente": "ABC001"}, ("codigo_cliente", "O código do cliente deve seguir o padrão CTI001")),
    ({"codigo_cliente": "CTI" + "1" * 18}, ("codigo_cliente", "O código do cliente deve ter no máximo 20 caracteres")),
    ({"codigo_cliente": None}, ("codigo_cliente", "O código do cliente é obrigatório")),
    ({"nome_cliente": "   "}, ("nome_cliente", "O nome do cliente é obrigatório")),
    ({"nome_cliente": "x" * 151}, ("nome_cliente", "O nome do cliente deve ter no máximo 150 caracteres")),
    ({"consultor": ""}, ("consultor", "O consultor é obrigatório")),
    ({"consultor": "x" * 121}, ("consultor", "O consultor deve ter no máximo 120 caracteres")),
    ({"cidade": "x" * 101}, ("cidade", "A cidade deve ter no máximo 100 caracteres")),
    ({"segmento": "Agronegócio"}, ("segmento", "O segmento deve ser Indústria, Comércio, Serviços, Saúde, Educação ou Tecnologia")),
    ({"segmento": "TI"}, ("segmento", "O segmento deve ser Indústria, Comércio, Serviços, Saúde, Educação ou Tecnologia")),
    ({"nivel_cliente": "D"}, ("nivel_cliente", "O nível deve ser A, B ou C")),
    ({"nivel_cliente": None}, ("nivel_cliente", "O nível do cliente é obrigatório")),
    ({"faturamento_anual": 0}, ("faturamento_anual", "O faturamento anual deve ser maior que zero")),
    ({"faturamento_anual": -5}, ("faturamento_anual", "O faturamento anual deve ser maior que zero")),
    ({"faturamento_anual": ""}, ("faturamento_anual", "O faturamento anual é obrigatório")),
    ({"faturamento_anual": "três milhões"}, ("faturamento_anual", 'Faturamento "três milhões" não é um número.')),
    ({"servicos_contratados": " ; "}, ("servicos_contratados", "Informe pelo menos um serviço contratado")),
    ({"data_contratacao": None}, ("data_contratacao", "A data de contratação é obrigatória")),
    ({"data_contratacao": "31/02/2026"}, ("data_contratacao", 'Data "31/02/2026" inválida. Use DD/MM/AAAA.')),
    ({"data_contratacao": "2030-03-15"}, ("data_contratacao", "A data de contratação não pode estar no futuro")),
    ({"uf": "XX"}, ("uf", "A UF deve ser a sigla de um estado brasileiro (ex.: SP)")),
    ({"uf": "São Paulo"}, ("uf", "A UF deve ser a sigla de um estado brasileiro (ex.: SP)")),
])
def test_regra_recusa_com_a_mensagem_do_java(campos, esperado):
    assert uma(**campos) == [esperado]


@pytest.mark.parametrize("campos", [
    {"cidade": None, "uf": None},          # cidade e UF são opcionais no Java
    {"cidade": "", "uf": ""},
    {"uf": "sp"},                          # o Java padroniza para maiúsculas
    {"codigo_cliente": " cti001 "},
    {"email": "  Contato@Empresa.COM.br "},
    {"segmento": "IND."}, {"segmento": "comercio"}, {"segmento": "SERVIÇOS"}, {"segmento": "saude"},
    {"segmento": "Educacao"}, {"segmento": "TECNOLOGIA"},
    {"nivel_cliente": "b"},
    {"consultor": "JOÃO McDonald"},        # nome do consultor fica como veio
    {"servicos_contratados": "internet dedicada; Link VIP"},
    {"servicos_contratados": ["Backup", "Cloud"]},
    {"data_contratacao": "15/01/2025"},
    {"data_contratacao": date.today().isoformat()},
    {"faturamento_anual": "R$ 1.850.000,50"},
    {"faturamento_anual": 0.01},
])
def test_o_que_o_java_aceita_o_python_tambem_aceita(campos):
    assert uma(**campos) == []


def test_data_de_amanha_e_recusada():
    amanha = (date.today() + timedelta(days=2)).isoformat()
    assert uma(data_contratacao=amanha) == [("data_contratacao", "A data de contratação não pode estar no futuro")]


# ---------------------------------------------------------------- regras do lote
def test_codigo_e_email_repetidos_apontam_a_primeira_linha():
    resultado = erros(BASE, {**BASE, "linha": 3, "email": "CONTATO@empresa.com.br"},
                      {**BASE, "linha": 4, "codigo_cliente": "cti001", "email": "outro@empresa.com.br"})
    assert resultado == [
        (3, "codigo_cliente", "O código CTI001 já aparece na linha 2"),
        (3, "email", "O e-mail contato@empresa.com.br já aparece na linha 2"),
        (4, "codigo_cliente", "O código CTI001 já aparece na linha 2"),
    ]


def test_repetido_sem_numero_de_linha_usa_a_posicao():
    sem_linha = {k: v for k, v in BASE.items() if k != "linha"}
    assert erros(sem_linha, sem_linha)[0][:2] == (3, "codigo_cliente")


# ---------------------------------------------------------------- e-mail no POST /etl
def test_etl_do_java_sem_email_nao_e_recusado():
    # PythonEtlService não envia a coluna email: exigir o e-mail derrubaria todo lote real.
    sem_email = {k: v for k, v in BASE.items() if k != "email"}
    res = tratar(pd.DataFrame([sem_email, {**sem_email, "linha": 3, "codigo_cliente": "CTI002"}]))
    assert res.inconsistencias == []
    assert len(res.tratado) == 2


def test_email_que_vem_no_etl_e_validado():
    assert uma(email="contato@empresa") == [("email", "O e-mail não é válido (ex.: contato@empresa.com.br)")]


def test_testar_exige_email():
    sem_email = {k: v for k, v in BASE.items() if k != "email"}
    assert erros(sem_email, exigir_email=True) == [(2, "email", "O e-mail é obrigatório")]


def test_linhas_recusadas_nao_entram_no_calculo_do_etl():
    sem_email = {k: v for k, v in BASE.items() if k != "email"}
    res = tratar(pd.DataFrame([sem_email, {**sem_email, "linha": 3, "codigo_cliente": "CTI002", "uf": "XX"}]))
    assert list(res.tratado["codigo_cliente"]) == ["CTI001"]
    assert list(res.rejeitadas["linha"]) == [3]
    assert res.rejeitadas["motivo"].iloc[0] == "uf: A UF deve ser a sigla de um estado brasileiro (ex.: SP)"


# ---------------------------------------------------------------- API (/testar e /docs)
cliente = TestClient(api.app)


def exemplos(rota: str) -> dict:
    corpo = cliente.get("/openapi.json").json()["paths"][rota]["post"]["requestBody"]
    return corpo["content"]["application/json"]["examples"]


def test_testar_exemplo_valido_devolve_estatisticas():
    r = cliente.post("/testar", json=exemplos("/testar")["valido"]["value"])
    assert r.status_code == 200, r.text
    assert r.json()["resumo"]["totalClientes"] == 2


def test_testar_exemplo_invalido_recusa_tudo_e_lista_os_problemas():
    r = cliente.post("/testar", json=exemplos("/testar")["invalido"]["value"])
    assert r.status_code == 422
    detalhe = r.json()["detail"]
    linhas = sorted({i["linha"] for i in detalhe["inconsistencias"]})
    assert linhas == [3, 4, 5, 6, 7, 8, 9, 10, 11]  # a linha 2 é a única válida
    assert detalhe["mensagem"].startswith(f"A planilha tem {len(detalhe['inconsistencias'])} inconsistência(s).")
    assert set(detalhe["inconsistencias"][0]) == {"linha", "codigoCliente", "campo", "erro"}


def test_testar_com_a_amostra_do_readme():
    amostra = json.loads((PASTA / "amostras" / "clientes.json").read_text(encoding="utf-8"))
    r = cliente.post("/testar", json=amostra)
    assert r.status_code == 200, r.text
    assert r.json()["resumo"]["media"] == 1135000.0


def test_testar_lista_vazia():
    assert cliente.post("/testar", json=[]).status_code == 422


def test_exemplos_do_etl_seguem_o_formato_do_java():
    ex = exemplos("/etl")
    valido = tratar(pd.DataFrame(ex["valido"]["value"]["linhas"]))
    assert valido.inconsistencias == []
    invalido = tratar(pd.DataFrame(ex["invalido"]["value"]["linhas"]))
    assert {(i["linha"], i["campo"]) for i in invalido.inconsistencias} == {(3, "uf"), (3, "data_contratacao")}
