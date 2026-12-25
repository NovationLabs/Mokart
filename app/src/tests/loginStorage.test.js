import { storeLogin } from '../services/loginStorage';

const session = {
  access_token: ['header', 'payload', 'signature'].join('.'),
  token_type: 'bearer',
  expires_at: Date.now() / 1000 + 300,
};
const user = {
  id: '550e8400-e29b-41d4-a716-446655440001',
  username: 'demo',
  email: 'demo@example.org',
  role: 'driver',
  user_metadata: { kart: 'RT8' },
};

beforeEach(() => localStorage.clear());

test('stores only recognized session and profile fields', () => {
  storeLogin({
    session: { ...session, extra: true },
    user: { ...user, extra: true, user_metadata: { kart: 'RT8', extra: true } },
  });
  expect(JSON.parse(localStorage.getItem('mokart_session'))).toEqual(session);
  expect(JSON.parse(localStorage.getItem('mokart_user'))).toEqual(user);
});

test.each([
  [{}, { role: 'unknown' }],
  [{}, { email: '<script>@example.org' }],
  [{}, { id: 'invalid' }],
  [{}, { username: {} }],
  [{}, { username: 'a'.repeat(257) }],
  [{}, { phone: 123 }],
  [{ access_token: 'a'.repeat(4093) + '.b.c' }, {}],
  [{ expires_at: Infinity }, {}],
  [{}, { user_metadata: { kart: '<img>' } }],
  [{ access_token: 'invalid' }, {}],
  [{ expires_at: 1 }, {}],
  [{ token_type: 'other' }, {}],
])('rejects invalid fields before either write (%#)', (sessionFields, userFields) => {
  expect(() => storeLogin({
    session: { ...session, ...sessionFields },
    user: { ...user, ...userFields },
  })).toThrow();
  expect(localStorage.length).toBe(0);
});

test('rejects a missing session before writing', () => {
  expect(() => storeLogin({ user })).toThrow('Session manquante');
  expect(localStorage.length).toBe(0);
});
