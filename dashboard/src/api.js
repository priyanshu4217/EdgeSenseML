import { useEffect, useState } from 'react';

/** `fields` says what is wrong with which input, if the API knows. */
export class ApiError extends Error {
  constructor(message, fields = {}) {
    super(message);
    this.fields = fields;
  }
}

export async function api(path, options) {
  let response;
  try {
    response = await fetch(`/api${path}`, options);
  } catch {
    throw new ApiError('The server cannot be reached.');
  }
  const body = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(body?.error ?? `The server answered with status ${response.status}.`, body?.fields);
  return body;
}

export const checkReading = (reading) => api('/predictions', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(reading),
});

export function checkFile(file) {
  const body = new FormData();
  body.append('file', file);
  return api('/predictions/file', { method: 'POST', body });
}

/**
 * Loads a path, and again `everyMs` after each answer if that is given. A failed request does not empty the page:
 * the last data stays, together with the error.
 */
export function useApi(path, everyMs) {
  const [state, setState] = useState({ data: null, error: null });

  useEffect(() => {
    let stopped = false;
    let timer;
    async function load() {
      try {
        const data = await api(path);
        if (!stopped) setState({ data, error: null });
      } catch (error) {
        if (!stopped) setState((last) => ({ ...last, error: error.message }));
      }
      if (!stopped && everyMs) timer = setTimeout(load, everyMs);
    }
    load();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [path, everyMs]);

  return state;
}
