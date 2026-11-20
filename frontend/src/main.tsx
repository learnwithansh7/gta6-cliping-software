import React from 'react';
import ReactDOM from 'react-dom/client';
import { App } from './App';
import './index.css';

// Ensure each visitor has a private, persistent user session ID
export function getOrCreateUserId(): string {
  let uid = localStorage.getItem('gta_clipper_user_id');
  if (!uid) {
    uid = 'usr_' + Math.random().toString(36).substring(2, 9) + '_' + Date.now().toString(36);
    localStorage.setItem('gta_clipper_user_id', uid);
  }
  return uid;
}

// Global fetch interceptor to attach X-User-Id header to every backend request
const originalFetch = window.fetch;
window.fetch = async (input: RequestInfo | URL, init?: RequestInit) => {
  const uid = getOrCreateUserId();
  const headers = new Headers(init?.headers);
  if (!headers.has('X-User-Id')) {
    headers.set('X-User-Id', uid);
  }
  return originalFetch(input, { ...init, headers });
};

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
