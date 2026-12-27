import React, { act } from 'react';
import { createRoot } from 'react-dom/client';
import AuthPage from '../pages/AuthPage';

const originalFetch = global.fetch;

test.each(['form', 'demo'])('persists a successful %s login', async mode => {
  const session = {
    access_token: 'header.payload.signature',
    token_type: 'bearer',
    expires_at: Date.now() / 1000 + 300,
  };
  const user = {
    id: '550e8400-e29b-41d4-a716-446655440001',
    email: 'demo@example.org',
    username: 'Démo',
    role: 'driver',
    first_name: null,
    user_metadata: { kart: 'RT8' },
  };
  global.fetch = jest.fn().mockResolvedValue({
    ok: true, json: async () => ({ session, user, message: 'Bienvenue' }),
  });
  jest.useFakeTimers();
  global.IS_REACT_ACT_ENVIRONMENT = true;
  const container = document.createElement('div');
  const root = createRoot(container);
  try {
    act(() => root.render(<AuthPage />));
    await act(async () => {
      if (mode === 'form') {
        container.querySelector('form').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
      } else {
        Array.from(container.querySelectorAll('button')).find(b => b.textContent.includes('Demo Mode')).click();
      }
    });
    expect(JSON.parse(localStorage.getItem('mokart_session'))).toEqual(session);
    expect(JSON.parse(localStorage.getItem('mokart_user'))).toEqual(user);
  } finally {
    act(() => root.unmount());
    delete global.IS_REACT_ACT_ENVIRONMENT;
    global.fetch = originalFetch;
    localStorage.clear();
    jest.useRealTimers();
  }
});
