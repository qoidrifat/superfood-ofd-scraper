<script>
  import { showApiKeyModal, apiKey, addToast } from '../lib/stores.js';
  import { setApiKey } from '../lib/api.js';
  import { onMount } from 'svelte';

  let inputKey = '';
  let visible = false;

  $: if ($showApiKeyModal) {
    visible = true;
    inputKey = $apiKey;
  }

  function save() {
    if (inputKey.trim()) {
      setApiKey(inputKey.trim());
      apiKey.set(inputKey.trim());
      addToast('API key saved successfully', 'success');
    } else {
      setApiKey('');
      apiKey.set('');
      addToast('API key cleared', 'info');
    }
    visible = false;
    showApiKeyModal.set(false);
  }

  function close() {
    visible = false;
    showApiKeyModal.set(false);
  }

  function handleKeydown(e) {
    if (e.key === 'Escape') close();
    if (e.key === 'Enter') save();
  }
</script>

{#if visible}
  <!-- Overlay -->
  <div
    class="fixed inset-0 z-50 flex items-center justify-center bg-black/30 backdrop-blur-sm"
    on:click={close}
    role="dialog"
    aria-modal="true"
    aria-label="API Key Settings"
  >
    <!-- Modal -->
    <div
      class="mx-4 w-full max-w-md animate-slide-up rounded-2xl border border-surface-200 bg-white p-6 shadow-modal"
      on:click|stopPropagation
    >
      <div class="mb-6">
        <h2 class="text-lg font-semibold text-surface-900">API Key Settings</h2>
        <p class="mt-1 text-sm text-surface-500">
          Your API key is stored locally in your browser and sent with every request via the
          <code class="rounded bg-surface-100 px-1.5 py-0.5 text-xs font-mono text-surface-700">X-API-Key</code>
          header.
        </p>
      </div>

      <div class="mb-6">
        <label for="api-key-input" class="mb-2 block text-sm font-medium text-surface-700">API Key</label>
        <input
          id="api-key-input"
          type="text"
          class="input font-mono text-sm"
          placeholder="Enter your API key..."
          bind:value={inputKey}
          on:keydown={handleKeydown}
          autofocus
        />
        {#if !inputKey}
          <p class="mt-2 text-xs text-amber-600">
            Set <code class="rounded bg-amber-50 px-1 py-0.5 font-mono">API_KEY_REQUIRED=false</code> in your backend
            <code class="rounded bg-amber-50 px-1 py-0.5 font-mono">.env</code> to disable authentication for local development.
          </p>
        {/if}
      </div>

      <div class="flex items-center justify-end gap-3">
        <button class="btn-secondary" on:click={close}>Cancel</button>
        <button class="btn-primary" on:click={save}>Save Key</button>
      </div>
    </div>
  </div>
{/if}
