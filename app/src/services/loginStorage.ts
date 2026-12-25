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

export function storeLogin({ session, user }: AuthResponse) {
  if (!session || !user) throw new Error('Session manquante');
  const { access_token, token_type, expires_at } = session;
  const { id, email, role, username, first_name, last_name, phone, created_at } = user;
  const kart = user.user_metadata?.kart;
  if (typeof access_token !== 'string' || access_token.length > 4096 ||
      !/^[\w-]+\.[\w-]+\.[\w-]+$/.test(access_token) ||
      token_type !== 'bearer' || !Number.isFinite(expires_at) || expires_at <= Date.now() / 1000 ||
      typeof id !== 'string' || !/^[a-f\d]{8}-(?:[a-f\d]{4}-){3}[a-f\d]{12}$/i.test(id) ||
      typeof email !== 'string' || email.length > 254 || !/^[^\s@<>]+@[^\s@<>]+$/.test(email) ||
      !Object.values(UserRole).includes(role) || typeof username !== 'string' ||
      [username, first_name, last_name, phone, created_at, kart].some(value =>
        value != null && (typeof value !== 'string' || value.length > 256 || /[<>]/.test(value)))) {
    throw new Error('Réponse de connexion invalide');
  }
  localStorage.setItem('mokart_session', JSON.stringify({ access_token, token_type, expires_at }));
  localStorage.setItem('mokart_user', JSON.stringify({
    id, email, role, username, first_name, last_name, phone, created_at, user_metadata: { kart },
  }));
}
