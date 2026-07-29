<script>
  import { onMount } from 'svelte';
  import DataTable from '../components/DataTable.svelte';
  import Pagination from '../components/Pagination.svelte';
  import { fetchRestaurants, fetchRestaurantDetail } from '../lib/api.js';
  import { apiKey, globalError, addToast, scrapeFilter } from '../lib/stores.js';

  let rows = [];
  let loading = true;
  let total = 0;
  let limit = 50;
  let offset = 0;
  let search = '';
  let filterPlatform = '';
  let filterCity = '';
  let filterRating = '';
  let detail = null;
  let detailLoading = false;
  let debounceTimer;

  const platforms = ['', 'gofood', 'grabfood', 'shopeefood'];
  const cities = ['', 'jakarta', 'bandung', 'surabaya', 'medan', 'makassar'];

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
      if (filterRating) params.min_rating = parseFloat(filterRating);
      const data = await fetchRestaurants(params);
      rows = data.data || [];
      total = data.pagination?.total || 0;
    } catch (e) {
      globalError.set(e.message || 'Failed to load restaurants');
      rows = [];
    } finally {
      loading = false;
    }
  }



  async function openDetail(row) {
    detailLoading = true;
    try {
      detail = await fetchRestaurantDetail(row.id);
    } catch (e) {
      addToast(e.message || 'Failed to load restaurant detail', 'error');
    } finally {
      detailLoading = false;
    }
  }

  function closeDetail() {
    detail = null;
  }

  const columns = [
    { key: 'restaurant_name', label: 'Name', class: 'font-medium text-surface-900' },
    { key: 'platform', label: 'Platform' },
    { key: 'city', label: 'City' },
    { key: 'rating', label: 'Rating', format: (v) => v ? `★ ${v}` : '—' },
    { key: 'total_reviews', label: 'Reviews', format: (v) => v?.toLocaleString() || '—' },
    { key: 'delivery_fee', label: 'Delivery Fee', format: (v) => v ? `Rp${parseFloat(v).toLocaleString()}` : '—' },
    { key: 'estimated_delivery_time', label: 'Est. Time', format: (v) => v ? `${v} min` : '—' },
  ];

  onMount(() => {
    // Auto-apply scrape filter from ScrapePanel if set
    if ($scrapeFilter) {
      filterPlatform = $scrapeFilter.platform || '';
      filterCity = $scrapeFilter.city || '';
      scrapeFilter.set(null); // clear after applying
    }
    if ($apiKey) loadData();
  });
</script>

<div class="animate-fade-in space-y-6">
  <!-- Header -->
  <div class="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
    <div>
      <h2 class="text-2xl font-bold text-surface-900">Restaurants</h2>
      <p class="mt-1 text-sm text-surface-500">Browse and search scraped restaurant data across all platforms.</p>
    </div>
  </div>

  <!-- Filters -->
  <div class="flex flex-wrap gap-3">
    <div class="relative flex-1 min-w-[200px]">
      <svg class="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-surface-400" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor">
        <path stroke-linecap="round" stroke-linejoin="round" d="M21 21l-5.197-5.197m0 0A7.5 7.5 0 105.196 5.196a7.5 7.5 0 0010.607 10.607z" />
      </svg>
      <input
        type="text"
        class="input pl-10"
        placeholder="Search restaurants..."
        bind:value={search}
      />
    </div>
    <select class="input w-36" bind:value={filterPlatform} on:change={loadData}>
      <option value="">All Platforms</option>
      {#each platforms.slice(1) as p}
        <option value={p}>{p.charAt(0).toUpperCase() + p.slice(1)}</option>
      {/each}
    </select>
    <select class="input w-36" bind:value={filterCity} on:change={loadData}>
      <option value="">All Cities</option>
      {#each cities.slice(1) as c}
        <option value={c}>{c.charAt(0).toUpperCase() + c.slice(1)}</option>
      {/each}
    </select>
    <select class="input w-32" bind:value={filterRating} on:change={loadData}>
      <option value="">All Ratings</option>
      <option value="4.5">4.5+ ★</option>
      <option value="4.0">4.0+ ★</option>
      <option value="3.5">3.5+ ★</option>
    </select>
  </div>

  <!-- Table -->
  <DataTable {columns} {rows} {loading} emptyMessage="No restaurants found matching your filters." onRowClick={openDetail} />

  <!-- Pagination -->
  <Pagination {total} {limit} bind:offset disabled={loading} />

  <!-- Detail Modal -->
  {#if detail}
    <div class="fixed inset-0 z-50 flex items-center justify-center bg-black/20 backdrop-blur-sm" on:click={closeDetail}>
      <div class="mx-4 w-full max-w-2xl animate-slide-up rounded-2xl border border-surface-200 bg-white shadow-modal" on:click|stopPropagation>
        <div class="border-b border-surface-200 px-6 py-4">
          <div class="flex items-start justify-between">
            <div>
              <h3 class="text-lg font-semibold text-surface-900">{detail.restaurant_name}</h3>
              <p class="text-sm text-surface-500">{detail.platform} · {detail.city} · ★ {detail.rating}</p>
            </div>
            <button class="btn-ghost p-1" on:click={closeDetail}>
              <svg class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12" />
              </svg>
            </button>
          </div>
        </div>
        {#if detailLoading}
          <div class="p-6"><div class="skeleton h-32 w-full"></div></div>
        {:else}
          <div class="space-y-4 p-6">
            {#if detail.menus?.length}
              <div>
                <h4 class="mb-2 text-sm font-semibold text-surface-700">Menu Items ({detail.menus.length})</h4>
                <div class="max-h-48 overflow-y-auto space-y-1">
                  {#each detail.menus.slice(0, 20) as item}
                    <div class="flex items-center justify-between rounded-lg bg-surface-50 px-3 py-2">
                      <div class="flex items-center gap-2">
                        <span class="text-sm text-surface-700">{item.menu_name}</span>
                        {#if item.is_promo}<span class="badge-green text-xs">PROMO</span>{/if}
                      </div>
                      <span class="text-sm text-surface-500">
                        {#if item.discount}
                          <span class="text-red-500 line-through">Rp{parseFloat(item.price).toLocaleString()}</span>
                          {' '}
                        {/if}
                        Rp{parseFloat(item.final_price).toLocaleString()}
                      </span>
                    </div>
                  {/each}
                </div>
              </div>
            {/if}
            {#if detail.promotions?.length}
              <div>
                <h4 class="mb-2 text-sm font-semibold text-surface-700">Promotions ({detail.promotions.length})</h4>
                <div class="flex flex-wrap gap-2">
                  {#each detail.promotions as promo}
                    <span class="badge-yellow">{promo.promo_title}</span>
                  {/each}
                </div>
              </div>
            {/if}
          </div>
        {/if}
      </div>
    </div>
  {/if}
</div>
