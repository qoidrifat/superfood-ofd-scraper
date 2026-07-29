<script>
  import { onDestroy } from 'svelte';
  import { startScrape, getScrapeProgress } from '../lib/api.js';
  import { scrapeFilter } from '../lib/stores.js';

  export let scrapeStatus = 'idle'; // idle | running | completed | error
  export let scrapeProgress = 0;
  export let scrapeFound = 0;
  export let scrapePlatform = 'grabfood';
  export let scrapeCity = 'jakarta';
  export let scrapeStartedAt = null;

  let polling = null;
  let errorMsg = '';

  const platforms = [
    { value: 'grabfood', label: 'GrabFood', logo: '/logos/grab.svg' },
    { value: 'gofood', label: 'GoFood', logo: '/logos/gofood.svg' },
    { value: 'shopeefood', label: 'ShopeeFood', logo: '/logos/shopeefood.png' },
  ];
  const cities = ['jakarta', 'bandung', 'surabaya', 'medan', 'makassar'];

  export async function handleStartScrape() {
    errorMsg = '';
    scrapeStatus = 'running';
    scrapeProgress = 0;
    scrapeFound = 0;
    scrapeStartedAt = new Date().toISOString();

    try {
      await startScrape(scrapePlatform, scrapeCity);
      // Poll progress every 600ms
      polling = setInterval(async () => {
        try {
          const prog = await getScrapeProgress();
          scrapeProgress = prog.progress;
          scrapeFound = prog.found || 0;
          if (prog.status === 'completed' || prog.progress >= 100) {
            scrapeStatus = 'completed';
            scrapeProgress = 100;
            clearInterval(polling);
            polling = null;
          } else if (prog.status === 'error') {
            scrapeStatus = 'error';
            errorMsg = 'Scrape failed';
            clearInterval(polling);
            polling = null;
          }
        } catch (e) {
          // continue polling
        }
      }, 600);
    } catch (e) {
      errorMsg = e.message || 'Failed to start scrape';
      scrapeStatus = 'error';
    }
  }

  export function resetScrape() {
    if (polling) {
      clearInterval(polling);
      polling = null;
    }
    scrapeStatus = 'idle';
    scrapeProgress = 0;
    scrapeFound = 0;
    scrapeStartedAt = null;
    errorMsg = '';
  }

  onDestroy(() => {
    if (polling) clearInterval(polling);
  });

  function getPlatformLogo(value) {
    const p = platforms.find(p => p.value === value);
    return p ? p.logo : '';
  }
</script>

<div class="rounded-xl border border-surface-200 bg-white p-5 shadow-card">
  <div class="mb-4 flex items-center justify-between">
    <h3 class="text-base font-semibold text-surface-900">Real-Time Scraper</h3>
    <span class="inline-flex items-center gap-1.5 rounded-full bg-surface-100 px-2.5 py-0.5 text-xs font-medium text-surface-600">
      <span class="h-1.5 w-1.5 rounded-full {scrapeStatus === 'running' ? 'bg-emerald-500 animate-pulse' : 'bg-surface-400'}" />
      {scrapeStatus === 'running' ? 'Scraping...' : scrapeStatus === 'completed' ? 'Completed' : scrapeStatus === 'error' ? 'Error' : 'Ready'}
    </span>
  </div>

  <!-- Platform + City Selectors -->
  <div class="mb-4 flex flex-wrap items-end gap-3">
    <div class="flex-1 min-w-[140px]">
      <label class="mb-1 block text-xs font-medium text-surface-500">Platform</label>
      <div class="relative">
        <select
          class="w-full appearance-none rounded-lg border border-surface-300 bg-white py-2 pl-8 pr-3 text-sm text-surface-900 transition-colors focus:border-brand-400 focus:outline-none focus:ring-2 focus:ring-brand-100 disabled:opacity-50"
          bind:value={scrapePlatform}
          disabled={scrapeStatus === 'running'}
        >
          {#each platforms as p}
            <option value={p.value}>{p.label}</option>
          {/each}
        </select>
        <div class="pointer-events-none absolute inset-y-0 left-0 flex items-center pl-2">
          <img
            src={getPlatformLogo(scrapePlatform)}
            alt={scrapePlatform}
            class="h-4 w-4 object-contain"
            on:error={(e) => e.target.style.display='none'}
          />
        </div>
      </div>
    </div>
    <div class="flex-1 min-w-[120px]">
      <label class="mb-1 block text-xs font-medium text-surface-500">City</label>
      <select
        class="w-full rounded-lg border border-surface-300 bg-white px-3 py-2 text-sm text-surface-900 transition-colors focus:border-brand-400 focus:outline-none focus:ring-2 focus:ring-brand-100 disabled:opacity-50"
        bind:value={scrapeCity}
        disabled={scrapeStatus === 'running'}
      >
        {#each cities as city}
          <option value={city}>{city.charAt(0).toUpperCase() + city.slice(1)}</option>
        {/each}
      </select>
    </div>
    <div class="flex gap-2">
      <button
        class="inline-flex h-[38px] items-center gap-1.5 rounded-lg px-4 text-sm font-semibold text-white shadow-sm transition-all
          {scrapeStatus === 'running'
            ? 'cursor-not-allowed bg-surface-400'
            : 'bg-brand-600 hover:bg-brand-700 hover:shadow-md active:scale-[0.97]'}"
        disabled={scrapeStatus === 'running'}
        on:click={handleStartScrape}
      >
        {#if scrapeStatus === 'running'}
          <svg class="h-4 w-4 animate-spin" fill="none" viewBox="0 0 24 24">
            <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4" />
            <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
          </svg>
          Scraping...
        {:else}
          <svg class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" d="M3.75 6.75h16.5M3.75 12h16.5m-16.5 5.25h16.5" />
          </svg>
          Scrape Now
        {/if}
      </button>
      {#if scrapeStatus === 'completed' || scrapeStatus === 'error'}
        <button
          class="inline-flex h-[38px] items-center gap-1.5 rounded-lg border border-surface-300 bg-white px-3 text-sm font-medium text-surface-600 transition-colors hover:bg-surface-50"
          on:click={resetScrape}
        >
          Reset
        </button>
      {/if}
    </div>
  </div>

  <!-- Progress Bar -->
  {#if scrapeStatus !== 'idle'}
    <div class="mb-3 space-y-2">
      <div class="flex items-center justify-between text-xs text-surface-500">
        <span>
          {#if scrapeStatus === 'running'}
            Scraping {scrapePlatform} in {scrapeCity}...
          {:else if scrapeStatus === 'completed'}
            Scrape completed — {scrapeFound} merchants found
          {:else if scrapeStatus === 'error'}
            {errorMsg || 'Scrape encountered an error'}
          {/if}
        </span>
        <span class="font-medium text-surface-700">{scrapeProgress}%</span>
      </div>
      <div class="h-2 w-full overflow-hidden rounded-full bg-surface-100">
        <div
          class="h-full rounded-full transition-all duration-500 ease-out
            {scrapeStatus === 'completed' ? 'bg-emerald-500' : scrapeStatus === 'error' ? 'bg-red-500' : 'bg-brand-500'}"
          style="width: {scrapeProgress}%"
        />
      </div>
    </div>
  {/if}

  <!-- Results summary (when completed) -->
  {#if scrapeStatus === 'completed'}
    <div class="grid grid-cols-3 gap-3 rounded-lg border border-surface-100 bg-surface-50/50 p-3">
      <div class="text-center">
        <p class="text-lg font-semibold text-surface-900">{scrapeFound}</p>
        <p class="text-xs text-surface-500">Merchants Found</p>
      </div>
      <div class="text-center">
        <p class="text-lg font-semibold text-surface-900 capitalize">{scrapeCity}</p>
        <p class="text-xs text-surface-500">City</p>
      </div>
      <div class="text-center">
        <p class="text-lg font-semibold text-surface-900 capitalize">{scrapePlatform}</p>
        <p class="text-xs text-surface-500">Platform</p>
      </div>
    </div>

    <!-- View Results button -->
    <button
      class="mt-3 inline-flex w-full items-center justify-center gap-2 rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition-all hover:bg-brand-700 hover:shadow-md active:scale-[0.97]"
      on:click={() => {
        $scrapeFilter = { platform: scrapePlatform, city: scrapeCity };
        window.location.hash = '#/restaurants';
      }}
    >
      <svg class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor">
        <path stroke-linecap="round" stroke-linejoin="round" d="M13.5 4.5L21 12m0 0l-7.5 7.5M21 12H3" />
      </svg>
      View Results — {scrapePlatform} in {scrapeCity}
    </button>
  {/if}

  <!-- Error detail -->
  {#if errorMsg && scrapeStatus === 'error'}
    <div class="mt-3 rounded-lg border border-red-200 bg-red-50 p-3">
      <p class="text-xs text-red-700">{errorMsg}</p>
    </div>
  {/if}
</div>
