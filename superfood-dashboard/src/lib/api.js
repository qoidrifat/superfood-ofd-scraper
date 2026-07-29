/**
 * SuperFood API client — wraps fetch with auth headers, error handling,
 * and pagination metadata parsing.
 */
const API_BASE = '/api';

// ── Config ─────────────────────────────────────────────────────────────────────

let _apiKey = localStorage.getItem('superfood_api_key') || '';

export function getApiKey() {
  return _apiKey;
}

export function setApiKey(key) {
  _apiKey = key;
  if (key) {
    localStorage.setItem('superfood_api_key', key);
  } else {
    localStorage.removeItem('superfood_api_key');
  }
}

export function hasApiKey() {
  return !!_apiKey;
}

// ── Request helpers ────────────────────────────────────────────────────────────

function headers(extra = {}) {
  const h = { 'Content-Type': 'application/json', ...extra };
  if (_apiKey) h['X-API-Key'] = _apiKey;
  return h;
}

async function handleResponse(resp) {
  if (resp.status === 401) {
    throw new ApiError('Missing or invalid API key. Set your key in Settings.', 401);
  }
  if (resp.status === 403) {
    throw new ApiError('API key rejected. Check your key and try again.', 403);
  }
  if (resp.status === 429) {
    throw new ApiError('Rate limit exceeded. Please wait before retrying.', 429);
  }
  if (!resp.ok) {
    const body = await resp.json().catch(() => ({}));
    throw new ApiError(body.detail || body.error || `Request failed (${resp.status})`, resp.status);
  }
  const ct = resp.headers.get('content-type') || '';
  if (ct.includes('json')) return resp.json();
  return resp;
}

class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

export { ApiError };

// ── Endpoints ──────────────────────────────────────────────────────────────────

export async function fetchRestaurants(params = {}) {
  const qs = new URLSearchParams();
  if (params.platform) qs.set('platform', params.platform);
  if (params.city) qs.set('city', params.city);
  if (params.min_rating != null) qs.set('min_rating', params.min_rating);
  qs.set('limit', String(params.limit || 50));
  qs.set('offset', String(params.offset || 0));

  const resp = await fetch(`${API_BASE}/v1/restaurants?${qs}`, { headers: headers() });
  return handleResponse(resp);
}

export async function fetchRestaurantDetail(id) {
  const resp = await fetch(`${API_BASE}/v1/restaurants/${id}`, { headers: headers() });
  return handleResponse(resp);
}

export async function fetchMenus(params = {}) {
  const qs = new URLSearchParams();
  if (params.platform) qs.set('platform', params.platform);
  if (params.city) qs.set('city', params.city);
  if (params.restaurant_id) qs.set('restaurant_id', params.restaurant_id);
  if (params.is_promo != null) qs.set('is_promo', params.is_promo);
  qs.set('limit', String(params.limit || 100));
  qs.set('offset', String(params.offset || 0));

  const resp = await fetch(`${API_BASE}/v1/menus?${qs}`, { headers: headers() });
  return handleResponse(resp);
}

export async function fetchPromotions(params = {}) {
  const qs = new URLSearchParams();
  if (params.platform) qs.set('platform', params.platform);
  if (params.restaurant_id) qs.set('restaurant_id', params.restaurant_id);
  qs.set('limit', String(params.limit || 100));
  qs.set('offset', String(params.offset || 0));

  const resp = await fetch(`${API_BASE}/v1/promotions?${qs}`, { headers: headers() });
  return handleResponse(resp);
}

export async function fetchExport(entity, format) {
  const resp = await fetch(`${API_BASE}/v1/exports/${format}?entity=${entity}`, {
    headers: { ...headers(), Accept: format === 'csv' ? 'text/csv' : 'application/json' },
  });
  return handleResponse(resp);
}

export async function fetchHealth() {
  const resp = await fetch(`${API_BASE}/healthz`);
  return handleResponse(resp);
}

export async function fetchMetrics() {
  const resp = await fetch(`${API_BASE}/metrics`);
  return resp.text();
}

// ── Merchant Onboarding Endpoints ─────────────────────────────────────────────

export async function fetchMerchantAccounts(params = {}) {
  const qs = new URLSearchParams();
  if (params.platform) qs.set('platform', params.platform);
  const query = qs.toString();
  const resp = await fetch(`${API_BASE}/v1/merchant/accounts${query ? `?${query}` : ''}`, {
    headers: headers(),
  });
  return handleResponse(resp);
}

export async function fetchMerchantAccount(id) {
  const resp = await fetch(`${API_BASE}/v1/merchant/accounts/${id}`, { headers: headers() });
  return handleResponse(resp);
}

export async function onboardMerchant(body) {
  const resp = await fetch(`${API_BASE}/v1/merchant/onboard`, {
    method: 'POST',
    headers: headers(),
    body: JSON.stringify(body),
  });
  return handleResponse(resp);
}

export async function deleteMerchantAccount(id) {
  const resp = await fetch(`${API_BASE}/v1/merchant/accounts/${id}`, {
    method: 'DELETE',
    headers: headers(),
  });
  if (resp.status === 204) return null;
  return handleResponse(resp);
}

export async function triggerMerchantLogin(id) {
  const resp = await fetch(`${API_BASE}/v1/merchant/accounts/${id}/login`, {
    method: 'POST',
    headers: headers(),
  });
  return handleResponse(resp);
}

export async function storeMerchantTotp(id, body) {
  const resp = await fetch(`${API_BASE}/v1/merchant/accounts/${id}/totp`, {
    method: 'POST',
    headers: headers(),
    body: JSON.stringify(body),
  });
  return handleResponse(resp);
}

export async function checkMerchantSession(id) {
  const resp = await fetch(`${API_BASE}/v1/merchant/accounts/${id}/session`, {
    headers: headers(),
  });
  return handleResponse(resp);
}

// ── Scrape Simulation Endpoints ────────────────────────────────────────────────

export async function startScrape(platform = 'grabfood', city = 'jakarta') {
  const qs = new URLSearchParams({ platform, city });
  const resp = await fetch(`${API_BASE}/v1/scrape/start?${qs}`, {
    headers: headers(),
  });
  return handleResponse(resp);
}

export async function getScrapeProgress() {
  const resp = await fetch(`${API_BASE}/v1/scrape/progress`, {
    headers: headers(),
  });
  return handleResponse(resp);
}

export async function getScrapeStatus() {
  const resp = await fetch(`${API_BASE}/v1/scrape/status`, {
    headers: headers(),
  });
  return handleResponse(resp);
}
