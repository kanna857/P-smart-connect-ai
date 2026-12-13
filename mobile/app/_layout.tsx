import React, { useEffect, useState } from 'react';
import * as Linking from 'expo-linking';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { Stack, useRouter } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { ErrorBoundary } from '@/src/components';
import { COLORS } from '@/src/constants/theme';
import { ROUTES } from '@/src/navigation/routes';
import { getSupabaseClient } from '@/src/services/supabaseClient';
import { useAuthStore } from '@/src/store/useAuthStore';
import { handleSupabaseAuthUrl } from '@/src/utils/authDeepLink';

export default function RootLayout() {
  const router = useRouter();
  const setSession = useAuthStore((s) => s.setSession);
  const setInitialized = useAuthStore((s) => s.setInitialized);

  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            retry: 1,
            refetchOnWindowFocus: false,
          },
        },
      })
  );

  useEffect(() => {
    const supabase = getSupabaseClient();
    if (!supabase) {
      setInitialized(true);
      return;
    }

    let mounted = true;

    const processUrl = async (url: string | null) => {
      const outcome = await handleSupabaseAuthUrl(url);
      if (!mounted) return;
      if (outcome === 'recovery') {
        router.push({ pathname: ROUTES.FORGOT_PASSWORD, params: { mode: 'reset' } });
      } else if (outcome === 'verified') {
        router.replace(ROUTES.TABS_HOME);
      }
    };

    supabase.auth.getSession().then(({ data }) => {
      if (mounted) {
        setSession(data.session ?? null);
      }
    });

    Linking.getInitialURL().then((initialUrl) => {
      void processUrl(initialUrl);
    });

    const urlListener = Linking.addEventListener('url', ({ url }) => {
      void processUrl(url);
    });

    const { data: subscription } = supabase.auth.onAuthStateChange((event, session) => {
      setSession(session ?? null);
      if (event === 'PASSWORD_RECOVERY') {
        router.push({ pathname: ROUTES.FORGOT_PASSWORD, params: { mode: 'reset' } });
      }
    });

    return () => {
      mounted = false;
      urlListener.remove();
      subscription.subscription.unsubscribe();
    };
  }, [router, setInitialized, setSession]);

  return (
    <SafeAreaProvider>
      <QueryClientProvider client={queryClient}>
        <ErrorBoundary>
          <StatusBar style="auto" />
          <Stack
            screenOptions={{
              headerShown: false,
              contentStyle: { backgroundColor: COLORS.background },
              animation: 'slide_from_right',
            }}
          >
            <Stack.Screen name="index" />
            <Stack.Screen name="(auth)" />
            <Stack.Screen name="onboarding" />
            <Stack.Screen name="(tabs)" />
            <Stack.Screen name="settings" />
            <Stack.Screen name="personal-profile" />
            <Stack.Screen name="privacy-settings" />
            <Stack.Screen name="business-profiles" />
            <Stack.Screen name="scan-result/[scanId]" />
            <Stack.Screen name="contact/[contactId]" />
            <Stack.Screen name="public/[slug]" />
          </Stack>
        </ErrorBoundary>
      </QueryClientProvider>
    </SafeAreaProvider>
  );
}
