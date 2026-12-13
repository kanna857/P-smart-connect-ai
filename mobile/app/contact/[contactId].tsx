import React from 'react';
import { useLocalSearchParams } from 'expo-router';

import { ContactDetailScreen } from '@/src/screens';

export default function ContactDetailRoute() {
  const { contactId } = useLocalSearchParams<{ contactId: string }>();
  return <ContactDetailScreen contactId={typeof contactId === 'string' ? contactId : ''} />;
}
