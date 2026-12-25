import { UserRole } from '../types/user';

export interface AuthResponse {
  user: {
    id: string;
    email: string;
    role: UserRole;
    username: string;
    first_name?: string;
    last_name?: string;
    phone?: string;
    created_at?: string;
    user_metadata?: {
      kart?: string;
    };
  };
  session?: {
    access_token: string;
    token_type: string;
    expires_at: number;
  };
  message: string;
}

function checkedString(value: unknown, pattern: RegExp, limit: number): string {
  const match = typeof value === 'string' && value.length <= limit && pattern.exec(value);
  if (!match) throw new Error('Réponse de connexion invalide');
  return match[0];
}

function profileField(value?: string | null) {
  return value == null ? value : checkedString(value, /^[^<>]*$/, 256);
}

export function storeLogin({ session, user }: AuthResponse) {
  if (!session || !user) throw new Error('Session manquante');
  const role = Object.values(UserRole).find(candidate => candidate === user.role);
  if (!role || session.token_type !== 'bearer' ||
      !Number.isFinite(session.expires_at) || session.expires_at <= Date.now() / 1000) {
    throw new Error('Réponse de connexion invalide');
  }

  const storedSession = JSON.stringify({
    access_token: checkedString(session.access_token, /^[\w-]+\.[\w-]+\.[\w-]+$/, 4096),
    token_type: 'bearer',
    expires_at: Number(session.expires_at),
  });
  const storedUser = JSON.stringify({
    id: checkedString(user.id, /^[a-f\d]{8}-(?:[a-f\d]{4}-){3}[a-f\d]{12}$/i, 36),
    email: checkedString(user.email, /^[^\s@<>]+@[^\s@<>]+$/, 254),
    role,
    username: checkedString(user.username, /^[^<>]*$/, 256),
    first_name: profileField(user.first_name),
    last_name: profileField(user.last_name),
    phone: profileField(user.phone),
    created_at: profileField(user.created_at),
    user_metadata: { kart: profileField(user.user_metadata?.kart) },
  });
  localStorage.setItem('mokart_session', storedSession);
  localStorage.setItem('mokart_user', storedUser);
}
