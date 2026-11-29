package com.cti.provedor.dto;

import java.math.BigDecimal;
import java.time.LocalDate;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.PastOrPresent;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Positive;
import jakarta.validation.constraints.Size;
import lombok.Getter;
import lombok.Setter;

/**
 * Cadastro manual de cliente. Exige os mesmos campos da planilha (ClienteImportacaoDTO), para que um
 * cliente digitado na tela nunca fique com menos dados do que um importado. Só cidade e UF são opcionais.
 */
@Getter
@Setter
public class ClienteDTO {

    @NotBlank(message = "O código do cliente é obrigatório")
    @Size(max = 20, message = "O código do cliente deve ter no máximo 20 caracteres")
    @Pattern(regexp = "CTI\\d{3,}", message = "O código do cliente deve seguir o padrão CTI001")
    private String codigo;

    @NotBlank(message = "O nome do cliente é obrigatório")
    @Size(max = 150, message = "O nome do cliente deve ter no máximo 150 caracteres")
    private String nome;

    @NotBlank(message = "O e-mail é obrigatório")
    @Pattern(regexp = Regras.EMAIL, message = Regras.MENSAGEM_EMAIL)
    private String email;

    @NotBlank(message = "O segmento é obrigatório")
    @Pattern(regexp = "Indústria|Comércio|Serviços|Saúde|Educação|Tecnologia",
            message = "O segmento deve ser Indústria, Comércio, Serviços, Saúde, Educação ou Tecnologia")
    private String segmento;

    @NotBlank(message = "O nível do cliente é obrigatório")
    @Pattern(regexp = "[ABC]", message = "O nível deve ser A, B ou C")
    private String nivel;

    @NotNull(message = "O faturamento anual é obrigatório")
    @Positive(message = "O faturamento anual deve ser maior que zero")
    private BigDecimal faturamentoAnual;

    @NotNull(message = "A data de contratação é obrigatória")
    @PastOrPresent(message = "A data de contratação não pode estar no futuro")
    private LocalDate dataContratacao;

    @Size(max = 100, message = "A cidade deve ter no máximo 100 caracteres")
    private String cidade;

    @Pattern(
            regexp = "AC|AL|AP|AM|BA|CE|DF|ES|GO|MA|MT|MS|MG|PA|PB|PR|PE|PI|RJ|RN|RS|RO|RR|SC|SP|SE|TO",
            message = "A UF deve ser a sigla de um estado brasileiro (ex.: SP)")
    private String uf;

    @NotNull(message = "O consultor responsável é obrigatório")
    private Long consultorId;
}
