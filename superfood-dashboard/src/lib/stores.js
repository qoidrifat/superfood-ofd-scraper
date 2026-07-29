import { writable, derived } from 'svelte/store';

/** Current page name for nav highlighting */
export const currentPage = writable('dashboard');

/** API key state */
export const apiKey = writable(localStorage.getItem('superfood_api_key') || '');
export const hasApiKey = derived(apiKey, ($key) => !!$key);

/** Loading states */
export const isLoading = writable(false);
export const globalError = writable(null);

/** Dashboard overview stats */
export const dashboardStats = writable(null);

/** Restaurant list state */
export const restaurants = writable([]);
export const restaurantsPagination = writable({ total: 0, limit: 50, offset: 0, has_more: false });
export const restaurantsLoading = writable(false);

/** Menu items state */
export const menus = writable([]);
export const menusPagination = writable({ total: 0, limit: 100, offset: 0, has_more: false });
export const menusLoading = writable(false);

/** Promotions state */
export const promotions = writable([]);
export const promotionsPagination = writable({ total: 0, limit: 100, offset: 0, has_more: false });
export const promotionsLoading = writable(false);

/** ApiKeyModal visibility */
export const showApiKeyModal = writable(false);

/** Toast notifications */
export const toasts = writable([]);
let toastId = 0;

export function addToast(message, type = 'success') {
  const id = ++toastId;
  toasts.update((t) => [...t, { id, message, type }]);
  setTimeout(() => {
    toasts.update((t) => t.filter((toast) => toast.id !== id));
  }, 4000);
}

export function clearError() {
  globalError.set(null);
}

/** Scrape filter — set by ScrapePanel when user clicks "View Results" */
export const scrapeFilter = writable(null);
