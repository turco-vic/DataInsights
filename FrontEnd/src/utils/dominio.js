// Valores aceitos pelo back-end para os campos de cliente.

export const SEGMENTOS = ['Indústria', 'Comércio', 'Serviços', 'Saúde', 'Educação', 'Tecnologia'];

export const NIVEIS = ['A', 'B', 'C'];

/**
 * E-mail do cliente: a mesma regex do back-end (Regras.EMAIL em BackEnd/.../dto/Regras.java).
 * Exige um ponto no domínio e 2+ caracteres no fim: "contato@empresa" é recusado.
 */
export const PADRAO_EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

/** Tamanhos máximos aceitos pelo back-end (ClienteImportacaoDTO e ClienteDTO). */
export const TAMANHOS_MAXIMOS = {
  codigo_cliente: 20,
  nome_cliente: 150,
  consultor: 120,
  cidade: 100,
};

export const UFS = [
  'AC', 'AL', 'AP', 'AM', 'BA', 'CE', 'DF', 'ES', 'GO', 'MA', 'MT', 'MS', 'MG', 'PA',
  'PB', 'PR', 'PE', 'PI', 'RJ', 'RN', 'RS', 'RO', 'RR', 'SC', 'SP', 'SE', 'TO',
];

export const PAPEIS = {
  admin: { rotulo: 'Administrador', descricao: 'Gerencia usuários, integrações e todas as planilhas da empresa.', cor: 'text-navy' },
  analista: { rotulo: 'Analista', descricao: 'Envia planilhas e mantém clientes, contratos, serviços e insights.', cor: 'text-ocean' },
  leitor: { rotulo: 'Leitor', descricao: 'Visualiza dashboards, clientes e relatórios, sem editar dados.', cor: 'text-sky' },
  consultor: { rotulo: 'Consultor', descricao: 'Consulta a carteira de clientes, sem editar dados.', cor: 'text-sky' },
};

export const EVENTOS = {
  login: 'Login',
  login_falhou: 'Login recusado',
  cadastro: 'Cadastro',
  importacao: 'Importação',
  importacao_recusada: 'Importação recusada',
  planilha_validada: 'Planilha validada',
  cliente_excluido: 'Cliente excluído',
  usuario_criado: 'Usuário criado',
  usuario_excluido: 'Usuário excluído',
  senha_alterada: 'Senha alterada',
  senha_redefinida: 'Senha redefinida',
  insights_gerados: 'Insights gerados',
};

