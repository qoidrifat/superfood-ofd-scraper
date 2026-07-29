<script>
  import { onMount } from 'svelte';
  import DataTable from '../components/DataTable.svelte';
  import Pagination from '../components/Pagination.svelte';
  import { fetchPromotions } from '../lib/api.js';
  import { apiKey, globalError } from '../lib/stores.js';

  let rows = [];
  let loading = true;
  let total = 0;
  let limit = 100;
  let offset = 0;
  let filterPlatform = '';
  let debounceTimer;

  const platforms = ['', 'gofood', 'grabfood', 'shopeefood'];

  $: if ($apiKey) {
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(() => loadData(), 300);
  }
  // Watch offset changes from Pagination component
  $: if ($apiKey && offset >= 0) {
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(() => loadData(), 100);
  }

  async function loadData() {
    loading = true;
    try {
      const params = { limit, offset };
      if (filterPlatform) params.platform = filterPlatform;
      const data = await fetchPromotions(params);
      rows = data.data || [];
      total = data.pagination?.total || 0;
    } catch (e) {
      globalError.set(e.message || 'Failed to load promotions');
      rows = [];
    } finally {
      loading = false;
    }
  }



  function typeBadge(type) {
    const colors = {
      flat: 'badge-blue',
      percentage: 'badge-yellow',
      bogo: 'badge-green',
      free_delivery: 'badge-green',
      bundle: 'badge-violet',
      cashback: 'badge-amber',
    };
    return colors[type] || 'badge-gray';
  }

  const columns = [
    { key: 'promo_title', label: 'Promotion', class: 'font-medium text-surface-900' },
    { key: 'promo_type', label: 'Type', format: (v) => v?.replace('_', ' ') || '—' },
    { key: 'promo_percentage', label: 'Discount', format: (v) => v ? `${v}%` : '—' },
    { key: 'promo_conditions', label: 'Terms', format: (v) => v || '—' },
    { key: 'valid_from', label: 'Valid From', format: (v) => v ? new Date(v).toLocaleDateString() : '—' },
    { key: 'valid_until', label: 'Valid Until', format: (v) => v ? new Date(v).toLocaleDateString() : '—' },
  ];

  onMount(() => {
    if ($apiKey) loadData();
  });
</script>

<div class="animate-fade-in space-y-6">
  <div>
    <h2 class="text-2xl font-bold text-surface-900">Promotions</h2>
    <p class="mt-1 text-sm text-surface-500">Active promotions and campaigns across all food delivery platforms.</p>
  </div>

  <div class="flex flex-wrap gap-3">
    <select class="input w-44" bind:value={filterPlatform} on:change={loadData}>
      <option value="">All Platforms</option>
      {#each platforms.slice(1) as p}
        <option value={p}>{p.charAt(0).toUpperCase() + p.slice(1)}</option>
      {/each}
    </select>
  </div>

  <DataTable {columns} {rows} {loading} emptyMessage="No promotions found matching your filters." />

  <Pagination {total} {limit} bind:offset disabled={loading} />
</div>
