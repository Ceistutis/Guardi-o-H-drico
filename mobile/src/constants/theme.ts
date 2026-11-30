
import '@/global.css';

import { Platform } from 'react-native';

export const Colors = {
  light: {
    text: '#1F2937',
    background: '#F8FAFC',
    backgroundElement: '#FFFFFF',
    backgroundSelected: '#EEF2F6',
    textSecondary: '#6B7280',
    primary: '#0E7490',
    border: '#E5E7EB',
    success: '#059669',
    warning: '#B45309',
    danger: '#E11D48',
    ink: '#0F172A',
    warnBg: '#FFFBF2',
    warnLine: '#FDE68A',
    badBg: '#FFF6F6',
    track: '#EEF1F4',
  },
  dark: {
    text: '#E5E7EB',
    background: '#0D1117',
    backgroundElement: '#151B23',
    backgroundSelected: '#1E2630',
    textSecondary: '#94A3B8',
    primary: '#0891B2',
    border: '#2A3441',
    success: '#34D399',
    warning: '#FBBF24',
    danger: '#FB7185',
    ink: '#E5E7EB',
    warnBg: '#221B0F',
    warnLine: '#5B4614',
    badBg: '#231313',
    track: '#222B36',
  },
} as const;

export type ThemeColor =
  keyof typeof Colors.light & keyof typeof Colors.dark;

export const Fonts = Platform.select({
  ios: {
    sans: 'system-ui',
    serif: 'ui-serif',
    rounded: 'ui-rounded',
    mono: 'ui-monospace',
  },
  default: {
    sans: 'normal',
    serif: 'serif',
    rounded: 'normal',
    mono: 'monospace',
  },
  web: {
    sans: 'var(--font-display)',
    serif: 'var(--font-serif)',
    rounded: 'var(--font-rounded)',
    mono: 'var(--font-mono)',
  },
});

export const Spacing = {
  half: 2,
  one: 4,
  two: 8,
  three: 16,
  four: 24,
  five: 32,
  six: 64,
} as const;

export const BottomTabInset =
  Platform.select({ ios: 50, android: 80 }) ?? 0;

export const MaxContentWidth = 800;
