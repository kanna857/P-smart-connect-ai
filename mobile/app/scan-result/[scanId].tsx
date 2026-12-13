import React from 'react';
import { useLocalSearchParams } from 'expo-router';

import { ScanExtractionScreen } from '@/src/screens';

export default function ScanExtractionRoute() {
  const { scanId } = useLocalSearchParams<{ scanId: string }>();
  return <ScanExtractionScreen scanId={typeof scanId === 'string' ? scanId : ''} />;
}
