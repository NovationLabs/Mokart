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

test('round-trips Unicode, JSON escapes, null fields and fractional expiry', () => {
  const profile = {
    ...user,
    username: 'Zoë 🏁',
    first_name: '李',
    last_name: '"A"\\B\n',
    phone: null,
  };
  const fractional = { ...session, expires_at: Math.ceil(session.expires_at) + 0.125 };
  storeLogin({ session: fractional, user: profile });
  expect(JSON.parse(localStorage.getItem('mokart_session'))).toEqual(fractional);
  expect(JSON.parse(localStorage.getItem('mokart_user'))).toEqual(profile);
});

test('round-trips every printable ASCII character and all hex escape digits', () => {
  let printable = '';
  for (let code = 32; code < 127; code++) {
    const ch = String.fromCharCode(code);
    printable += ch;
  }
  // U+FFFF, U+AAAA, U+5555, U+0000-free mix cover every hex digit in the escapes.
  const profile = { ...user, username: printable, first_name: '\uffff\uaaaa\u5555\u1234', last_name: '\u6789\ubcde' };
  storeLogin({ session, user: profile });
  expect(JSON.parse(localStorage.getItem('mokart_user'))).toEqual(profile);
});

test('stores profile text accepted by the API, including angle brackets', () => {
  const profile = {
    ...user,
    username: 'pilote<1>',
    first_name: 'Léa <L>',
    last_name: 'Martin >',
    phone: '<0600000000>',
    user_metadata: { kart: 'RT8 <2026>' },
  };
  storeLogin({ session, user: profile });
  expect(JSON.parse(localStorage.getItem('mokart_user'))).toEqual(profile);
  expect(localStorage.getItem('mokart_user')).toContain('RT8 <2026>');
});
