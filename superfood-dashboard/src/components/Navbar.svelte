<script>
  import { createEventDispatcher } from 'svelte';
  import { currentPage, hasApiKey } from '../lib/stores.js';

  export let sidebarOpen = false;
  export let healthStatus = 'checking';

  const dispatch = createEventDispatcher();

  const healthColors = {
    online: 'bg-emerald-500',
    degraded: 'bg-amber-500',
    offline: 'bg-red-500',
    checking: 'bg-surface-400',
  };

  const healthLabels = {
    online: 'All systems online',
    degraded: 'Degraded',
    offline: 'Offline',
    checking: 'Checking...',
  };

  $: pageTitle = {
    '/': 'Dashboard',
    '/restaurants': 'Restaurants',
    '/menus': 'Menu Items',
    '/promotions': 'Promotions',
    '/export': 'Export Data',
  }[$currentPage] || 'Dashboard';
</script>

<nav class="sticky top-0 z-30 border-b border-surface-200 bg-white/80 backdrop-blur-lg">
  <div class="flex h-16 items-center gap-4 px-4 sm:px-6">
    <!-- Mobile menu toggle -->
    <button
      class="btn-ghost -ml-2 p-2 lg:hidden"
      on:click={() => (sidebarOpen = !sidebarOpen)}
      aria-label="Toggle sidebar"
    >
      <svg class="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor">
        {#if sidebarOpen}
          <path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12" />
        {:else}
          <path stroke-linecap="round" stroke-linejoin="round" d="M3.75 6.75h16.5M3.75 12h16.5m-16.5 5.25h16.5" />
        {/if}
      </svg>
    </button>

    <!-- Page title -->
    <h1 class="text-lg font-semibold text-surface-900">{pageTitle}</h1>

    <!-- Spacer -->
    <div class="flex-1"></div>

    <!-- Health indicator -->
    <div class="flex items-center gap-2 rounded-lg border border-surface-200 bg-surface-50 px-3 py-1.5">
      <span class="h-2 w-2 rounded-full {healthColors[healthStatus]}"></span>
      <span class="text-xs text-surface-500 hidden sm:inline">{healthLabels[healthStatus]}</span>
    </div>

    <!-- API Key button -->
    <button
      class="btn-ghost relative p-2"
      on:click={() => dispatch('openKeyModal')}
      aria-label="API key settings"
      title="API Key Settings"
    >
      <svg class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor">
        <path stroke-linecap="round" stroke-linejoin="round" d="M15.75 5.25a3 3 0 013 3m3 0a6 6 0 01-7.029 5.912c-.563-.097-1.159.026-1.563.43L10.5 17.25H8.25v2.25H6v2.25H2.25v-2.818c0-.597.237-1.17.659-1.591l6.499-6.499c.404-.404.527-1 .43-1.563A6 6 0 1121.75 8.25z" />
      </svg>
      {#if !$hasApiKey}
        <span class="absolute -right-0.5 -top-0.5 h-2.5 w-2.5 rounded-full bg-amber-400 ring-2 ring-white"></span>
      {/if}
    </button>
  </div>
</nav>
