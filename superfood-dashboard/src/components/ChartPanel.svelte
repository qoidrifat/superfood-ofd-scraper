<script>
  import { onMount, onDestroy, afterUpdate, tick } from 'svelte';
  import { Chart, registerables } from 'chart.js';

  Chart.register(...registerables);

  /**
   * Props
   * @type {'bar'|'doughnut'|'line'|'pie'} type - Chart type
   * @type {string[]} labels - X-axis / segment labels
   * @type {Array<{label:string,data:number[],backgroundColor?:string[],borderColor?:string[],borderWidth?:number}>} datasets
   * @type {Record<string,any>} options - Merged into Chart.js options
   * @type {string} height - CSS height, e.g. '280px'
   * @type {boolean} showLegend
   */
  export let type = 'bar';
  export let labels = [];
  export let datasets = [];
  export let options = {};
  export let height = '280px';
  export let showLegend = true;
  export let title = '';

  let canvas;
  let chartInstance;
  let container;

  function destroyChart() {
    if (chartInstance) {
      chartInstance.destroy();
      chartInstance = null;
    }
  }

  async function createChart() {
    destroyChart();

    // Wait for DOM
    if (!canvas) return;
    await tick();

    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    // Default options — premium, clean look matching the design system
    const defaultOptions = {
      responsive: true,
      maintainAspectRatio: false,
      animation: {
        duration: 800,
        easing: 'easeOutQuart',
      },
      plugins: {
        legend: {
          display: showLegend,
          position: 'bottom',
          labels: {
            padding: 16,
            usePointStyle: true,
            pointStyle: 'circle',
            font: { family: 'Inter, system-ui, sans-serif', size: 11 },
            color: '#515466', // surface-800
          },
        },
        tooltip: {
          backgroundColor: 'rgba(28,30,42,0.9)',
          titleFont: { family: 'Inter, system-ui, sans-serif', size: 12 },
          bodyFont: { family: 'Inter, system-ui, sans-serif', size: 12 },
          padding: 10,
          cornerRadius: 8,
          boxPadding: 4,
        },
      },
      scales: type === 'doughnut' || type === 'pie' ? undefined : {
        x: {
          grid: { display: false },
          ticks: {
            font: { family: 'Inter, system-ui, sans-serif', size: 11 },
            color: '#9397ad', // surface-500
          },
        },
        y: {
          beginAtZero: true,
          grid: {
            color: 'rgba(208,210,221,0.3)', // surface-300 at 30%
          },
          ticks: {
            font: { family: 'Inter, system-ui, sans-serif', size: 11 },
            color: '#9397ad',
            precision: 0,
          },
        },
      },
    };

    // Deep merge options
    const merged = mergeDeep(defaultOptions, options);

    chartInstance = new Chart(ctx, {
      type,
      data: { labels, datasets },
      options: merged,
    });
  }

  // Simple deep merge utility
  function mergeDeep(target, source) {
    const result = { ...target };
    for (const key of Object.keys(source)) {
      if (source[key] && typeof source[key] === 'object' && !Array.isArray(source[key])) {
        result[key] = mergeDeep(result[key] || {}, source[key]);
      } else {
        result[key] = source[key];
      }
    }
    return result;
  }

  $: if (labels.length && datasets.length) {
    createChart();
  }

  onMount(() => {
    if (labels.length && datasets.length) createChart();
  });

  onDestroy(destroyChart);
</script>

<div class="card">
  {#if title}
    <div class="mb-4 flex items-center justify-between">
      <h3 class="text-sm font-semibold text-surface-900">{title}</h3>
      <div class="flex items-center gap-1.5 rounded-md bg-surface-100 px-2 py-1">
        <span class="h-1.5 w-1.5 rounded-full bg-brand-500" />
        <span class="text-xs font-medium text-surface-500">
          {datasets.reduce((sum, ds) => sum + ds.data.reduce((a, b) => a + b, 0), 0)} total
        </span>
      </div>
    </div>
  {/if}
  <div bind:this={container} style="position:relative;height:{height}" class="chart-container">
    <canvas bind:this={canvas} />
  </div>
</div>

<style>
  .card {
    @apply rounded-xl border border-surface-200 bg-white p-5 shadow-card transition-shadow duration-200;
  }
  :global(.chart-container canvas) {
    max-width: 100%;
    max-height: 100%;
  }
</style>
