import * as Linking from 'expo-linking';
import type { Session, User } from '@supabase/supabase-js';

import { getSupabaseClient } from '@/src/services/supabaseClient';
import { useAuthStore } from '@/src/store/useAuthStore';

export class AuthConfigurationError extends Error {
  constructor() {
    super(
      'Supabase is not configured. Add EXPO_PUBLIC_SUPABASE_URL and EXPO_PUBLIC_SUPABASE_ANON_KEY to mobile/.env.'
    );
    this.name = 'AuthConfigurationError';
  }
}

function requireSupabase() {
  const client = getSupabaseClient();
  if (!client) {
    throw new AuthConfigurationError();
  }
  return client;
}

export const authService = {
  async register(params: {
    email: string;
    password: string;
    fullName: string;
  }): Promise<{ user: User | null; session: Session | null; requiresEmailVerification: boolean }> {
    const supabase = requireSupabase();
    const redirectUrl = Linking.createURL('auth/callback');

    const { data, error } = await supabase.auth.signUp({
      email: params.email.trim(),
      password: params.password,
      options: {
        emailRedirectTo: redirectUrl,
        data: { full_name: params.fullName.trim() },
      },
    });

    if (error) {
      throw new Error(error.message);
    }

    if (data.session) {
      useAuthStore.getState().setSession(data.session);
    }

    return {
      user: data.user,
      session: data.session,
      requiresEmailVerification: !data.session,
    };
  },

  async login(params: { email: string; password: string }): Promise<Session> {
    const supabase = requireSupabase();
    const { data, error } = await supabase.auth.signInWithPassword({
      email: params.email.trim(),
      password: params.password,
    });

    if (error) {
      throw new Error(error.message);
    }
    if (!data.session) {
      throw new Error('Authentication did not return an active session.');
    }

    useAuthStore.getState().setSession(data.session);
    return data.session;
  },

  async logout(): Promise<void> {
    const supabase = getSupabaseClient();
    if (supabase) {
      await supabase.auth.signOut();
    }
    useAuthStore.getState().clearAuth();
  },

  async resendVerification(email: string): Promise<void> {
    const supabase = requireSupabase();
    const redirectUrl = Linking.createURL('auth/callback');
    const { error } = await supabase.auth.resend({
      type: 'signup',
      email: email.trim(),
      options: { emailRedirectTo: redirectUrl },
    });
    if (error) {
      throw new Error(error.message);
    }
  },

  async sendPasswordReset(email: string): Promise<void> {
    const supabase = requireSupabase();
    const redirectTo = Linking.createURL('auth/reset');
    const { error } = await supabase.auth.resetPasswordForEmail(email.trim(), {
      redirectTo,
    });
    if (error) {
      throw new Error(error.message);
    }
  },

  async updatePassword(newPassword: string): Promise<void> {
    const supabase = requireSupabase();
    const { error } = await supabase.auth.updateUser({ password: newPassword });
    if (error) {
      throw new Error(error.message);
    }
  },

  async refreshSession(): Promise<Session | null> {
    const supabase = requireSupabase();
    const { data, error } = await supabase.auth.refreshSession();
    if (error) {
      throw new Error(error.message);
    }
    useAuthStore.getState().setSession(data.session);
    return data.session;
  },
};
