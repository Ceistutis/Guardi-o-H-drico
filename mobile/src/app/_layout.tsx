import { DarkTheme, DefaultTheme, ThemeProvider } from 'expo-router';
import * as SplashScreen from 'expo-splash-screen';

import { AnimatedSplashOverlay } from '@/components/animated-icon';
import AppTabs from '@/components/app-tabs';
import { useTema } from '@/hooks/use-tema';

// Mantém a tela de abertura até a animação inicial assumir.
SplashScreen.preventAutoHideAsync();

export default function TabLayout() {
  const tema = useTema();
  return (
    <ThemeProvider value={tema === 'escuro' ? DarkTheme : DefaultTheme}>
      <AnimatedSplashOverlay />
      <AppTabs />
    </ThemeProvider>
  );
}
