import axios, { AxiosError, AxiosHeaders, type AxiosRequestConfig } from 'axios';

export const api = axios.create({
  baseURL: '/api',
  withCredentials: true
});

type RetriableRequestConfig = AxiosRequestConfig & { _csrfRetry?: boolean };

function readCookie(name: string): string | undefined {
  if (typeof document === 'undefined') return undefined;
  return document.cookie
    .split('; ')
    .find((item) => item.startsWith(`${name}=`))
    ?.split('=')[1];
}

function readCsrfToken(): string | undefined {
  const csrf = readCookie('csrf_token');
  return csrf ? decodeURIComponent(csrf) : undefined;
}

function isUnsafe(method?: string) {
  return ['post', 'patch', 'delete'].includes((method ?? '').toLowerCase());
}

function canSkipCsrf(url?: string) {
  return url === '/auth/login' || url === '/auth/register' || url === '/auth/csrf' || isPublicShareUrl(url);
}

function isPublicShareUrl(url?: string) {
  return typeof url === 'string' && /^\/share\/[^/]+/.test(url);
}

let csrfRequest: Promise<string | undefined> | undefined;

async function ensureCsrfToken(): Promise<string | undefined> {
  const current = readCsrfToken();
  if (current) return current;
  csrfRequest ??= api
    .get('/auth/csrf')
    .then(() => readCsrfToken())
    .finally(() => {
      csrfRequest = undefined;
    });
  return csrfRequest;
}

function attachCsrfHeader(config: AxiosRequestConfig, csrf: string) {
  const headers = AxiosHeaders.from(config.headers as AxiosHeaders | undefined);
  headers.set('X-CSRF-Token', csrf);
  config.headers = headers;
}

function isCsrfError(error: AxiosError<{ error?: { code: string; message: string } }>) {
  return error.response?.status === 403 && error.response.data?.error?.message?.includes('CSRF');
}

api.interceptors.request.use(async (config) => {
  if (isUnsafe(config.method) && !canSkipCsrf(config.url)) {
    const csrf = await ensureCsrfToken();
    if (csrf) attachCsrfHeader(config, csrf);
  }
  return config;
});

api.interceptors.response.use(undefined, async (error: AxiosError<{ error?: { code: string; message: string } }>) => {
  const config = error.config as RetriableRequestConfig | undefined;

  // Handle CSRF 403 — retry once after refreshing the token
  if (config && isUnsafe(config.method) && !config._csrfRetry && isCsrfError(error)) {
    config._csrfRetry = true;
    await api.get('/auth/csrf');
    const csrf = readCsrfToken();
    if (csrf) attachCsrfHeader(config, csrf);
    return api(config);
  }

  // Handle 401 — session expired, notify the app to show login
  if (error.response?.status === 401 && !canSkipCsrf(config?.url)) {
    window.dispatchEvent(new CustomEvent('notelink:unauthorized'));
  }

  return Promise.reject(error);
});

export function apiMessage(error: unknown): string {
  const err = error as AxiosError<{ error?: { code: string; message: string } }>;
  return err.response?.data?.error?.message ?? err.message ?? '请求失败';
}

export async function unwrap<T>(promise: Promise<{ data: { data: T } }>): Promise<T> {
  const response = await promise;
  return response.data.data;
}
