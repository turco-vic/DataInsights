"""Testes da limpeza (sem banco): planilhas de docs/ e as regras de nomes e faturamento.

Rodar na pasta analytics-python:  python -m pytest -v
"""
from __future__ import annotations

import sys
import unittest
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

import pandas as pd

PASTA = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PASTA))

from analise import calcular  # noqa: E402
from limpeza import tratar  # noqa: E402

DOCS = PASTA.parent / "docs"
NS = {"x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def ler_xlsx(caminho: Path) -> list[dict]:
    """Lê a primeira aba de um .xlsx só com a biblioteca padrão (sem openpyxl)."""
    with zipfile.ZipFile(caminho) as z:
        compartilhadas = []
        if "xl/sharedStrings.xml" in z.namelist():
            raiz = ET.fromstring(z.read("xl/sharedStrings.xml"))
            compartilhadas = ["".join(t.text or "" for t in si.iter(f"{{{NS['x']}}}t")) for si in raiz.findall("x:si", NS)]
        folha = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
    linhas = []
    for row in folha.find("x:sheetData", NS).findall("x:row", NS):
        valores = {}
        for c in row.findall("x:c", NS):
            coluna = "".join(ch for ch in c.get("r") if ch.isalpha())
            tipo, v = c.get("t"), c.find("x:v", NS)
            if tipo == "inlineStr":
                valor = "".join(t.text or "" for t in c.iter(f"{{{NS['x']}}}t"))
            elif v is None:
                valor = None
            elif tipo == "s":
                valor = compartilhadas[int(v.text)]
            elif tipo in ("str", "d"):
                valor = v.text or ""
            else:
                valor = float(v.text) if "." in v.text else int(v.text)
            valores[coluna] = valor
        linhas.append((int(row.get("r")), valores))
    cabecalho = linhas[0][1]
    return [{"linha": n, **{cabecalho[col]: val for col, val in vals.items()}} for n, vals in linhas[1:]]


def como_o_java_envia(linha: dict) -> dict:
    """Formato do POST /etl (PythonEtlService.linhas): data AAAA-MM-DD e serviços em texto com ';'."""
    data = linha.get("data_contratacao")
    if isinstance(data, str) and len(data) >= 10 and data[4] == "-":
        data = data[:10]  # "2025-01-15T12:00:00.000Z" -> "2025-01-15"
    return {**linha, "data_contratacao": data}


def como_o_java_chama_o_etl(linha: dict) -> dict:
    """Corpo real do POST /etl (PythonEtlService.linhas): sem a coluna email; cidade e UF vazias viram null."""
    sem_email = {k: v for k, v in como_o_java_envia(linha).items() if k != "email"}
    return {**sem_email, "cidade": linha.get("cidade") or None, "uf": linha.get("uf") or None}


def tratar_planilha(nome: str):
    linhas = [como_o_java_envia(l) for l in ler_xlsx(DOCS / nome)]
    return linhas, tratar(pd.DataFrame(linhas))


# Linhas que o front (planilhasDeTeste.test.js) e o Java (PlanilhasDeTesteTests) barram na planilha de validação.
LINHAS_RECUSADAS_PELO_JAVA = [6, 9, 13, 15, 17, 19, 21, 22, 23, 26, 28, 31, 32, 33, 34, 37]


class PlanilhaDemoTest(unittest.TestCase):
    def test_demo_passa_inteira_na_limpeza(self):
        linhas, res = tratar_planilha("planilha_demo_valida.xlsx")
        self.assertEqual(len(linhas), 30)
        self.assertEqual(len(res.rejeitadas), 0, res.rejeitadas.to_dict("records"))
        self.assertEqual(len(res.tratado), 30)

    def test_demo_mantem_os_nomes_como_o_java_grava(self):
        linhas, res = tratar_planilha("planilha_demo_valida.xlsx")
        self.assertEqual(sorted(res.tratado["consultor"].unique()), sorted({l["consultor"] for l in linhas}))
        servicos_planilha = {s for l in linhas for s in l["servicos_contratados"].split(";")}
        servicos_tratados = {s for lista in res.tratado["servicos"] for s in lista}
        self.assertEqual(servicos_tratados, servicos_planilha)
        self.assertEqual(len(servicos_planilha), 6)
        self.assertEqual(len({l["consultor"] for l in linhas}), 5)

    def test_analise_da_demo_usa_os_mesmos_nomes(self):
        linhas, res = tratar_planilha("planilha_demo_valida.xlsx")
        payload = calcular(res, len(linhas))
        self.assertEqual(payload["resumo"]["totalClientes"], 30)
        self.assertEqual({c["consultor"] for c in payload["porConsultor"]}, {l["consultor"] for l in linhas})

    def test_planilha_teste_valida_passa(self):
        linhas, res = tratar_planilha("planilha_teste_valida.xlsx")
        self.assertEqual(len(res.rejeitadas), 0, res.rejeitadas.to_dict("records"))
        self.assertEqual(len(res.tratado), len(linhas))

    def test_demo_insights_passa_inteira(self):
        linhas, res = tratar_planilha("planilha_demo_insights.xlsx")
        self.assertEqual(res.inconsistencias, [])
        self.assertEqual(len(res.tratado), len(linhas))

    def test_planilhas_validas_no_formato_do_etl_do_java(self):
        # O Java não envia e-mail e manda cidade/UF vazias como null: nada disso pode ser recusado.
        for nome in ("planilha_demo_valida.xlsx", "planilha_demo_insights.xlsx", "planilha_teste_valida.xlsx"):
            with self.subTest(planilha=nome):
                linhas = [como_o_java_chama_o_etl(l) for l in ler_xlsx(DOCS / nome)]
                res = tratar(pd.DataFrame(linhas))
                self.assertEqual(res.inconsistencias, [])
                self.assertEqual(len(res.tratado), len(linhas))


class PlanilhaTesteValidacaoTest(unittest.TestCase):
    def test_recusa_as_mesmas_16_linhas_do_java_e_do_front(self):
        linhas, res = tratar_planilha("planilha_teste_validacao.xlsx")
        self.assertEqual(len(linhas), 36)
        self.assertEqual(sorted(res.rejeitadas["linha"]), LINHAS_RECUSADAS_PELO_JAVA)
        self.assertEqual(len(res.tratado), 36 - 16)

    def test_cada_linha_recusada_pelo_motivo_certo(self):
        _, res = tratar_planilha("planilha_teste_validacao.xlsx")
        campos = {(i["linha"], i["campo"]) for i in res.inconsistencias}
        esperado = {
            (6, "email"), (9, "nivel_cliente"), (13, "email"), (15, "codigo_cliente"),
            (17, "faturamento_anual"), (19, "faturamento_anual"), (21, "email"), (22, "data_contratacao"),
            (23, "uf"), (26, "data_contratacao"), (28, "segmento"), (31, "nome_cliente"),
            (32, "faturamento_anual"), (33, "servicos_contratados"), (34, "consultor"), (37, "codigo_cliente"),
        }
        self.assertEqual(campos, esperado)
        mensagens = {(i["linha"], i["erro"]) for i in res.inconsistencias}
        self.assertIn((21, "O e-mail contato@faculdadehorizonte.com.br já aparece na linha 20"), mensagens)
        self.assertIn((37, "O código CTI035 já aparece na linha 36"), mensagens)
        self.assertIn((23, "A UF deve ser a sigla de um estado brasileiro (ex.: SP)"), mensagens)


class RegrasDaLimpezaTest(unittest.TestCase):
    def linha(self, **campos):
        base = {"linha": 2, "codigo_cliente": "CTI001", "nome_cliente": "Empresa", "consultor": "Ana Souza",
                "segmento": "Tecnologia", "nivel_cliente": "A", "faturamento_anual": 1000,
                "servicos_contratados": "Backup", "data_contratacao": "2025-01-15", "cidade": "Campinas", "uf": "SP"}
        return {**base, **campos}

    def test_faturamento_zero_e_recusado(self):
        res = tratar(pd.DataFrame([self.linha(faturamento_anual=0), self.linha(linha=3, codigo_cliente="CTI002")]))
        self.assertEqual(list(res.rejeitadas["linha"]), [2])
        self.assertIn("faturamento_anual: O faturamento anual deve ser maior que zero", res.rejeitadas["motivo"].iloc[0])

    def test_nao_reescreve_consultor_nem_servico(self):
        # O Java mantém texto com maiúsculas e minúsculas misturadas; o Python não pode trocar.
        res = tratar(pd.DataFrame([self.linha(consultor="João McDonald",
                                              servicos_contratados="internet dedicada; Link VIP")]))
        self.assertEqual(res.tratado["consultor"].iloc[0], "João McDonald")
        self.assertEqual(res.tratado["servicos"].iloc[0], ["internet dedicada", "Link VIP"])


if __name__ == "__main__":
    unittest.main()
