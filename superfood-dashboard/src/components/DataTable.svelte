<script>
  export let columns = []; // { key, label, format?, class? }
  export let rows = [];
  export let loading = false;
  export let emptyMessage = 'No data found.';
  export let onRowClick = null;

  function formatCell(row, col) {
    const val = row[col.key];
    if (col.format) return col.format(val);
    if (val === null || val === undefined) return '—';
    return String(val);
  }
</script>

<div class="overflow-hidden rounded-xl border border-surface-200 bg-white">
  {#if loading}
    <!-- Skeleton loading state -->
    <div class="p-4">
      {#each { length: 5 } as _, i}
        <div class="flex items-center gap-4 py-3 {i > 0 ? 'border-t border-surface-100' : ''}">
          {#each columns as col}
            <div class="skeleton h-4 w-{24 + i * 4}px flex-1"></div>
          {/each}
        </div>
      {/each}
    </div>
  {:else if rows.length === 0}
    <!-- Empty state -->
    <div class="flex flex-col items-center justify-center py-16">
      <svg class="mb-4 h-12 w-12 text-surface-300" fill="none" viewBox="0 0 24 24" stroke-width="1" stroke="currentColor">
        <path stroke-linecap="round" stroke-linejoin="round" d="M20.25 7.5l-.625 10.632a2.25 2.25 0 01-2.247 2.118H6.622a2.25 2.25 0 01-2.247-2.118L3.75 7.5m6 4.125l2.25 2.25m0 0l2.25 2.25M12 11.625l2.25-2.25M12 11.625l-2.25 2.25M3.375 7.5h17.25c.621 0 1.125-.504 1.125-1.125v-1.5c0-.621-.504-1.125-1.125-1.125H3.375c-.621 0-1.125.504-1.125 1.125v1.5c0 .621.504 1.125 1.125 1.125z" />
      </svg>
      <p class="text-sm text-surface-400">{emptyMessage}</p>
    </div>
  {:else}
    <!-- Table -->
    <div class="overflow-x-auto">
      <table class="min-w-full divide-y divide-surface-200">
        <thead>
          <tr class="bg-surface-50">
            {#each columns as col}
              <th
                scope="col"
                class="px-4 py-3.5 text-left text-xs font-semibold uppercase tracking-wider text-surface-500 {col.class || ''}"
              >
                {col.label}
              </th>
            {/each}
          </tr>
        </thead>
        <tbody class="divide-y divide-surface-100">
          {#each rows as row, i}
            <tr
              class="transition-colors hover:bg-brand-50/50 {onRowClick ? 'cursor-pointer' : ''}"
              on:click={onRowClick ? () => onRowClick(row) : undefined}
            >
              {#each columns as col}
                <td class="whitespace-nowrap px-4 py-3 text-sm text-surface-700 {col.class || ''}">
                  {#if col.component}
                    <svelte:component this={col.component} value={row[col.key]} />
                  {:else}
                    {formatCell(row, col)}
                  {/if}
                </td>
              {/each}
            </tr>
          {/each}
        </tbody>
      </table>
    </div>
  {/if}
</div>
