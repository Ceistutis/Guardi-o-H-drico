import { Colors } from '@/constants/theme';
import { useTema } from '@/hooks/use-tema';

/** Cores do tema atual: a escolha manual (claro/escuro) ou, sem ela, o tema do celular. */
export function useTheme() {
  return Colors[useTema() === 'escuro' ? 'dark' : 'light'];
}
