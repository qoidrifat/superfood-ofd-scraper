<script>
  export let total = 0;
  export let limit = 50;
  export let offset = 0;
  export let disabled = false;

  $: totalPages = Math.max(1, Math.ceil(total / limit));
  $: currentPage = Math.floor(offset / limit) + 1;
  $: hasPrev = currentPage > 1;
  $: hasNext = currentPage < totalPages;

  function goTo(page) {
    if (disabled) return;
    const newOffset = (page - 1) * limit;
    if (newOffset !== offset) {
      offset = newOffset;
    }
  }

  // Generate page numbers to display
  $: pages = getPageNumbers(currentPage, totalPages);

  function getPageNumbers(current, total) {
    if (total <= 7) return Array.from({ length: total }, (_, i) => i + 1);
    const pages = [];
    if (current <= 3) {
      pages.push(1, 2, 3, 4, '...', total);
    } else if (current >= total - 2) {
      pages.push(1, '...', total - 3, total - 2, total - 1, total);
    } else {
      pages.push(1, '...', current - 1, current, current + 1, '...', total);
    }
    return pages;
  }

  $: showingFrom = total === 0 ? 0 : offset + 1;
  $: showingTo = Math.min(offset + limit, total);
</script>

{#if total > 0}
  <div class="flex flex-col items-center gap-3 sm:flex-row sm:justify-between">
    <p class="text-sm text-surface-500">
      Showing <span class="font-medium text-surface-700">{showingFrom}</span>
      to <span class="font-medium text-surface-700">{showingTo}</span>
      of <span class="font-medium text-surface-700">{total}</span> results
    </p>

    <nav class="flex items-center gap-1" aria-label="Pagination">
      <!-- Previous -->
      <button
        class="btn-ghost rounded-lg p-2 {!hasPrev || disabled ? 'opacity-40 cursor-not-allowed' : ''}"
        disabled={!hasPrev || disabled}
        on:click={() => goTo(currentPage - 1)}
        aria-label="Previous page"
      >
        <svg class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor">
          <path stroke-linecap="round" stroke-linejoin="round" d="M15.75 19.5L8.25 12l7.5-7.5" />
        </svg>
      </button>

      <!-- Page numbers -->
      {#each pages as page (page)}
        {#if page === '...'}
          <span class="px-2 text-surface-400">…</span>
        {:else}
          <button
            class="btn-ghost min-w-[2.25rem] rounded-lg px-3 py-1.5 text-sm
              {page === currentPage
                ? 'bg-brand-50 text-brand-700 font-semibold'
                : ''}"
            disabled={disabled}
            on:click={() => goTo(page)}
            aria-label={`Page ${page}`}
            aria-current={page === currentPage ? 'page' : undefined}
          >
            {page}
          </button>
        {/if}
      {/each}

      <!-- Next -->
      <button
        class="btn-ghost rounded-lg p-2 {!hasNext || disabled ? 'opacity-40 cursor-not-allowed' : ''}"
        disabled={!hasNext || disabled}
        on:click={() => goTo(currentPage + 1)}
        aria-label="Next page"
      >
        <svg class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor">
          <path stroke-linecap="round" stroke-linejoin="round" d="M8.25 4.5l7.5 7.5-7.5 7.5" />
        </svg>
      </button>
    </nav>
  </div>
{/if}
