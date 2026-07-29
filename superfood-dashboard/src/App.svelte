<script>
  import Router, { location } from 'svelte-spa-router';
  import { onMount } from 'svelte';
  import Navbar from './components/Navbar.svelte';
  import Sidebar from './components/Sidebar.svelte';
  import ApiKeyModal from './components/ApiKeyModal.svelte';
  import Dashboard from './pages/Dashboard.svelte';
  import LandingPage from './pages/LandingPage.svelte';
  import Restaurants from './pages/Restaurants.svelte';
  import Menus from './pages/Menus.svelte';
  import Promotions from './pages/Promotions.svelte';
  import Export from './pages/Export.svelte';
  import MerchantOnboarding from './pages/MerchantOnboarding.svelte';
  import { toasts, showApiKeyModal, globalError, clearError } from './lib/stores.js';
  import { fetchHealth } from './lib/api.js';

  const routes = {
    '/': LandingPage,
    '/dashboard': Dashboard,
    '/restaurants': Restaurants,
    '/menus': Menus,
    '/promotions': Promotions,
    '/export': Export,
    '/merchant': MerchantOnboarding,
  };

  let sidebarOpen = false;
  let healthStatus = 'checking';
  let healthDetails = null;

  // Detect landing page route to hide sidebar/navbar
  $: isLandingPage = !$location || $location === '/' || $location === '';

  onMount(async () => {
    try {
      const h = await fetchHealth();
      healthStatus = h.status === 'ok' ? 'online' : 'degraded';
      healthDetails = h;
    } catch {
      healthStatus = 'offline';
    }
    // Check if API key exists
    const key = localStorage.getItem('superfood_api_key');
    if (!key) {
      showApiKeyModal.set(true);
    }
  });

  function dismissError() {
    clearError();
  }

  $: toastList = $toasts;
</script>

{#if isLandingPage}
  <!-- Landing page — full standalone layout, no sidebar/navbar -->
  <Router {routes} />
{:else}
  <!-- Dashboard layout with sidebar + navbar -->
  <div class="flex h-screen overflow-hidden bg-surface-50">
    <Sidebar
      bind:open={sidebarOpen}
      {healthStatus}
      on:close={() => (sidebarOpen = false)}
    />

    <div class="flex flex-1 flex-col overflow-hidden lg:pl-64">
      <Navbar
        bind:sidebarOpen
        {healthStatus}
        on:openKeyModal={() => showApiKeyModal.set(true)}
      />

      <main class="flex-1 overflow-y-auto p-4 sm:p-6 lg:p-8">
        {#if $globalError}
          <div class="mb-6 animate-slide-up rounded-xl border border-red-200 bg-red-50 p-4">
            <div class="flex items-start gap-3">
              <svg class="mt-0.5 h-5 w-5 flex-shrink-0 text-red-500" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" d="M12 9v3.75m9-.75a9 9 0 11-18 0 9 9 0 0118 0zm-9 3.75h.008v.008H12v-.008z" />
              </svg>
              <div class="flex-1 text-sm text-red-700">{$globalError}</div>
              <button class="text-red-500 hover:text-red-700" on:click={dismissError}>
                <svg class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor">
                  <path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
            </div>
          </div>
        {/if}

        <Router {routes} />
      </main>
    </div>
  </div>
{/if}

<!-- Toast Notifications (visible everywhere) -->
<div class="fixed bottom-4 right-4 z-50 flex flex-col gap-2">
  {#each toastList as toast (toast.id)}
    <div
      class="animate-slide-up rounded-xl border px-4 py-3 text-sm font-medium shadow-lg transition-all duration-300
        {toast.type === 'success'
          ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
          : toast.type === 'error'
            ? 'border-red-200 bg-red-50 text-red-800'
            : 'border-blue-200 bg-blue-50 text-blue-800'}"
    >
      <div class="flex items-center gap-2">
        {#if toast.type === 'success'}
          <svg class="h-4 w-4 text-emerald-500" fill="none" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" d="M4.5 12.75l6 6 9-13.5" />
          </svg>
        {:else if toast.type === 'error'}
          <svg class="h-4 w-4 text-red-500" fill="none" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12" />
          </svg>
        {:else}
          <svg class="h-4 w-4 text-blue-500" fill="none" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" d="M11.25 11.25l.041-.02a.75.75 0 011.063.852l-.708 2.836a.75.75 0 001.063.853l.041-.021M21 12a9 9 0 11-18 0 9 9 0 0118 0zm-9-3.75h.008v.008H12V8.25z" />
          </svg>
        {/if}
        {toast.message}
      </div>
    </div>
  {/each}
</div>

<!-- ApiKey Modal -->
<ApiKeyModal />

<style>
  :global(body) {
    margin: 0;
    padding: 0;
  }
</style>
