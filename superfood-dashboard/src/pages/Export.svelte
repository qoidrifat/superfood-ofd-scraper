<script>
  import { fetchExport } from '../lib/api.js';
  import { apiKey, addToast, globalError } from '../lib/stores.js';

  let exporting = false;
  let selectedEntity = 'restaurants';

  const entities = [
    { value: 'restaurants', label: 'Restaurants', desc: 'All restaurant listings with ratings, fees, and locations' },
    { value: 'menus', label: 'Menu Items', desc: 'All menu items with pricing, discounts, and promo flags' },
    { value: 'promotions', label: 'Promotions', desc: 'All active promotions and campaigns' },
  ];

  async function download(format) {
    exporting = true;
    try {
      const response = await fetchExport(selectedEntity, format);
      const blob = format === 'csv'
        ? await response.blob()
        : new Blob([JSON.stringify(response, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `superfood_${selectedEntity}_${new Date().toISOString().split('T')[0]}.${format}`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
      addToast(`Downloaded ${selectedEntity} as ${format.toUpperCase()}`, 'success');
    } catch (e) {
      addToast(e.message || 'Export failed', 'error');
    } finally {
      exporting = false;
    }
  }
</script>

<div class="animate-fade-in space-y-8">
  <div>
    <h2 class="text-2xl font-bold text-surface-900">Export Data</h2>
    <p class="mt-1 text-sm text-surface-500">Download your scraped data in CSV or JSON format for analysis.</p>
  </div>

  {#if !$apiKey}
    <div class="card rounded-xl border-2 border-dashed border-amber-200 bg-amber-50/50 p-8 text-center">
      <p class="text-sm text-amber-600">Set your API key in Settings to enable exports.</p>
    </div>
  {:else}
    <!-- Entity Selection -->
    <div class="grid gap-4 md:grid-cols-3">
      {#each entities as entity}
        <button
          class="card-hover relative cursor-pointer border-2 p-5 text-left transition-all
            {selectedEntity === entity.value
              ? 'border-brand-500 bg-brand-50/50'
              : 'border-surface-200 hover:border-surface-300'}"
          on:click={() => (selectedEntity = entity.value)}
        >
          {#if selectedEntity === entity.value}
            <div class="absolute right-3 top-3">
              <svg class="h-5 w-5 text-brand-600" fill="currentColor" viewBox="0 0 20 20">
                <path fill-rule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.857-9.809a.75.75 0 00-1.214-.882l-3.483 4.79-1.88-1.88a.75.75 0 10-1.06 1.061l2.5 2.5a.75.75 0 001.137-.089l4-5.5z" clip-rule="evenodd" />
              </svg>
            </div>
          {/if}
          <h3 class="text-sm font-semibold text-surface-900">{entity.label}</h3>
          <p class="mt-1 text-xs text-surface-500">{entity.desc}</p>
        </button>
      {/each}
    </div>

    <!-- Download Buttons -->
    <div class="card">
      <h3 class="mb-4 text-base font-semibold text-surface-900">Download</h3>
      <div class="flex flex-wrap gap-4">
        <button
          class="btn-primary"
          disabled={exporting}
          on:click={() => download('csv')}
        >
          <svg class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" d="M3 16.5v2.25A2.25 2.25 0 005.25 21h13.5A2.25 2.25 0 0021 18.75V16.5M16.5 12L12 16.5m0 0L7.5 12m4.5 4.5V3" />
          </svg>
          {exporting ? 'Downloading...' : `Download CSV`}
        </button>
        <button
          class="btn-secondary"
          disabled={exporting}
          on:click={() => download('json')}
        >
          <svg class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" d="M3 16.5v2.25A2.25 2.25 0 005.25 21h13.5A2.25 2.25 0 0021 18.75V16.5M16.5 12L12 16.5m0 0L7.5 12m4.5 4.5V3" />
          </svg>
          Download JSON
        </button>
      </div>
      <p class="mt-3 text-xs text-surface-400">
        Note: Large exports may take a moment to generate. Rate limit: 20 requests per hour.
      </p>
    </div>

    <!-- Quick Stats Preview -->
    <div class="card">
      <h3 class="mb-2 text-base font-semibold text-surface-900">Export Information</h3>
      <ul class="space-y-2 text-sm text-surface-600">
        <li class="flex items-center gap-2">
          <svg class="h-4 w-4 text-emerald-500" fill="none" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" d="M4.5 12.75l6 6 9-13.5" /></svg>
          CSV exports use <code class="rounded bg-surface-100 px-1 font-mono text-xs">StreamingResponse</code> for memory-efficient downloads
        </li>
        <li class="flex items-center gap-2">
          <svg class="h-4 w-4 text-emerald-500" fill="none" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" d="M4.5 12.75l6 6 9-13.5" /></svg>
          API key authentication is required for all export endpoints
        </li>
        <li class="flex items-center gap-2">
          <svg class="h-4 w-4 text-emerald-500" fill="none" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" d="M4.5 12.75l6 6 9-13.5" /></svg>
          Pagination metadata is available on all list endpoints for programmatic access
        </li>
      </ul>
    </div>
  {/if}
</div>
