import fs from 'node:fs';
import path from 'node:path';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { createPinia, setActivePinia } from 'pinia';
import { useUploadStore } from './uploadStore';

vi.mock('../services/api', () => ({
  default: { post: vi.fn(() => Promise.resolve({ data: {} })) },
  mensagemErro: (error, padrao) => padrao,
}));

// As planilhas de docs/ lidas pelo mesmo caminho da tela de upload (SheetJS + validação do uploadStore).
async function processar(nome) {
  const conteudo = fs.readFileSync(path.resolve(process.cwd(), '..', 'docs', nome));
  const store = useUploadStore();
  store.selecionarArquivo(new File([conteudo], nome));
  await store.processarPlanilha();
  return store;
}

describe('planilhas de docs/', () => {
  beforeEach(() => setActivePinia(createPinia()));

  it('planilha_demo_valida: 30 linhas, nenhum erro, pronta para enviar', async () => {
    const store = await processar('planilha_demo_valida.xlsx');

    expect(store.erroArquivo).toBe('');
    expect(store.erros).toEqual([]);
    expect(store.totalRegistros).toBe(30);
    expect(store.podeEnviar).toBe(true);
    expect(new Set(store.dadosTratados.map((c) => c.consultor)).size).toBe(5);
    expect(new Set(store.dadosTratados.flatMap((c) => c.servicos_contratados)).size).toBe(6);
    expect(store.avisos).toEqual([]); // nomes já com maiúsculas certas: nada a padronizar
  });

  it('planilha_teste_valida: passa (só com padronizações)', async () => {
    const store = await processar('planilha_teste_valida.xlsx');

    expect(store.erros).toEqual([]);
    expect(store.totalRegistros).toBe(6);
    expect(store.avisos.length).toBeGreaterThan(0);
  });

  it('planilha_teste_validacao: recusada nas mesmas 16 linhas que o Java', async () => {
    const store = await processar('planilha_teste_validacao.xlsx');
    const linhas = [...new Set(store.erros.map((e) => e.linha))].sort((a, b) => a - b);

    expect(linhas).toEqual([6, 9, 13, 15, 17, 19, 21, 22, 23, 26, 28, 31, 32, 33, 34, 37]);
    expect(store.podeEnviar).toBe(false);
  });
});
