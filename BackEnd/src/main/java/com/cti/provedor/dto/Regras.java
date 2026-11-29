package com.cti.provedor.dto;

/** Regras de formato usadas em mais de um DTO, iguais às do front-end. */
public final class Regras {

    private Regras() {
    }

    /**
     * E-mail do cliente: algo@dominio.ext, sem espaços e com pelo menos 2 caracteres depois do último ponto.
     * É a mesma regex do front (PADRAO_EMAIL em FrontEnd/src/utils/dominio.js): "contato@empresa" é recusado.
     */
    public static final String EMAIL = "^[^\\s@]+@[^\\s@]+\\.[^\\s@]{2,}$";

    public static final String MENSAGEM_EMAIL = "O e-mail não é válido (ex.: contato@empresa.com.br)";
}
