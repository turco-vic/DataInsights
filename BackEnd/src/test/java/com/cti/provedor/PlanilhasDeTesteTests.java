package com.cti.provedor;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.InputStream;
import java.math.BigDecimal;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import java.util.stream.Collectors;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

import javax.xml.parsers.DocumentBuilderFactory;

import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.mockito.Mockito;
import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.NodeList;

import com.cti.provedor.dto.ClienteImportacaoDTO;
import com.cti.provedor.dto.InconsistenciaDTO;
import com.cti.provedor.exception.PlanilhaInconsistenteException;
import com.cti.provedor.repository.ClienteRepository;
import com.cti.provedor.service.ClienteValidacaoService;

import jakarta.validation.Validation;
import jakarta.validation.Validator;

/**
 * As planilhas de docs/ passam pelo mesmo validador da importação (ClienteValidacaoService), sem banco:
 * o repositório é um mock que responde "nenhum e-mail cadastrado". Cada linha vira o JSON que o front
 * envia: número ou data que não dá para ler vai como vazio, como faz o uploadStore.
 */
class PlanilhasDeTesteTests {

    private static final Path DOCS = Path.of("..", "docs");
    private static final DateTimeFormatter DATA_BR = DateTimeFormatter.ofPattern("dd/MM/uuuu")
            .withResolverStyle(ResolverStyle.STRICT);

    private static ClienteValidacaoService validacao;

    @BeforeAll
    static void montarValidador() {
        Validator validator = Validation.buildDefaultValidatorFactory().getValidator();
        validacao = new ClienteValidacaoService(validator, Mockito.mock(ClienteRepository.class));
    }

    @Test
    void planilhaDemoPassaInteiraENaoMudaOsNomes() throws Exception {
        List<ClienteImportacaoDTO> linhas = ler("planilha_demo_valida.xlsx");
        List<ClienteImportacaoDTO> preparados = validacao.validarEPreparar(linhas);

        assertEquals(30, preparados.size());
        Set<String> consultores = preparados.stream().map(ClienteImportacaoDTO::getConsultor).collect(Collectors.toSet());
        Set<String> servicos = preparados.stream().flatMap(c -> c.getServicosContratados().stream()).collect(Collectors.toSet());
        assertEquals(Set.of("Ana Souza", "Carlos Lima", "Marcos Reis", "Carla Mendes", "Juliana Prado"), consultores);
        assertEquals(Set.of("Internet Dedicada", "Link Empresarial", "Firewall", "Backup", "MPLS", "Cloud"), servicos);
        for (int i = 0; i < linhas.size(); i++) {
            assertEquals(linhas.get(i).getNomeCliente(), preparados.get(i).getNomeCliente(), "nome já vem certo");
            assertEquals(linhas.get(i).getEmail(), preparados.get(i).getEmail(), "e-mail já vem certo");
        }
        assertEquals(30, preparados.stream().map(ClienteImportacaoDTO::getEmail).distinct().count());
    }

    @Test
    void planilhaTesteValidaPassa() throws Exception {
        assertEquals(6, validacao.validarEPreparar(ler("planilha_teste_valida.xlsx")).size());
    }

    @Test
    void planilhaTesteValidacaoContinuaRecusadaNasMesmasLinhas() throws Exception {
        PlanilhaInconsistenteException erro = assertThrows(PlanilhaInconsistenteException.class,
                () -> validacao.validarEPreparar(ler("planilha_teste_validacao.xlsx")));

        Set<Integer> linhas = erro.getInconsistencias().stream().map(InconsistenciaDTO::linha)
                .collect(Collectors.toCollection(TreeSet::new));
        assertEquals(new TreeSet<>(List.of(6, 9, 13, 15, 17, 19, 21, 22, 23, 26, 28, 31, 32, 33, 34, 37)), linhas);
        // A regex única de e-mail: "contato@clinicabemestar" (sem ponto no domínio) é recusado no Java também.
        assertTrue(erro.getInconsistencias().stream().anyMatch(i -> i.linha() == 6 && "email".equals(i.campo())));
    }

    /** Lê a primeira aba e monta o DTO de cada linha, como o front faz antes do POST /api/importacoes. */
    private static List<ClienteImportacaoDTO> ler(String arquivo) throws Exception {
        List<ClienteImportacaoDTO> clientes = new ArrayList<>();
        List<Map<String, String>> linhas = lerAba(DOCS.resolve(arquivo));
        Map<String, String> cabecalho = linhas.get(0);
        for (int i = 1; i < linhas.size(); i++) {
            Map<String, String> celulas = new HashMap<>();
            linhas.get(i).forEach((coluna, valor) -> celulas.put(cabecalho.get(coluna), valor));
            ClienteImportacaoDTO c = new ClienteImportacaoDTO();
            c.setLinha(Integer.valueOf(celulas.get("__linha")));
            c.setCodigoCliente(celulas.get("codigo_cliente"));
            c.setNomeCliente(celulas.get("nome_cliente"));
            c.setEmail(celulas.get("email"));
            c.setConsultor(celulas.get("consultor"));
            c.setSegmento(celulas.get("segmento"));
            c.setNivelCliente(celulas.get("nivel_cliente"));
            c.setFaturamentoAnual(numero(celulas.get("faturamento_anual")));
            String servicos = celulas.get("servicos_contratados");
            c.setServicosContratados(servicos == null || servicos.isBlank() ? null : List.of(servicos));
            c.setDataContratacao(data(celulas.get("data_contratacao")));
            c.setCidade(celulas.get("cidade"));
            c.setUf(celulas.get("uf"));
            clientes.add(c);
        }
        return clientes;
    }

    private static BigDecimal numero(String texto) {
        try {
            return texto == null ? null : new BigDecimal(texto.trim());
        } catch (NumberFormatException e) {
            return null; // "três milhões": o front marca a linha e manda vazio
        }
    }

    private static LocalDate data(String texto) {
        if (texto == null || texto.isBlank()) {
            return null;
        }
        try {
            // Célula de data do Excel vem como "2025-01-15T12:00:00.000Z"; texto, como "15/01/2025".
            return texto.length() >= 10 && texto.charAt(4) == '-'
                    ? LocalDate.parse(texto.substring(0, 10))
                    : LocalDate.parse(texto.trim(), DATA_BR);
        } catch (DateTimeParseException e) {
            return null; // "31/02/2026" não existe
        }
    }

    /** Cada linha como {coluna (A, B...) → texto}; a chave "__linha" guarda o número da linha. */
    private static List<Map<String, String>> lerAba(Path caminho) throws Exception {
        assertTrue(Files.exists(caminho), "planilha não encontrada: " + caminho.toAbsolutePath());
        try (ZipFile zip = new ZipFile(caminho.toFile())) {
            List<String> compartilhadas = new ArrayList<>();
            ZipEntry sst = zip.getEntry("xl/sharedStrings.xml");
            if (sst != null) {
                NodeList itens = xml(zip, sst).getElementsByTagName("si");
                for (int i = 0; i < itens.getLength(); i++) {
                    compartilhadas.add(itens.item(i).getTextContent());
                }
            }
            NodeList rows = xml(zip, zip.getEntry("xl/worksheets/sheet1.xml")).getElementsByTagName("row");
            List<Map<String, String>> linhas = new ArrayList<>();
            for (int r = 0; r < rows.getLength(); r++) {
                Element row = (Element) rows.item(r);
                Map<String, String> celulas = new HashMap<>();
                celulas.put("__linha", row.getAttribute("r"));
                NodeList cs = row.getElementsByTagName("c");
                for (int i = 0; i < cs.getLength(); i++) {
                    Element c = (Element) cs.item(i);
                    String coluna = c.getAttribute("r").replaceAll("\\d", "");
                    String tipo = c.getAttribute("t");
                    NodeList v = c.getElementsByTagName("v");
                    String valor;
                    if ("inlineStr".equals(tipo)) {
                        valor = c.getTextContent();
                    } else if (v.getLength() == 0) {
                        valor = null;
                    } else if ("s".equals(tipo)) {
                        valor = compartilhadas.get(Integer.parseInt(v.item(0).getTextContent()));
                    } else {
                        valor = v.item(0).getTextContent();
                    }
                    celulas.put(coluna, valor);
                }
                linhas.add(celulas);
            }
            // O cabeçalho mapeia coluna → nome; a coluna "__linha" mapeia para ela mesma.
            linhas.get(0).put("__linha", "__linha");
            return linhas;
        }
    }

    private static Document xml(ZipFile zip, ZipEntry entrada) throws Exception {
        try (InputStream in = zip.getInputStream(entrada)) {
            DocumentBuilderFactory fabrica = DocumentBuilderFactory.newInstance();
            fabrica.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
            return fabrica.newDocumentBuilder().parse(in);
        }
    }
}
