<script>
  import { onMount } from 'svelte';
  import { addToast } from '../lib/stores.js';
  import { fetchRestaurants } from '../lib/api.js';
  import {
    fetchMerchantAccounts,
    onboardMerchant,
    deleteMerchantAccount,
    triggerMerchantLogin,
    storeMerchantTotp,
  } from '../lib/api.js';

  // ── State ───────────────────────────────────────────────────────
  let accounts = [];
  let restaurants = [];
  let loading = true;
  let showOnboardForm = false;

  // Onboard form
  let onboard = {
    restaurant_pk: '',
    platform: 'grabfood',
    login_handle: '',
    login_secret: '',
    totp_seed: '',
    totp_label: '',
  };
  let onboarding = false;

  // TOTP modal
  let totpAccount = null;
  let totpSeed = '';
  let totpLabel = '';
  let savingTotp = false;

  // Login in progress
  let loggingIn = null;
  let loginResult = null;

  // ── Lifecycle ────────────────────────────────────────────────────
  onMount(async () => {
    try {
      const [a, r] = await Promise.all([
        fetchMerchantAccounts(),
        fetchRestaurants({ limit: 200 }),
      ]);
      accounts = a || [];
      restaurants = r.data || [];
    } catch (e) {
      addToast(e.message, 'error');
    } finally {
      loading = false;
    }
  });

  // ── Actions ──────────────────────────────────────────────────────
  async function handleOnboard() {
    onboarding = true;
    try {
      const body = {
        restaurant_pk: parseInt(onboard.restaurant_pk, 10),
        platform: onboard.platform,
        login_handle: onboard.login_handle,
        login_secret: onboard.login_secret,
      };
      if (onboard.totp_seed && onboard.totp_label) {
        body.totp_seed = onboard.totp_seed;
        body.totp_label = onboard.totp_label;
      }
      const result = await onboardMerchant(body);
      accounts = [result, ...accounts];
      showOnboardForm = false;
      onboard = { restaurant_pk: '', platform: 'grabfood', login_handle: '', login_secret: '', totp_seed: '', totp_label: '' };
      addToast(`Merchant account registered for ${result.login_handle}`, 'success');
    } catch (e) {
      addToast(`Onboarding failed: ${e.message}`, 'error');
    } finally {
      onboarding = false;
    }
  }

  async function handleLogin(account) {
    loggingIn = account.id;
    loginResult = null;
    try {
      const result = await triggerMerchantLogin(account.id);
      loginResult = result;
      if (result.success) {
        addToast(`Login successful for ${account.login_handle}`, 'success');
        const a = await fetchMerchantAccounts();
        accounts = a || [];
      } else {
        addToast(`Login failed: ${result.message}`, 'error');
      }
    } catch (e) {
      addToast(`Login error: ${e.message}`, 'error');
    } finally {
      loggingIn = null;
    }
  }

  async function handleDelete(account) {
    if (!confirm(`Remove merchant account for ${account.login_handle}? This cannot be undone.`)) return;
    try {
      await deleteMerchantAccount(account.id);
      accounts = accounts.filter((a) => a.id !== account.id);
      addToast('Account removed', 'success');
    } catch (e) {
      addToast(`Delete failed: ${e.message}`, 'error');
    }
  }

  async function handleStoreTotp() {
    if (!totpAccount) return;
    savingTotp = true;
    try {
      const result = await storeMerchantTotp(totpAccount.id, {
        totp_seed: totpSeed,
        totp_label: totpLabel,
      });
      accounts = accounts.map((a) => (a.id === result.id ? result : a));
      addToast('TOTP seed stored successfully', 'success');
      totpAccount = null;
      totpSeed = '';
      totpLabel = '';
    } catch (e) {
      addToast(`Failed to store TOTP: ${e.message}`, 'error');
    } finally {
      savingTotp = false;
    }
  }

  // ── Helpers ──────────────────────────────────────────────────────
  const platformLabels = {
    grabfood: 'GrabFood',
    gofood: 'GoFood',
    shopeefood: 'ShopeeFood',
  };
  const platformLogos = {
    grabfood: '/logos/grab.svg',
    gofood: '/logos/gofood.svg',
    shopeefood: '/logos/shopeefood.svg',
  };
  const platformColors = {
    grabfood: 'bg-green-100 text-green-700 border-green-200',
    gofood: 'bg-red-100 text-red-700 border-red-200',
    shopeefood: 'bg-orange-100 text-orange-700 border-orange-200',
  };

  function getRestaurantName(pk) {
    const r = restaurants.find((r) => r.id === pk);
    return r ? r.restaurant_name : `Restaurant #${pk}`;
  }

  function formatDate(d) {
    if (!d) return '-';
    return new Date(d).toLocaleString('id-ID', {
      dateStyle: 'medium',
      timeStyle: 'short',
    });
  }
</script>

<div class="mx-auto max-w-5xl">
  <!-- Header -->
  <div class="mb-8 flex items-center justify-between">
    <div>
      <h1 class="text-2xl font-bold text-surface-900">Merchant Onboarding</h1>
      <p class="mt-1 text-sm text-surface-500">
        Register merchant portal accounts for self-serve data access via GoBiz, GrabMerchant, or Shopee Seller Center.
      </p>
    </div>
    <button
      class="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition-all hover:bg-brand-700 hover:shadow-md active:scale-[0.97]"
      on:click={() => (showOnboardForm = !showOnboardForm)}
    >
      <svg class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor">
        <path stroke-linecap="round" stroke-linejoin="round" d="M12 4.5v15m7.5-7.5h-15" />
      </svg>
      {showOnboardForm ? 'Cancel' : 'New Account'}
    </button>
  </div>

  <!-- Onboard Form -->
  {#if showOnboardForm}
    <div class="mb-8 animate-slide-up rounded-2xl border border-brand-200 bg-white p-6 shadow-sm">
      <h2 class="mb-4 text-lg font-semibold text-surface-900">Register Merchant Portal Account</h2>
      <form on:submit|preventDefault={handleOnboard} class="space-y-4">
        <div class="grid grid-cols-1 gap-4 md:grid-cols-2">
          <!-- Restaurant -->
          <div>
            <label class="mb-1.5 block text-sm font-medium text-surface-700">Restaurant</label>
            <select
              class="w-full rounded-lg border border-surface-300 bg-white px-3 py-2.5 text-sm text-surface-900 transition-colors focus:border-brand-400 focus:outline-none focus:ring-2 focus:ring-brand-100"
              bind:value={onboard.restaurant_pk}
              required
            >
              <option value="">Select restaurant...</option>
              {#each restaurants as r}
                <option value={r.id}>{r.restaurant_name} ({r.platform})</option>
              {/each}
            </select>
          </div>

          <!-- Platform -->
          <div>
            <label class="mb-1.5 block text-sm font-medium text-surface-700">Platform</label>
            <div class="relative">
              <select
                class="w-full rounded-lg border border-surface-300 bg-white py-2.5 pl-10 pr-3 text-sm text-surface-900 transition-colors focus:border-brand-400 focus:outline-none focus:ring-2 focus:ring-brand-100"
                bind:value={onboard.platform}
              >
                <option value="grabfood">GrabFood (GrabMerchant)</option>
                <option value="gofood">GoFood (GoBiz)</option>
                <option value="shopeefood">ShopeeFood (Seller Center)</option>
              </select>
              <div class="pointer-events-none absolute inset-y-0 left-0 flex items-center pl-3">
                <img
                  src={platformLogos[onboard.platform]}
                  alt={platformLabels[onboard.platform]}
                  class="h-5 w-5 object-contain"
                  on:error={(e) => e.target.style.display='none'}
                />
              </div>
            </div>
          </div>

          <!-- Login Handle -->
          <div>
            <label class="mb-1.5 block text-sm font-medium text-surface-700">Login Handle</label>
            <input
              type="text"
              class="w-full rounded-lg border border-surface-300 px-3 py-2.5 text-sm text-surface-900 transition-colors placeholder:text-surface-400 focus:border-brand-400 focus:outline-none focus:ring-2 focus:ring-brand-100"
              placeholder="Email / phone / merchant ID"
              bind:value={onboard.login_handle}
              required
            />
          </div>

          <!-- Login Secret -->
          <div>
            <label class="mb-1.5 block text-sm font-medium text-surface-700">
              Login Secret
              <span class="text-xs text-surface-400">(encrypted at rest)</span>
            </label>
            <input
              type="password"
              class="w-full rounded-lg border border-surface-300 px-3 py-2.5 text-sm text-surface-900 transition-colors placeholder:text-surface-400 focus:border-brand-400 focus:outline-none focus:ring-2 focus:ring-brand-100"
              placeholder="Password / API key"
              bind:value={onboard.login_secret}
              required
            />
          </div>
        </div>

        <!-- TOTP Section -->
        <details class="rounded-lg border border-surface-200 bg-surface-50 p-4">
          <summary class="cursor-pointer text-sm font-medium text-surface-700">
            Configure TOTP (2FA) — Optional
          </summary>
          <div class="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
            <div>
              <label class="mb-1.5 block text-sm font-medium text-surface-700">TOTP Seed (Base32)</label>
              <input
                type="text"
                class="w-full rounded-lg border border-surface-300 px-3 py-2.5 text-sm text-surface-900 transition-colors placeholder:text-surface-400 focus:border-brand-400 focus:outline-none focus:ring-2 focus:ring-brand-100"
                placeholder="JBSWY3DPEHPK3PXP"
                bind:value={onboard.totp_seed}
              />
            </div>
            <div>
              <label class="mb-1.5 block text-sm font-medium text-surface-700">TOTP Label</label>
              <input
                type="text"
                class="w-full rounded-lg border border-surface-300 px-3 py-2.5 text-sm text-surface-900 transition-colors placeholder:text-surface-400 focus:border-brand-400 focus:outline-none focus:ring-2 focus:ring-brand-100"
                placeholder="e.g. Shopee Seller Center"
                bind:value={onboard.totp_label}
              />
            </div>
          </div>
        </details>

        <div class="flex justify-end gap-3 pt-2">
          <button
            type="button"
            class="rounded-lg border border-surface-300 bg-white px-4 py-2.5 text-sm font-medium text-surface-700 transition-colors hover:bg-surface-50"
            on:click={() => (showOnboardForm = false)}
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={onboarding}
            class="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-6 py-2.5 text-sm font-semibold text-white shadow-sm transition-all hover:bg-brand-700 hover:shadow-md active:scale-[0.97] disabled:cursor-not-allowed disabled:opacity-50"
          >
            {#if onboarding}
              <svg class="h-4 w-4 animate-spin" fill="none" viewBox="0 0 24 24">
                <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4" />
                <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
              </svg>
              Registering...
            {:else}
              Register Account
            {/if}
          </button>
        </div>
      </form>
    </div>
  {/if}

  <!-- Loading State -->
  {#if loading}
    <div class="space-y-4">
      {#each [1, 2, 3] as _}
        <div class="animate-pulse rounded-2xl border border-surface-200 bg-white p-6">
          <div class="mb-3 h-5 w-48 rounded bg-surface-200"></div>
          <div class="mb-2 h-4 w-32 rounded bg-surface-100"></div>
          <div class="h-4 w-64 rounded bg-surface-100"></div>
        </div>
      {/each}
    </div>

  {:else if accounts.length === 0}
    <div class="flex flex-col items-center justify-center rounded-2xl border-2 border-dashed border-surface-300 bg-white px-6 py-16">
      <div class="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-brand-50 text-brand-600">
        <svg class="h-7 w-7" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor">
          <path stroke-linecap="round" stroke-linejoin="round" d="M15.75 6a3.75 3.75 0 11-7.5 0 3.75 3.75 0 017.5 0zM4.501 20.118a7.5 7.5 0 0114.998 0A17.933 17.933 0 0112 21.75c-2.676 0-5.216-.584-7.499-1.632z" />
        </svg>
      </div>
      <h3 class="text-lg font-semibold text-surface-900">No Merchant Accounts</h3>
      <p class="mt-1 max-w-sm text-center text-sm text-surface-500">
        Register a merchant portal account to enable self-serve data access. Click "New Account" to get started.
      </p>
    </div>

  {:else}
    <div class="space-y-4">
      {#each accounts as account}
        <div class="rounded-2xl border border-surface-200 bg-white p-6 shadow-sm transition-shadow hover:shadow-md">
          <div class="flex items-start justify-between">
            <div class="min-w-0 flex-1">
              <div class="flex items-center gap-3">
                <h3 class="text-base font-semibold text-surface-900">{account.login_handle}</h3>
                <span
                  class="inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium {platformColors[account.platform] || 'bg-surface-100 text-surface-700 border-surface-200'}"
                >
                  {platformLabels[account.platform] || account.platform}
                </span>
              </div>
              <p class="mt-1 text-sm text-surface-500">
                {getRestaurantName(account.restaurant_pk)}
              </p>
            </div>
            <div class="flex items-center gap-2">
              {#if account.has_valid_session}
                <span class="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700">
                  <span class="h-1.5 w-1.5 rounded-full bg-emerald-500"></span>
                  Session Active
                </span>
              {:else}
                <span class="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-700">
                  <span class="h-1.5 w-1.5 rounded-full bg-amber-400"></span>
                  No Session
                </span>
              {/if}
            </div>
          </div>

          <div class="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-4">
            <div>
              <p class="text-xs font-medium text-surface-400">TOTP</p>
              <p class="mt-0.5 text-sm text-surface-700">
                {#if account.totp_label}
                  <span class="inline-flex items-center gap-1">
                    <svg class="h-3.5 w-3.5 text-emerald-500" fill="none" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor">
                      <path stroke-linecap="round" stroke-linejoin="round" d="M9 12.75L11.25 15 15 9.75M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                    </svg>
                    {account.totp_label}
                  </span>
                {:else}
                  <span class="text-surface-400">Not configured</span>
                {/if}
              </p>
            </div>
            <div>
              <p class="text-xs font-medium text-surface-400">Session Expires</p>
              <p class="mt-0.5 text-sm text-surface-700">
                {account.session_expires_at ? formatDate(account.session_expires_at) : '\u2014'}
              </p>
            </div>
            <div>
              <p class="text-xs font-medium text-surface-400">Last Login</p>
              <p class="mt-0.5 text-sm text-surface-700">
                {account.last_login_at ? formatDate(account.last_login_at) : '\u2014'}
              </p>
            </div>
            <div>
              <p class="text-xs font-medium text-surface-400">Created</p>
              <p class="mt-0.5 text-sm text-surface-700">{formatDate(account.created_at)}</p>
            </div>
          </div>

          <div class="mt-4 flex flex-wrap items-center gap-2 border-t border-surface-100 pt-4">
            <button
              class="inline-flex items-center gap-1.5 rounded-lg bg-brand-50 px-3 py-1.5 text-sm font-medium text-brand-700 transition-colors hover:bg-brand-100 disabled:cursor-not-allowed disabled:opacity-50"
              disabled={loggingIn === account.id}
              on:click={() => handleLogin(account)}
            >
              {#if loggingIn === account.id}
                <svg class="h-3.5 w-3.5 animate-spin" fill="none" viewBox="0 0 24 24">
                  <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4" />
                  <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
                </svg>
                Logging in...
              {:else}
                <svg class="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor">
                  <path stroke-linecap="round" stroke-linejoin="round" d="M15.75 9V5.25A2.25 2.25 0 0013.5 3h-6a2.25 2.25 0 00-2.25 2.25v13.5A2.25 2.25 0 007.5 21h6a2.25 2.25 0 002.25-2.25V15m3 0l3-3m0 0l-3-3m3 3H9" />
                </svg>
                Login
              {/if}
            </button>

            <button
              class="inline-flex items-center gap-1.5 rounded-lg border border-surface-200 bg-white px-3 py-1.5 text-sm font-medium text-surface-700 transition-colors hover:bg-surface-50"
              on:click={() => {
                totpAccount = account;
                totpSeed = '';
                totpLabel = '';
              }}
            >
              <svg class="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" d="M16.5 10.5V6.75a4.5 4.5 0 10-9 0v3.75m-.75 11.25h10.5a2.25 2.25 0 002.25-2.25v-6.75a2.25 2.25 0 00-2.25-2.25H6.75a2.25 2.25 0 00-2.25 2.25v6.75a2.25 2.25 0 002.25 2.25z" />
              </svg>
              {account.totp_label ? 'Update TOTP' : 'Add TOTP'}
            </button>

            <button
              class="ml-auto inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium text-red-600 transition-colors hover:bg-red-50"
              on:click={() => handleDelete(account)}
            >
              <svg class="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" d="M14.74 9l-.346 9m-4.788 0L9.26 9m9.968-3.21c.342.052.682.107 1.022.166m-1.022-.165L18.16 19.673a2.25 2.25 0 01-2.244 2.077H8.084a2.25 2.25 0 01-2.244-2.077L4.772 5.79m14.456 0a48.108 48.108 0 00-3.478-.397m-12 .562c.34-.059.68-.114 1.022-.165m0 0a48.11 48.11 0 013.478-.397m7.5 0v-.916c0-1.18-.91-2.164-2.09-2.201a51.964 51.964 0 00-3.32 0c-1.18.037-2.09 1.022-2.09 2.201v.916m7.5 0a48.667 48.667 0 00-7.5 0" />
              </svg>
              Remove
            </button>
          </div>

          {#if loginResult && loggingIn === null}
            <div class="mt-3 rounded-lg border {loginResult.success ? 'border-emerald-200 bg-emerald-50' : 'border-red-200 bg-red-50'} p-3 text-sm {loginResult.success ? 'text-emerald-700' : 'text-red-700'}">
              {loginResult.message}
            </div>
          {/if}
        </div>
      {/each}
    </div>
  {/if}
</div>

<!-- TOTP Modal -->
{#if totpAccount}
  <div class="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm">
    <div class="mx-4 w-full max-w-md animate-scale-in rounded-2xl border border-surface-200 bg-white p-6 shadow-xl">
      <div class="mb-4">
        <h2 class="text-lg font-semibold text-surface-900">Configure TOTP</h2>
        <p class="mt-1 text-sm text-surface-500">
          {totpAccount.login_handle} — {platformLabels[totpAccount.platform] || totpAccount.platform}
        </p>
      </div>

      <form on:submit|preventDefault={handleStoreTotp} class="space-y-4">
        <div>
          <label class="mb-1.5 block text-sm font-medium text-surface-700">TOTP Seed (Base32)</label>
          <input
            type="text"
            class="w-full rounded-lg border border-surface-300 px-3 py-2.5 text-sm text-surface-900 transition-colors placeholder:text-surface-400 focus:border-brand-400 focus:outline-none focus:ring-2 focus:ring-brand-100 font-mono"
            placeholder="JBSWY3DPEHPK3PXP"
            bind:value={totpSeed}
            required
          />
          <p class="mt-1 text-xs text-surface-400">
            Found in the QR code or manual entry key from the authenticator app setup.
          </p>
        </div>
        <div>
          <label class="mb-1.5 block text-sm font-medium text-surface-700">Label</label>
          <input
            type="text"
            class="w-full rounded-lg border border-surface-300 px-3 py-2.5 text-sm text-surface-900 transition-colors placeholder:text-surface-400 focus:border-brand-400 focus:outline-none focus:ring-2 focus:ring-brand-100"
            placeholder="e.g. Shopee Seller Center"
            bind:value={totpLabel}
            required
          />
        </div>

        <div class="flex justify-end gap-3 pt-2">
          <button
            type="button"
            class="rounded-lg border border-surface-300 bg-white px-4 py-2.5 text-sm font-medium text-surface-700 transition-colors hover:bg-surface-50"
            on:click={() => (totpAccount = null)}
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={savingTotp}
            class="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition-all hover:bg-brand-700 active:scale-[0.97] disabled:cursor-not-allowed disabled:opacity-50"
          >
            {#if savingTotp}
              <svg class="h-4 w-4 animate-spin" fill="none" viewBox="0 0 24 24">
                <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4" />
                <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
              </svg>
              Saving...
            {:else}
              Save TOTP
            {/if}
          </button>
        </div>
      </form>
    </div>
  </div>
{/if}
