import React, { useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';

import { Button, Card, ScreenContainer, StatusBadge } from '@/src/components';
import { COLORS, RADII, SPACING, TYPOGRAPHY } from '@/src/constants/theme';

const PIPELINE_STEPS = [
  '1. Image Preprocessing & Dewarp',
  '2. Provider-Independent OCR',
  '3. Structured AI Entity Extraction',
  '4. Validation & Confidence Scoring',
];

export function ScannerScreen() {
  const [previewSimulated, setPreviewSimulated] = useState(false);

  return (
    <ScreenContainer>
      <View style={styles.headerRow}>
        <View>
          <Text style={styles.title}>AI Card Scanner</Text>
          <Text style={styles.subtitle}>Camera & OCR pipeline foundation</Text>
        </View>
        <StatusBadge label="Phase 2 Module" tone="blue" />
      </View>

      <Card variant="navy" style={styles.viewfinder}>
        <View style={styles.frameBorder}>
          <Ionicons name="scan-outline" size={44} color={COLORS.cyan400} />
          <Text style={styles.frameTitle}>Business Card Frame</Text>
          <Text style={styles.frameCaption}>
            Camera capture & live OCR will connect in Phase 2 via the AI Engine contract.
          </Text>
        </View>
        <Button
          title={previewSimulated ? 'Reset Pipeline Preview' : 'Preview Extraction Pipeline'}
          onPress={() => setPreviewSimulated((prev) => !prev)}
          variant="primary"
        />
      </Card>

      <Card style={styles.pipelineCard}>
        <Text style={styles.cardTitle}>Pipeline Architecture</Text>
        {PIPELINE_STEPS.map((step, index) => (
          <View key={step} style={styles.stepRow}>
            <Ionicons
              name={previewSimulated ? 'checkmark-circle' : 'ellipse-outline'}
              size={18}
              color={previewSimulated ? COLORS.success : COLORS.blue500}
            />
            <Text style={styles.stepText}>{step}</Text>
            <Text style={styles.stepState}>
              {previewSimulated ? `Contract #${index + 1}` : 'Ready'}
            </Text>
          </View>
        ))}
      </Card>
    </ScreenContainer>
  );
}

const styles = StyleSheet.create({
  headerRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: SPACING.sm,
  },
  title: {
    ...TYPOGRAPHY.title,
    color: COLORS.navy900,
  },
  subtitle: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textSecondary,
  },
  viewfinder: {
    gap: SPACING.lg,
  },
  frameBorder: {
    borderWidth: 1.5,
    borderStyle: 'dashed',
    borderColor: COLORS.blue400,
    borderRadius: RADII.lg,
    padding: SPACING.xxl,
    alignItems: 'center',
    gap: SPACING.sm,
    backgroundColor: COLORS.navy950,
  },
  frameTitle: {
    ...TYPOGRAPHY.subtitle,
    color: COLORS.textInverse,
  },
  frameCaption: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textInverseMuted,
    textAlign: 'center',
  },
  pipelineCard: {
    gap: SPACING.md,
  },
  cardTitle: {
    ...TYPOGRAPHY.subtitle,
    color: COLORS.navy900,
  },
  stepRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.sm,
    paddingVertical: SPACING.xs,
  },
  stepText: {
    ...TYPOGRAPHY.body,
    fontSize: 14,
    color: COLORS.textPrimary,
    flex: 1,
  },
  stepState: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textMuted,
  },
});
