export const ROUTES = {
  WELCOME: '/',
  LOGIN: '/(auth)/login',
  REGISTER: '/(auth)/register',
  VERIFY_EMAIL: '/(auth)/verify-email',
  FORGOT_PASSWORD: '/(auth)/forgot-password',
  ONBOARDING: '/onboarding',
  TABS_HOME: '/(tabs)',
  TABS_DISCOVER: '/(tabs)/discover',
  DISCOVER_PROFILE: (profileId: string) =>
    ({ pathname: '/discover/[profileId]', params: { profileId } }) as const,
  MY_CONNECTIONS: '/connections',
  INCOMING_REQUESTS: '/connections/incoming',
  OUTGOING_REQUESTS: '/connections/outgoing',
  CONNECTION_DETAIL: (connectionId: string) =>
    ({ pathname: '/connections/[connectionId]', params: { connectionId } }) as const,
  TABS_SCANNER: '/(tabs)/scanner',
  TABS_CONTACTS: '/(tabs)/contacts',
  CONTACT_DETAIL: (contactId: string) =>
    ({ pathname: '/contact/[contactId]', params: { contactId } }) as const,
  TABS_ASSISTANT: '/(tabs)/assistant',
  TABS_PROFILE: '/(tabs)/profile',
  SETTINGS: '/settings',
  PERSONAL_PROFILE: '/personal-profile',
  PRIVACY_SETTINGS: '/privacy-settings',
  BUSINESS_PROFILES: '/business-profiles',
  SCAN_RESULT: (scanId: string) =>
    ({ pathname: '/scan-result/[scanId]', params: { scanId } }) as const,
} as const;
