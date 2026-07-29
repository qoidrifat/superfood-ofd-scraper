<script>
  import { onMount } from 'svelte';
  import DataTable from '../components/DataTable.svelte';
  import Pagination from '../components/Pagination.svelte';
  import { fetchMenus } from '../lib/api.js';
  import { apiKey, globalError } from '../lib/stores.js';

  let rows = [];
  let loading = true;
  let total = 0;
  let limit = 100;
  let offset = 0;
  let filterPlatform = '';
  let filterCity = '';
  let filterPromo = '';
  let filterRestaurantId = '';
  let debounceTimer;

  const platforms = ['', 'gofood', 'grabfood', 'shopeefood'];
  const promoOptions = ['', 'true', 'false'];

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
      if (filterCity) params.city = filterCity;
      if (filterPromo) params.is_promo = filterPromo === 'true';
      if (filterRestaurantId) params.restaurant_id = filterRestaurantId;
      const data = await fetchMenus(params);
      rows = data.data || [];
      total = data.pagination?.total || 0;
    } catch (e) {
      globalError.set(e.message || 'Failed to load menu items');
      rows = [];
    } finally {
      loading = false;
    }
  }



  $: priceFormat = (v) => v ? `Rp${parseFloat(v).toLocaleString()}` : '—';

  const columns = [
    { key: 'menu_name', label: 'Menu Item', class: 'font-medium text-surface-900' },
    { key: 'menu_category', label: 'Category', format: (v) => v || '—' },
    { key: 'price', label: 'Price', format: priceFormat },
    { key: 'discount', label: 'Discount', format: (v) => v ? `-Rp${parseFloat(v).toLocaleString()}` : '—' },
    { key: 'final_price', label: 'Final Price', format: priceFormat, class: 'font-medium' },
    { key: 'is_promo', label: 'Status', format: (v) => v ? 'Promo' : 'Regular' },
    { key: 'is_bestseller', label: 'Bestseller', format: (v) => v ? '★ Yes' : '' },
  ];

  onMount(() => {
    if ($apiKey) loadData();
  });
</script>

<div class="animate-fade-in space-y-6">
  <div>
    <h2 class="text-2xl font-bold text-surface-900">Menu Items</h2>
    <p class="mt-1 text-sm text-surface-500">Browse scraped menu items with pricing and promotion details.</p>
  </div>

  <div class="flex flex-wrap gap-3">
    <select class="input w-36" bind:value={filterPlatform} on:change={loadData}>
      <option value="">All Platforms</option>
      {#each platforms.slice(1) as p}
        <option value={p}>{p.charAt(0).toUpperCase() + p.slice(1)}</option>
      {/each}
    </select>
    <select class="input w-36" bind:value={filterCity} on:change={loadData}>
      <option value="">All Cities</option>
      <option value="jakarta">Jakarta</option>
      <option value="bandung">Bandung</option>
      <option value="surabaya">Surabaya</option>
    </select>
    <select class="input w-32" bind:value={filterPromo} on:change={loadData}>
      <option value="">All Items</option>
      <option value="true">Promo Only</option>
      <option value="false">Regular Only</option>
    </select>
    <input
      type="text"
      class="input w-48"
      placeholder="Restaurant ID..."
      bind:value={filterRestaurantId}
    />
  </div>

  <DataTable {columns} {rows} {loading} emptyMessage="No menu items found matching your filters." />

  <Pagination {total} {limit} bind:offset disabled={loading} />
</div>
