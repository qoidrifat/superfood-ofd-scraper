<script>
  export let label = '';
  export let value = '';
  export let icon = '';
  export let trend = null; // { direction: 'up'|'down', text: '' }
  export let color = 'brand';

  const colorClasses = {
    brand: 'bg-brand-50 text-brand-600',
    emerald: 'bg-emerald-50 text-emerald-600',
    amber: 'bg-amber-50 text-amber-600',
    blue: 'bg-blue-50 text-blue-600',
    rose: 'bg-rose-50 text-rose-600',
    violet: 'bg-violet-50 text-violet-600',
  };
</script>

<div class="card-hover group animate-fade-in">
  <div class="flex items-start justify-between">
    <div class="flex-1">
      <p class="text-sm font-medium text-surface-500">{label}</p>
      <p class="mt-2 text-2xl font-semibold tracking-tight text-surface-900">{value}</p>
      {#if trend}
        <div class="mt-1 flex items-center gap-1">
          {#if trend.direction === 'up'}
            <svg class="h-4 w-4 text-emerald-500" fill="none" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" d="M2.25 18L9 11.25l4.306 4.307a11.95 11.95 0 015.814-5.519l2.74-1.22m0 0l-5.94-2.28m5.94 2.28l-2.28 5.941" />
            </svg>
          {:else if trend.direction === 'down'}
            <svg class="h-4 w-4 text-red-500" fill="none" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" d="M2.25 6L9 12.75l4.286-4.286a11.948 11.948 0 015.306 1.162l2.288 1.163m0 0l-5.94 2.28m5.94-2.28v5.52" />
            </svg>
          {/if}
          <span class="text-xs font-medium text-surface-500">{trend.text}</span>
        </div>
      {/if}
    </div>
    {#if icon}
      <div class="rounded-xl p-3 transition-colors {colorClasses[color] || colorClasses.brand}">
        <svg class="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor">
          <path stroke-linecap="round" stroke-linejoin="round" d={icon} />
        </svg>
      </div>
    {/if}
  </div>
</div>
