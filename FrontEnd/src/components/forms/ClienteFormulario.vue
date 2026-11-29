<script setup>
import { reactive } from 'vue';
import { NIVEIS, PADRAO_EMAIL, SEGMENTOS, TAMANHOS_MAXIMOS, UFS } from '../../utils/dominio';
import { botaoPrimario, botaoSecundario, campo, rotulo } from '../../utils/estilos';

const props = defineProps({
  inicial: { type: Object, default: null },
  consultores: { type: Array, default: () => [] },
  salvando: { type: Boolean, default: false },
  erro: { type: String, default: '' },
});
const emit = defineEmits(['salvar', 'cancelar']);

const c = props.inicial || {};
const dados = reactive({
  codigo: c.codigo || '',
  nome: c.nome || '',
  email: c.email || '',
  segmento: c.segmento || '',
  nivel: c.nivel || '',
  faturamentoAnual: c.faturamentoAnual ?? '',
  dataContratacao: c.dataContratacao || '',
  cidade: c.cidade || '',
  uf: c.uf || '',
  consultorId: c.consultor?.id ?? '',
});

// "Hoje" no fuso de quem usa: toISOString() daria a data em UTC, que depois das 21h já é amanhã.
const agora = new Date();
const hoje = [agora.getFullYear(), String(agora.getMonth() + 1).padStart(2, '0'), String(agora.getDate()).padStart(2, '0')].join('-');
// O atributo pattern já é ancorado: tira o ^ e o $ da regex compartilhada com o back-end.
const padraoEmail = PADRAO_EMAIL.source.slice(1, -1);
const ouNulo = (v) => (v === '' || v === null || v === undefined ? null : v);

function enviar() {
  emit('salvar', {
    codigo: dados.codigo.trim().toUpperCase(),
    nome: dados.nome.trim(),
    email: dados.email.trim(),
    segmento: ouNulo(dados.segmento),
    nivel: ouNulo(dados.nivel),
    faturamentoAnual: dados.faturamentoAnual === '' ? null : Number(dados.faturamentoAnual),
    dataContratacao: ouNulo(dados.dataContratacao),
    cidade: ouNulo(dados.cidade.trim()),
    uf: ouNulo(dados.uf),
    consultorId: dados.consultorId === '' ? null : Number(dados.consultorId),
  });
}
</script>

<template>
  <form class="grid gap-4 sm:grid-cols-2" @submit.prevent="enviar">
    <label class="flex flex-col gap-1.5">
      <span :class="rotulo">Código *</span>
      <input v-model="dados.codigo" required :maxlength="TAMANHOS_MAXIMOS.codigo_cliente" pattern="[Cc][Tt][Ii]\d{3,}" title="CTI seguido de números, ex.: CTI001" placeholder="CTI001" :class="campo" />
    </label>
    <label class="flex flex-col gap-1.5">
      <span :class="rotulo">Nome *</span>
      <input v-model="dados.nome" required :maxlength="TAMANHOS_MAXIMOS.nome_cliente" :class="campo" />
    </label>
    <label class="flex flex-col gap-1.5 sm:col-span-2">
      <span :class="rotulo">E-mail *</span>
      <input v-model="dados.email" type="email" required :pattern="padraoEmail" title="Use um e-mail completo, ex.: contato@empresa.com.br" :class="campo" />
    </label>
    <label class="flex flex-col gap-1.5">
      <span :class="rotulo">Segmento *</span>
      <select v-model="dados.segmento" required :class="campo">
        <option value="" disabled>Selecione</option>
        <option v-for="s in SEGMENTOS" :key="s" :value="s">{{ s }}</option>
      </select>
    </label>
    <label class="flex flex-col gap-1.5">
      <span :class="rotulo">Nível *</span>
      <select v-model="dados.nivel" required :class="campo">
        <option value="" disabled>Selecione</option>
        <option v-for="n in NIVEIS" :key="n" :value="n">{{ n }}</option>
      </select>
    </label>
    <label class="flex flex-col gap-1.5">
      <span :class="rotulo">Faturamento anual (R$) *</span>
      <input v-model="dados.faturamentoAnual" type="number" required min="0.01" step="0.01" title="Informe um valor maior que zero" :class="campo" />
    </label>
    <label class="flex flex-col gap-1.5">
      <span :class="rotulo">Data de contratação *</span>
      <input v-model="dados.dataContratacao" type="date" required :max="hoje" title="A data não pode estar no futuro" :class="campo" />
    </label>
    <label class="flex flex-col gap-1.5">
      <span :class="rotulo">Cidade</span>
      <input v-model="dados.cidade" :maxlength="TAMANHOS_MAXIMOS.cidade" :class="campo" />
    </label>
    <label class="flex flex-col gap-1.5">
      <span :class="rotulo">UF</span>
      <select v-model="dados.uf" :class="campo">
        <option value="">—</option>
        <option v-for="u in UFS" :key="u" :value="u">{{ u }}</option>
      </select>
    </label>
    <label class="flex flex-col gap-1.5 sm:col-span-2">
      <span :class="rotulo">Consultor responsável *</span>
      <select v-model="dados.consultorId" required :class="campo">
        <option value="" disabled>{{ consultores.length ? 'Selecione' : 'Cadastre um consultor antes' }}</option>
        <option v-for="co in consultores" :key="co.id" :value="co.id">{{ co.nome }}</option>
      </select>
    </label>

    <p class="text-xs text-navy/55 sm:col-span-2">* Obrigatório, como na planilha. Cidade e UF são opcionais.</p>
    <p v-if="erro" class="text-sm font-medium text-red-700 sm:col-span-2">{{ erro }}</p>
    <div class="flex justify-end gap-3 sm:col-span-2">
      <button type="button" :class="botaoSecundario" @click="emit('cancelar')">Cancelar</button>
      <button type="submit" :disabled="salvando" :class="botaoPrimario">{{ salvando ? 'Salvando…' : 'Salvar' }}</button>
    </div>
  </form>
</template>
