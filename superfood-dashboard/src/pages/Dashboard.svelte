<script>
  import { onMount } from 'svelte';
  import { fade } from 'svelte/transition';
  import StatCard from '../components/StatCard.svelte';
  import ChartPanel from '../components/ChartPanel.svelte';
  import PlatformStatus from '../components/PlatformStatus.svelte';
  import ScrapePanel from '../components/ScrapePanel.svelte';
  import { fetchRestaurants, fetchMenus, fetchPromotions } from '../lib/api.js';
  import { apiKey, globalError, showApiKeyModal } from '../lib/stores.js';

  // ── Scrape panel state ────────────────────────────────────────────
  let scrapeStatus = 'idle';
  let scrapeProgress = 0;
  let scrapeFound = 0;
  let scrapePlatform = 'grabfood';
  let scrapeCity = 'jakarta';
  let scrapeStartedAt = null;

  // ── State ────────────────────────────────────────────────────────
  let stats = {
    totalRestaurants: null,
    totalMenus: null,
    totalPromotions: null,
    platforms: 3,
    cityCount: 5,
    promoPercentage: 0,
  };
  let loaded = false;
  let error = null;

  // Chart data
  let platformChart = { labels: [], datasets: [] };
  let cityChart = { labels: [], datasets: [] };
  let ratingChart = { labels: [], datasets: [] };
  let chartsReady = false;

  // ── Data loading ──────────────────────────────────────────────────
  $: if ($apiKey && !loaded) {
    loadData();
  }

  async function loadData() {
    loaded = true;
    try {
      // Load stats + all restaurants in parallel
      const [restData, menuData, promoData, allRestaurants] = await Promise.all([
        fetchRestaurants({ limit: 1 }).catch(() => ({ pagination: { total: 0 } })),
        fetchMenus({ limit: 1 }).catch(() => ({ pagination: { total: 0 } })),
        fetchPromotions({ limit: 1 }).catch(() => ({ pagination: { total: 0 } })),
        fetchRestaurants({ limit: 200 }).then(r => r.data || []).catch(() => []),
      ]);

      stats = {
        totalRestaurants: restData.pagination?.total ?? '—',
        totalMenus: menuData.pagination?.total ?? '—',
        totalPromotions: promoData.pagination?.total ?? '—',
        platforms: 3,
        cityCount: 5,
        promoPercentage: 12,
      };

      buildCharts(allRestaurants);
    } catch (e) {
      error = e.message || 'Failed to load dashboard data';
      globalError.set(error);
    }
  }

  // ── Chart aggregation ─────────────────────────────────────────────
  function buildCharts(restaurants) {
    // 1. Platform Distribution (doughnut)
    const platformCounts = { gofood: 0, grabfood: 0, shopeefood: 0 };
    for (const r of restaurants) {
      const p = (r.platform || '').toLowerCase();
      if (platformCounts[p] !== undefined) platformCounts[p]++;
    }
    platformChart = {
      labels: ['GoFood', 'GrabFood', 'ShopeeFood'],
      datasets: [{
        data: [platformCounts.gofood, platformCounts.grabfood, platformCounts.shopeefood],
        backgroundColor: ['#e4121a', '#00b14f', '#ee4d2d'],
        borderWidth: 0,
        hoverOffset: 8,
      }],
    };

    // 2. City Distribution (bar — horizontal)
    const cityOrder = ['jakarta', 'bandung', 'surabaya', 'medan', 'makassar'];
    const cityLabels = ['Jakarta', 'Bandung', 'Surabaya', 'Medan', 'Makassar'];
    const cityCounts = {};
    for (const c of cityOrder) cityCounts[c] = 0;
    for (const r of restaurants) {
      const c = (r.city || '').toLowerCase();
      if (cityCounts[c] !== undefined) cityCounts[c]++;
    }
    cityChart = {
      labels: cityLabels,
      datasets: [{
        label: 'Restaurants',
        data: cityOrder.map(c => cityCounts[c]),
        backgroundColor: [
          '#0c8ee7', '#059669', '#8b5cf6',
          '#f59e0b', '#ef4444',
        ],
        borderRadius: 4,
        borderSkipped: false,
      }],
    };

    // 3. Rating Distribution (bar)
    const buckets = [
      { label: '3.0–3.5', min: 3.0, max: 3.5, count: 0 },
      { label: '3.5–4.0', min: 3.5, max: 4.0, count: 0 },
      { label: '4.0–4.5', min: 4.0, max: 4.5, count: 0 },
      { label: '4.5–5.0', min: 4.5, max: 5.01, count: 0 },
    ];
    for (const r of restaurants) {
      const rating = r.rating || 0;
      for (const b of buckets) {
        if (rating >= b.min && rating < b.max) {
          b.count++;
          break;
        }
      }
    }
    ratingChart = {
      labels: buckets.map(b => b.label),
      datasets: [{
        label: 'Restaurants',
        data: buckets.map(b => b.count),
        backgroundColor: ['#f59e0b', '#0c8ee7', '#059669', '#8b5cf6'],
        borderRadius: 4,
        borderSkipped: false,
      }],
    };

    chartsReady = true;
  }

  // ── Reactive stat cards (re-evaluates when stats change) ──────────
  $: statCards = [
    {
      label: 'Total Restaurants',
      value: stats.totalRestaurants,
      icon: 'M13.5 21v-7.5a.75.75 0 01.75-.75h3a.75.75 0 01.75.75V21m-4.5 0H2.36m11.14 0H18m0 0h3.64m-1.39 0V9.349m-16.5 11.65V9.35m0 0a3.001 3.001 0 003.75-.615A2.993 2.993 0 009.75 9.75c.896 0 1.7-.393 2.25-1.016a2.993 2.993 0 002.25 1.016c.896 0 1.7-.393 2.25-1.016a3.001 3.001 0 003.75.614m-16.5 0a3.004 3.004 0 01-.621-4.72L4.318 3.44A1.5 1.5 0 015.378 3h13.243a1.5 1.5 0 011.06.44l1.19 1.189a3 3 0 01-.621 4.72m-13.5 8.65h3.75a.75.75 0 00.75-.75V13.5a.75.75 0 00-.75-.75H6.75a.75.75 0 00-.75.75v3.75c0 .415.336.75.75.75z',
      color: 'brand',
    },
    {
      label: 'Menu Items',
      value: stats.totalMenus,
      icon: 'M8.25 6.75h12M8.25 12h12m-12 5.25h12M3.75 6.75h.007v.008H3.75V6.75zm.375 0a.375.375 0 11-.75 0 .375.375 0 01.75 0zM3.75 12h.007v.008H3.75V12zm.375 0a.375.375 0 11-.75 0 .375.375 0 01.75 0zm-.375 5.25h.007v.008H3.75v-.008zm.375 0a.375.375 0 11-.75 0 .375.375 0 01.75 0z',
      color: 'emerald',
    },
    {
      label: 'Active Promotions',
      value: stats.totalPromotions,
      icon: 'M11.48 3.499a.562.562 0 011.04 0l2.125 5.111a.563.563 0 00.475.345l5.518.442c.499.04.701.663.321.988l-4.204 3.602a.563.563 0 00-.182.557l1.285 5.385a.562.562 0 01-.84.61l-4.725-2.885a.563.563 0 00-.586 0L6.982 20.54a.562.562 0 01-.84-.61l1.285-5.386a.562.562 0 00-.182-.557l-4.204-3.602a.563.563 0 01.321-.988l5.518-.442a.563.563 0 00.475-.345L11.48 3.5z',
      color: 'amber',
    },
    {
      label: 'Platforms Covered',
      value: `${stats.platforms}/3`,
      icon: 'M2.25 15.75l5.159-5.159a2.25 2.25 0 013.182 0l5.159 5.159m-1.5-1.5l1.409-1.41a2.25 2.25 0 013.182 0l2.909 2.91m-18 3.75h16.5a1.5 1.5 0 001.5-1.5V6a1.5 1.5 0 00-1.5-1.5H3.75A1.5 1.5 0 002.25 6v12a1.5 1.5 0 001.5 1.5zm10.5-11.25h.008v.008h-.008V8.25zm.375 0a.375.375 0 11-.75 0 .375.375 0 01.75 0z',
      color: 'violet',
    },
  ];

  onMount(() => {
    if ($apiKey) loadData();
  });
</script>

<div class="animate-fade-in space-y-8">
  <!-- Header -->
  <div>
    <h2 class="text-2xl font-bold text-surface-900">Overview</h2>
    <p class="mt-1 text-sm text-surface-500">
      Real-time analytics for your scraped Online Food Delivery data.
    </p>
  </div>

  {#if !$apiKey}
    <!-- No API key warning -->
    <div class="card rounded-xl border-2 border-dashed border-amber-200 bg-amber-50/50 p-8 text-center">
      <svg class="mx-auto mb-4 h-12 w-12 text-amber-400" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor">
        <path stroke-linecap="round" stroke-linejoin="round" d="M15.75 5.25a3 3 0 013 3m3 0a6 6 0 01-7.029 5.912c-.563-.097-1.159.026-1.563.43L10.5 17.25H8.25v2.25H6v2.25H2.25v-2.818c0-.597.237-1.17.659-1.591l6.499-6.499c.404-.404.527-1 .43-1.563A6 6 0 1121.75 8.25z" />
      </svg>
      <h3 class="text-lg font-semibold text-amber-800">API Key Required</h3>
      <p class="mt-2 text-sm text-amber-600">
        Set your API key in Settings to connect to the backend.
      </p>
      <button
        class="btn-primary mt-4"
        on:click={() => showApiKeyModal.set(true)}
      >
        Configure API Key
      </button>
    </div>
  {:else if error}
    <!-- Error state -->
    <div class="card rounded-xl border-red-200 bg-red-50 p-8 text-center">
      <p class="text-sm text-red-600">{error}</p>
      <button class="btn-secondary mt-4" on:click={() => { loaded = false; error = null; loadData(); }}>
        Retry
      </button>
    </div>
  {:else}
    <!-- Stat Cards Grid -->
    <div class="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
      {#if stats.totalRestaurants !== null}
        {#each statCards as card}
          <div transition:fade={{ duration: 350 }}>
            <StatCard {...card} />
          </div>
        {/each}
      {:else}
        {#each [1, 2, 3, 4] as _}
          <div transition:fade={{ duration: 350 }} class="card-hover animate-pulse">
            <div class="flex items-start justify-between">
              <div class="flex-1 space-y-3">
                <div class="h-4 w-20 rounded bg-surface-200" />
                <div class="h-8 w-28 rounded bg-surface-200" />
              </div>
              <div class="h-12 w-12 rounded-xl bg-surface-200" />
            </div>
          </div>
        {/each}
      {/if}
    </div>

    <!-- Scrape Panel (real-time scraping) -->
    <ScrapePanel
      bind:scrapeStatus
      bind:scrapeProgress
      bind:scrapeFound
      bind:scrapePlatform
      bind:scrapeCity
      bind:scrapeStartedAt
    />

    <!-- Quick Actions -->
    <div class="card">
      <h3 class="mb-4 text-base font-semibold text-surface-900">Quick Actions</h3>
      <div class="flex flex-wrap gap-3">
        <a href="/restaurants" class="btn-primary">
          <svg class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" d="M3.75 6.75h16.5M3.75 12h16.5m-16.5 5.25h16.5" />
          </svg>
          Browse Restaurants
        </a>
        <a href="/menus" class="btn-secondary">
          View Menu Items
        </a>
        <a href="/export" class="btn-secondary">
          <svg class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" d="M3 16.5v2.25A2.25 2.25 0 005.25 21h13.5A2.25 2.25 0 0021 18.75V16.5M16.5 12L12 16.5m0 0L7.5 12m4.5 4.5V3" />
          </svg>
          Export Data
        </a>
      </div>
    </div>

    <!-- Chart Grid --->
    <div class="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
      {#if chartsReady}
        <div transition:fade={{ duration: 400 }}>
          <ChartPanel
            type="doughnut"
            labels={platformChart.labels}
            datasets={platformChart.datasets}
            title="Platform Distribution"
            height="260px"
            options={{
              cutout: '68%',
              plugins: {
                legend: { position: 'bottom', labels: { padding: 12 } },
              },
            }}
          />
        </div>
        <div transition:fade={{ duration: 400 }}>
          <ChartPanel
            type="bar"
            labels={cityChart.labels}
            datasets={cityChart.datasets}
            title="Restaurants by City"
            height="260px"
          />
        </div>
        <div transition:fade={{ duration: 400 }}>
          <ChartPanel
            type="bar"
            labels={ratingChart.labels}
            datasets={ratingChart.datasets}
            title="Rating Distribution"
            height="260px"
            options={{
              scales: {
                x: { grid: { display: false } },
                y: { beginAtZero: true, ticks: { precision: 0 } },
              },
            }}
          />
        </div>
      {:else}
        <!-- Chart skeletons while data loads -->
        {#each [1, 2, 3] as _}
          <div transition:fade={{ duration: 400 }} class="card animate-pulse">
            <div class="mb-4 flex items-center justify-between">
              <div class="h-4 w-36 rounded bg-surface-200" />
              <div class="h-5 w-16 rounded-md bg-surface-200" />
            </div>
            <div class="flex h-[260px] items-end gap-3 px-2 pb-4">
              {#each [1, 2, 3, 4, 5] as _}
                <div class="flex flex-1 flex-col items-center gap-2">
                  <div
                    class="w-full rounded-t bg-surface-200"
                    style="height: {20 + Math.random() * 60}%"
                  />
                  <div class="h-3 w-full rounded bg-surface-200" />
                </div>
              {/each}
            </div>
            <div class="flex justify-center gap-4">
              {#each [1, 2, 3] as _}
                <div class="h-3 w-12 rounded-full bg-surface-200" />
              {/each}
            </div>
          </div>
        {/each}
      {/if}
    </div>

    <!-- Info cards -->
    <div class="grid gap-6 md:grid-cols-2">
      <div class="card">
        <h3 class="mb-3 text-base font-semibold text-surface-900">Monitored Cities</h3>
        <div class="flex flex-wrap gap-2">
          {#each ['Jakarta', 'Bandung', 'Surabaya', 'Medan', 'Makassar'] as city}
            <span class="badge-blue">{city}</span>
          {/each}
        </div>
      </div>
      <div class="card">
        <h3 class="mb-3 text-base font-semibold text-surface-900">Data Coverage</h3>
        <div class="space-y-2">
          {#each ['GoFood', 'GrabFood', 'ShopeeFood'] as platform}
            <div class="flex items-center justify-between">
              <span class="text-sm text-surface-600">{platform}</span>
              <span class="badge-green">Available</span>
            </div>
          {/each}
        </div>
      </div>
    </div>

    <!-- Platform Status Matrix -->
    <PlatformStatus />
  {/if}
</div>
