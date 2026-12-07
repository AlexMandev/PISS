export const API_BASE = '/api';
export const OGC_BASE = '/ogc';
export const FROST_BASE = '/FROST-Server/v1.1';

const DEFAULT_TIMEOUT_MS = 20_000;

export class ApiError extends Error {
  readonly status: number | null;

  constructor(message: string, status: number | null) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

type Method = 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';

export interface RequestOptions {
  method?: Method;
  body?: unknown;
  signal?: AbortSignal;
  timeoutMs?: number;
}

export async function requestJson<T>(url: string, options: RequestOptions = {}): Promise<T> {
  const { method = 'GET', body, signal, timeoutMs = DEFAULT_TIMEOUT_MS } = options;
  const timeout = AbortSignal.timeout(timeoutMs);
  const headers: Record<string, string> = { Accept: 'application/json' };
  if (body !== undefined) headers['Content-Type'] = 'application/json';

  let response: Response;
  try {
    response = await fetch(url, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
    });
  } catch (error) {
    if (signal?.aborted) throw error;
    if (timeout.aborted) throw new ApiError('Сървърът не отговори навреме.', null);
    throw new ApiError('Няма връзка със сървъра.', null);
  }

  if (!response.ok) throw new ApiError(await describeFailure(response), response.status);
  if (response.status === 204) return undefined as T;

  try {
    return (await response.json()) as T;
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new ApiError('Сървърът върна невалиден отговор.', response.status);
  }
}

async function describeFailure(response: Response): Promise<string> {
  const detail = await readDetail(response);
  if (detail) return detail;
  switch (response.status) {
    case 404:
      return 'Ресурсът не е намерен.';
    case 409:
      return 'Операцията не е разрешена в текущото състояние.';
    case 422:
      return 'Невалидни данни.';
    case 502:
    case 503:
    case 504:
      return 'Услугата временно не е достъпна.';
    default:
      return `Грешка в сървъра (${response.status}).`;
  }
}

async function readDetail(response: Response): Promise<string | null> {
  try {
    const payload: unknown = await response.json();
    if (!payload || typeof payload !== 'object' || !('detail' in payload)) return null;
    const { detail } = payload as { detail: unknown };
    if (typeof detail === 'string') return detail;
    if (Array.isArray(detail)) {
      const messages = detail
        .map((item) => (item && typeof item === 'object' && 'msg' in item ? String(item.msg) : null))
        .filter((message): message is string => Boolean(message));
      return messages.length ? messages.join('; ') : null;
    }
    return null;
  } catch {
    return null;
  }
}

export function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === 'AbortError';
}

export function errorText(error: unknown): string {
  if (error instanceof Error && error.message) return error.message;
  return 'Неизвестна грешка.';
}

export function errorStatus(error: unknown): number | null {
  return error instanceof ApiError ? error.status : null;
}
