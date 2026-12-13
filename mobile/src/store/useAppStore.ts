import { create } from 'zustand';

interface AppPreferencesState {
  previewModeActive: boolean;
  previewDisplayName: string;
  autoEnhanceScans: boolean;
  hapticFeedbackEnabled: boolean;
  compactContactCards: boolean;
  enterPreviewMode: (displayName?: string) => void;
  exitPreviewMode: () => void;
  togglePreference: (
    key: 'autoEnhanceScans' | 'hapticFeedbackEnabled' | 'compactContactCards'
  ) => void;
}

/**
 * Client UI & navigation preferences store (Phase 1).
 * Real authentication state will be integrated with Supabase Auth in a later phase.
 */
export const useAppStore = create<AppPreferencesState>((set) => ({
  previewModeActive: false,
  previewDisplayName: 'Alex Mercer',
  autoEnhanceScans: true,
  hapticFeedbackEnabled: true,
  compactContactCards: false,
  enterPreviewMode: (displayName) =>
    set({
      previewModeActive: true,
      previewDisplayName: displayName?.trim() || 'Alex Mercer',
    }),
  exitPreviewMode: () => set({ previewModeActive: false }),
  togglePreference: (key) => set((state) => ({ [key]: !state[key] })),
}));
