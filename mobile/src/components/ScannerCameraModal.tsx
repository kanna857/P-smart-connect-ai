import React, { useRef, useState } from 'react';
import {
  ActivityIndicator,
  Image,
  Linking,
  Modal,
  Pressable,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import {
  CameraView,
  useCameraPermissions,
  type CameraType,
  type FlashMode,
} from 'expo-camera';
import { Ionicons } from '@expo/vector-icons';
import { SafeAreaView } from 'react-native-safe-area-context';

import { Button } from '@/src/components/Button';
import { StatusBadge } from '@/src/components/StatusBadge';
import { COLORS, RADII, SPACING, TYPOGRAPHY } from '@/src/constants/theme';
import type { CapturedCardSide, CardSide } from '@/src/types/api';
import { validateAndBuildCardSide } from '@/src/utils/scanImage';

interface ScannerCameraModalProps {
  visible: boolean;
  side: CardSide;
  onCancel: () => void;
  onSelectFromGallery: () => Promise<void>;
  onAcceptCapture: (captured: CapturedCardSide) => void;
}

const FLASH_CYCLE: FlashMode[] = ['off', 'on', 'auto'];

export function ScannerCameraModal({
  visible,
  side,
  onCancel,
  onSelectFromGallery,
  onAcceptCapture,
}: ScannerCameraModalProps) {
  const cameraRef = useRef<CameraView | null>(null);
  const [permission, requestPermission] = useCameraPermissions();

  const [facing, setFacing] = useState<CameraType>('back');
  const [flash, setFlash] = useState<FlashMode>('off');
  const [cameraReady, setCameraReady] = useState(false);
  const [capturing, setCapturing] = useState(false);
  const [cameraError, setCameraError] = useState<string | null>(null);
  const [stagedCapture, setStagedCapture] = useState<CapturedCardSide | null>(null);

  const resetAndClose = () => {
    setStagedCapture(null);
    setCameraError(null);
    onCancel();
  };

  const handleToggleFlash = () => {
    const idx = FLASH_CYCLE.indexOf(flash);
    setFlash(FLASH_CYCLE[(idx + 1) % FLASH_CYCLE.length]);
  };

  const handleToggleFacing = () => {
    setFacing((prev) => (prev === 'back' ? 'front' : 'back'));
  };

  const handleCapture = async () => {
    if (!cameraRef.current || capturing) return;
    setCameraError(null);
    setCapturing(true);
    try {
      const picture = await cameraRef.current.takePictureAsync({
        quality: 1,
        exif: false,
      });

      if (!picture?.uri) {
        throw new Error('Camera did not return an image.');
      }

      const ext = picture.format === 'png' ? 'png' : 'jpg';
      const mimeType = picture.format === 'png' ? 'image/png' : 'image/jpeg';
      const validated = await validateAndBuildCardSide({
        side,
        uri: picture.uri,
        mimeType,
        fileName: `${side}-${Date.now()}.${ext}`,
        width: picture.width,
        height: picture.height,
        source: 'camera',
      });
      setStagedCapture(validated);
    } catch (err) {
      setCameraError(
        err instanceof Error ? err.message : 'Unable to capture business card photo.'
      );
    } finally {
      setCapturing(false);
    }
  };

  const handleConfirmStaged = () => {
    if (!stagedCapture) return;
    const confirmed = stagedCapture;
    setStagedCapture(null);
    setCameraError(null);
    onAcceptCapture(confirmed);
  };

  const handleOpenSettings = async () => {
    try {
      await Linking.openSettings();
    } catch {
      setCameraError('Unable to open device settings automatically.');
    }
  };

  const isPermanentlyDenied =
    permission !== null && !permission.granted && permission.canAskAgain === false;

  return (
    <Modal
      visible={visible}
      animationType="slide"
      presentationStyle="fullScreen"
      onRequestClose={resetAndClose}
    >
      <SafeAreaView style={styles.container} edges={['top', 'bottom', 'left', 'right']}>
        {/* Top Controls */}
        <View style={styles.topBar}>
          <Pressable
            onPress={resetAndClose}
            style={styles.iconButton}
            accessibilityLabel="Cancel camera scan"
            accessibilityRole="button"
          >
            <Ionicons name="close" size={24} color={COLORS.textInverse} />
          </Pressable>

          <StatusBadge
            label={side === 'front' ? 'Front Side' : 'Back Side (Optional)'}
            tone="navy"
          />

          <View style={styles.topRightControls}>
            {!stagedCapture && permission?.granted ? (
              <>
                <Pressable
                  onPress={handleToggleFlash}
                  style={styles.iconButton}
                  accessibilityLabel={`Flash mode ${flash}`}
                  accessibilityRole="button"
                >
                  <Ionicons
                    name={flash === 'off' ? 'flash-off-outline' : 'flash'}
                    size={21}
                    color={flash === 'on' ? COLORS.cyan400 : COLORS.textInverse}
                  />
                </Pressable>
                <Pressable
                  onPress={handleToggleFacing}
                  style={styles.iconButton}
                  accessibilityLabel="Switch camera"
                  accessibilityRole="button"
                >
                  <Ionicons
                    name="camera-reverse-outline"
                    size={22}
                    color={COLORS.textInverse}
                  />
                </Pressable>
              </>
            ) : (
              <View style={styles.spacer44} />
            )}
          </View>
        </View>

        {/* Camera / Permission / Preview Body */}
        {!permission ? (
          <View style={styles.centerPane}>
            <ActivityIndicator size="large" color={COLORS.cyan400} />
            <Text style={styles.statusBody}>Checking camera permissions...</Text>
          </View>
        ) : !permission.granted ? (
          <View style={styles.centerPane}>
            <View style={styles.permissionIcon}>
              <Ionicons name="camera-outline" size={34} color={COLORS.cyan400} />
            </View>
            <Text style={styles.permissionTitle}>
              {isPermanentlyDenied
                ? 'Camera Access Disabled in Settings'
                : 'Camera Permission Needed'}
            </Text>
            <Text style={styles.statusBody}>
              {isPermanentlyDenied
                ? 'Camera permission was permanently denied. Enable Camera access for SmartConnect AI in your device settings, or import a card photo from your gallery.'
                : 'SmartConnect AI needs camera access to capture high-resolution front and back images of business cards.'}
            </Text>
            <View style={styles.permissionActions}>
              {isPermanentlyDenied ? (
                <Button
                  title="Open Device Settings"
                  onPress={handleOpenSettings}
                  variant="primary"
                  icon={<Ionicons name="settings-outline" size={18} color={COLORS.textInverse} />}
                />
              ) : (
                <Button
                  title="Allow Camera Access"
                  onPress={() => void requestPermission()}
                  variant="primary"
                  icon={<Ionicons name="camera" size={18} color={COLORS.textInverse} />}
                />
              )}
              <Button
                title="Import from Gallery Instead"
                onPress={() => void onSelectFromGallery()}
                variant="outline"
              />
              <Button title="Cancel" onPress={resetAndClose} variant="ghost" />
            </View>
          </View>
        ) : stagedCapture ? (
          <View style={styles.previewPane}>
            <Image
              source={{ uri: stagedCapture.uri }}
              style={styles.previewImage}
              resizeMode="contain"
            />
            <Text style={styles.previewHint}>
              Verify the text on the card is sharp and well-lit before saving.
            </Text>
            <View style={styles.previewActions}>
              <Button
                title="Retake"
                onPress={() => setStagedCapture(null)}
                variant="outline"
                style={styles.halfBtn}
                icon={<Ionicons name="refresh" size={18} color={COLORS.navy900} />}
              />
              <Button
                title={`Use ${side === 'front' ? 'Front' : 'Back'} Image`}
                onPress={handleConfirmStaged}
                variant="primary"
                style={styles.halfBtn}
                icon={<Ionicons name="checkmark" size={18} color={COLORS.textInverse} />}
              />
            </View>
          </View>
        ) : (
          <View style={styles.cameraStage}>
            <CameraView
              ref={cameraRef}
              style={StyleSheet.absoluteFill}
              facing={facing}
              flash={flash}
              mode="picture"
              onCameraReady={() => setCameraReady(true)}
              onMountError={(event) => {
                setCameraError(
                  event?.message || 'Camera unavailable on this device. Use gallery import.'
                );
              }}
            />

            {/* Business Card Alignment Overlay */}
            <View style={styles.overlay} pointerEvents="none">
              <Text style={styles.guideTitle}>
                Align {side === 'front' ? 'front' : 'back'} of business card
              </Text>
              <View style={styles.cardFrame}>
                <View style={[styles.corner, styles.topLeft]} />
                <View style={[styles.corner, styles.topRight]} />
                <View style={[styles.corner, styles.bottomLeft]} />
                <View style={[styles.corner, styles.bottomRight]} />
              </View>
              <Text style={styles.guideCaption}>
                Hold steady in even lighting • Flash: {flash.toUpperCase()}
              </Text>
            </View>

            {cameraError ? (
              <View style={styles.errorBanner}>
                <Text style={styles.errorBannerText}>{cameraError}</Text>
              </View>
            ) : null}

            {/* Bottom Shutter & Gallery Bar */}
            <View style={styles.bottomBar}>
              <Pressable
                onPress={() => void onSelectFromGallery()}
                style={styles.galleryBtn}
                accessibilityLabel="Import from gallery"
                accessibilityRole="button"
              >
                <Ionicons name="images-outline" size={22} color={COLORS.textInverse} />
                <Text style={styles.galleryLabel}>Gallery</Text>
              </Pressable>

              <Pressable
                onPress={() => void handleCapture()}
                disabled={capturing || !cameraReady}
                style={({ pressed }) => [
                  styles.shutterOuter,
                  (pressed || capturing) && styles.shutterPressed,
                ]}
                accessibilityLabel="Capture business card photo"
                accessibilityRole="button"
              >
                <View style={styles.shutterInner}>
                  {capturing ? (
                    <ActivityIndicator size="small" color={COLORS.navy900} />
                  ) : null}
                </View>
              </Pressable>

              <Pressable
                onPress={resetAndClose}
                style={styles.galleryBtn}
                accessibilityLabel="Cancel capture"
                accessibilityRole="button"
              >
                <Ionicons name="close-circle-outline" size={22} color={COLORS.textInverse} />
                <Text style={styles.galleryLabel}>Cancel</Text>
              </Pressable>
            </View>
          </View>
        )}
      </SafeAreaView>
    </Modal>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: COLORS.navy950,
  },
  topBar: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: SPACING.lg,
    paddingVertical: SPACING.md,
    backgroundColor: COLORS.navy950,
    zIndex: 10,
  },
  topRightControls: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.sm,
  },
  iconButton: {
    width: 42,
    height: 42,
    borderRadius: 21,
    backgroundColor: COLORS.navy800,
    alignItems: 'center',
    justifyContent: 'center',
  },
  spacer44: {
    width: 42,
    height: 42,
  },
  centerPane: {
    flex: 1,
    padding: SPACING.xxl,
    alignItems: 'center',
    justifyContent: 'center',
    gap: SPACING.lg,
  },
  permissionIcon: {
    width: 72,
    height: 72,
    borderRadius: 36,
    backgroundColor: COLORS.navy800,
    borderWidth: 1,
    borderColor: COLORS.navy700,
    alignItems: 'center',
    justifyContent: 'center',
  },
  permissionTitle: {
    ...TYPOGRAPHY.title,
    color: COLORS.textInverse,
    textAlign: 'center',
  },
  statusBody: {
    ...TYPOGRAPHY.body,
    color: COLORS.textInverseMuted,
    textAlign: 'center',
  },
  permissionActions: {
    width: '100%',
    gap: SPACING.md,
    marginTop: SPACING.sm,
  },
  cameraStage: {
    flex: 1,
    position: 'relative',
    backgroundColor: '#000000',
  },
  overlay: {
    position: 'absolute',
    top: 0,
    left: 0,
    right: 0,
    bottom: 0,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: SPACING.xl,
    paddingBottom: 96,
    gap: SPACING.lg,
  },
  guideTitle: {
    fontSize: 15,
    fontWeight: '700',
    color: COLORS.textInverse,
    backgroundColor: 'rgba(6, 14, 27, 0.65)',
    paddingHorizontal: SPACING.md,
    paddingVertical: 6,
    borderRadius: RADII.pill,
  },
  cardFrame: {
    width: '100%',
    maxWidth: 360,
    aspectRatio: 1.75,
    borderRadius: RADII.lg,
    borderWidth: 1.5,
    borderColor: 'rgba(56, 189, 248, 0.55)',
    backgroundColor: 'rgba(255, 255, 255, 0.03)',
    position: 'relative',
  },
  corner: {
    position: 'absolute',
    width: 26,
    height: 26,
    borderColor: COLORS.cyan400,
  },
  topLeft: {
    top: -2,
    left: -2,
    borderTopWidth: 4,
    borderLeftWidth: 4,
    borderTopLeftRadius: RADII.md,
  },
  topRight: {
    top: -2,
    right: -2,
    borderTopWidth: 4,
    borderRightWidth: 4,
    borderTopRightRadius: RADII.md,
  },
  bottomLeft: {
    bottom: -2,
    left: -2,
    borderBottomWidth: 4,
    borderLeftWidth: 4,
    borderBottomLeftRadius: RADII.md,
  },
  bottomRight: {
    bottom: -2,
    right: -2,
    borderBottomWidth: 4,
    borderRightWidth: 4,
    borderBottomRightRadius: RADII.md,
  },
  guideCaption: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textInverseMuted,
    backgroundColor: 'rgba(6, 14, 27, 0.65)',
    paddingHorizontal: SPACING.md,
    paddingVertical: 5,
    borderRadius: RADII.pill,
  },
  errorBanner: {
    position: 'absolute',
    bottom: 118,
    left: SPACING.lg,
    right: SPACING.lg,
    backgroundColor: 'rgba(185, 28, 28, 0.92)',
    borderRadius: RADII.md,
    padding: SPACING.md,
  },
  errorBannerText: {
    color: COLORS.textInverse,
    fontSize: 13,
    fontWeight: '600',
    textAlign: 'center',
  },
  bottomBar: {
    position: 'absolute',
    bottom: 0,
    left: 0,
    right: 0,
    paddingHorizontal: SPACING.xxl,
    paddingVertical: SPACING.xl,
    backgroundColor: 'rgba(6, 14, 27, 0.85)',
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  galleryBtn: {
    width: 64,
    alignItems: 'center',
    gap: 4,
  },
  galleryLabel: {
    fontSize: 11,
    fontWeight: '600',
    color: COLORS.textInverseMuted,
  },
  shutterOuter: {
    width: 74,
    height: 74,
    borderRadius: 37,
    borderWidth: 4,
    borderColor: COLORS.cyan400,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: 'rgba(56, 189, 248, 0.2)',
  },
  shutterPressed: {
    transform: [{ scale: 0.95 }],
    opacity: 0.85,
  },
  shutterInner: {
    width: 56,
    height: 56,
    borderRadius: 28,
    backgroundColor: COLORS.textInverse,
    alignItems: 'center',
    justifyContent: 'center',
  },
  previewPane: {
    flex: 1,
    padding: SPACING.xl,
    justifyContent: 'space-between',
    gap: SPACING.lg,
  },
  previewImage: {
    flex: 1,
    borderRadius: RADII.lg,
    backgroundColor: COLORS.navy900,
  },
  previewHint: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textInverseMuted,
    textAlign: 'center',
  },
  previewActions: {
    flexDirection: 'row',
    gap: SPACING.md,
  },
  halfBtn: {
    flex: 1,
  },
});
