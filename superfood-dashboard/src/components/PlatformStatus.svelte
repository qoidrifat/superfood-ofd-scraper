<script>
  /**
   * PlatformStatus — Visual matrix showing the acquisition status for each
   * OFD platform across public scraping and merchant portal lanes.
   *
   * This is the single source of truth for communicating platform compatibility
   * to dashboard users, recruiters, and technical reviewers.
   */

  const platforms = [
    {
      name: 'GrabFood',
      logo: 'GF',
      logoSrc: '/logos/grab.svg',
      color: '#00b14f',
      bgColor: 'bg-blue-50',
      borderColor: 'border-blue-200',
      publicScraping: {
        status: 'limited', // 'available' | 'limited' | 'blocked' | 'unavailable'
        label: 'Requires Residential Proxy',
        detail: 'Single-shot works. 429 on burst from datacenter IP. Production needs Bright Data / Smartproxy ID pool.',
      },
      merchantPortal: {
        status: 'ready',
        label: 'Production Ready',
        detail: 'GrabMerchant portal via merchant.grab.com. JWT-based auth, auto session refresh, encrypted vault.',
      },
      production: {
        tier: 'Tier 3',
        label: 'Via Merchant Portal',
        recommendation: 'Recommended primary lane',
      },
    },
    {
      name: 'GoFood',
      logo: 'GF',
      logoSrc: '/logos/gofood.svg',
      color: '#e4121a',
      bgColor: 'bg-emerald-50',
      borderColor: 'border-emerald-200',
      publicScraping: {
        status: 'blocked',
        label: 'Blocked by WAF',
        detail: 'Tencent Cloud EdgeOne WAF + Akamai. All datacenter IPs blocked. May work with premium residential exits.',
      },
      merchantPortal: {
        status: 'ready',
        label: 'Production Ready',
        detail: 'GoBiz portal via gobiz.co.id. Playwright login flow, encrypted session storage, OTP support.',
      },
      production: {
        tier: 'Tier 3',
        label: 'Via Merchant Portal',
        recommendation: 'Recommended primary lane',
      },
    },
    {
      name: 'ShopeeFood',
      logo: 'SF',
      logoSrc: '/logos/shopeefood.svg',
      color: '#ee4d2d',
      bgColor: 'bg-orange-50',
      borderColor: 'border-orange-200',
      publicScraping: {
        status: 'unavailable',
        label: 'Web Endpoint Unavailable',
        detail: 'shopeefood.co.id domain decommissioned. Service exists only inside Shopee mobile app. Web scraping not possible.',
      },
      merchantPortal: {
        status: 'ready',
        label: 'Production Ready',
        detail: 'Shopee Seller Center via seller.shopee.co.id. TOTP 2FA handled via encrypted vault seeds.',
      },
      production: {
        tier: 'Tier 3',
        label: 'Via Merchant Portal',
        recommendation: 'Recommended primary lane',
      },
    },
  ];

  const statusConfig = {
    ready: {
      icon: 'check',
      bg: 'bg-emerald-100',
      text: 'text-emerald-800',
      dot: 'bg-emerald-500',
    },
    limited: {
      icon: 'warning',
      bg: 'bg-amber-100',
      text: 'text-amber-800',
      dot: 'bg-amber-500',
    },
    blocked: {
      icon: 'x',
      bg: 'bg-red-100',
      text: 'text-red-800',
      dot: 'bg-red-500',
    },
    unavailable: {
      icon: 'x',
      bg: 'bg-surface-100',
      text: 'text-surface-500',
      dot: 'bg-surface-400',
    },
  };
</script>

<div class="space-y-4">
  <div class="flex items-center gap-2">
    <h3 class="text-base font-semibold text-surface-900">Platform Status</h3>
    <span class="rounded-full bg-brand-100 px-2 py-0.5 text-xs font-medium text-brand-700">Production</span>
  </div>

  <div class="grid gap-4">
    {#each platforms as platform}
      <div
        class="card border-l-4 overflow-hidden transition-shadow hover:shadow-md"
        style="border-left-color: {platform.color}"
      >
        <div class="flex items-start justify-between">
          <div class="flex items-center gap-3">
            <div
              class="flex h-9 w-9 items-center justify-center rounded-lg bg-white p-1.5 shadow-sm ring-1 ring-surface-200"
            >
              <img src={platform.logoSrc} alt="{platform.name}" class="h-full w-full object-contain" on:error={(e) => e.target.style.display='none'} />
            </div>
            <div>
              <h4 class="font-semibold text-surface-900">{platform.name}</h4>
              <p class="text-xs text-surface-500">{platform.production.recommendation}</p>
            </div>
          </div>
          <span
            class="rounded-full bg-brand-100 px-2.5 py-0.5 text-xs font-semibold text-brand-700"
          >
            {platform.production.tier}
          </span>
        </div>

        <!-- Lanes grid -->
        <div class="mt-4 grid gap-3 sm:grid-cols-2">
          <!-- Public Scraping lane -->
          <div class="rounded-lg border border-surface-200 bg-surface-50/50 p-3">
            <div class="mb-2 flex items-center gap-2">
              <span
                class="h-2 w-2 rounded-full {statusConfig[platform.publicScraping.status].dot}"
              ></span>
              <span class="text-xs font-medium text-surface-700">Public Scraping</span>
            </div>
            <span
              class="inline-block rounded-md px-2 py-0.5 text-xs font-medium {statusConfig[platform.publicScraping.status].bg} {statusConfig[platform.publicScraping.status].text}"
            >
              {platform.publicScraping.label}
            </span>
            <p class="mt-1.5 text-xs text-surface-500 leading-relaxed">
              {platform.publicScraping.detail}
            </p>
          </div>

          <!-- Merchant Portal lane -->
          <div class="rounded-lg border border-emerald-200 bg-emerald-50/50 p-3">
            <div class="mb-2 flex items-center gap-2">
              <span class="h-2 w-2 rounded-full bg-emerald-500"></span>
              <span class="text-xs font-medium text-emerald-700">Merchant Portal</span>
            </div>
            <span class="inline-block rounded-md bg-emerald-100 px-2 py-0.5 text-xs font-medium text-emerald-800">
              {platform.merchantPortal.label}
            </span>
            <p class="mt-1.5 text-xs text-surface-500 leading-relaxed">
              {platform.merchantPortal.detail}
            </p>
          </div>
        </div>

        <!-- Infrastructure note -->
        {#if platform.publicScraping.status === 'limited'}
          <div class="mt-3 flex items-start gap-2 rounded-lg bg-amber-50 p-2.5">
            <svg class="mt-0.5 h-4 w-4 flex-shrink-0 text-amber-500" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" d="M12 9v3.75m9-.75a9 9 0 11-18 0 9 9 0 0118 0zm-9 3.75h.008v.008H12v-.008z" />
            </svg>
            <p class="text-xs text-amber-700">
              Requires residential proxy pool. Configure <code class="rounded bg-amber-100 px-1">PROXY_POOL_URL</code> in .env to enable.
            </p>
          </div>
        {/if}
      </div>
    {/each}
  </div>

  <!-- Summary note -->
  <div class="rounded-lg border border-brand-100 bg-brand-50/30 p-3">
    <p class="text-xs text-surface-600 leading-relaxed">
      <span class="font-semibold">Production recommendation:</span>
      All three platforms are production-ready via
      <span class="font-semibold">Merchant Portal Integration (Tier 3)</span>.
      Public scraping is available as a fallback for GrabFood (with proxy) and
      documented for GoFood and ShopeeFood but limited by third-party anti-bot systems.
    </p>
  </div>
</div>

<style>
  .card {
    background-color: white;
    border-radius: 0.75rem;
    padding: 1rem;
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.06);
    border: 1px solid #e5e7eb;
  }
</style>
