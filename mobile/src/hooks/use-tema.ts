// Tema do app: segue o celular, a menos que a pessoa escolha claro/escuro manualmente.
import { useSyncExternalStore } from 'react';
import { Platform, useColorScheme } from 'react-native';

type Tema = 'claro' | 'escuro';

function lerSalvo(): Tema | null {
  if (Platform.OS !== 'web') return null; // no celular a escolha vale enquanto o app estiver aberto
  try {
    const t = globalThis.localStorage?.getItem('tema');
    return t === 'claro' || t === 'escuro' ? t : null;
  } catch {
    return null;
  }
}

let escolha: Tema | null = lerSalvo();
const ouvintes = new Set<() => void>();

export function definirTema(t: Tema) {
  escolha = t;
  if (Platform.OS === 'web') {
    try { globalThis.localStorage?.setItem('tema', t); } catch { /* sem armazenamento: só nesta sessão */ }
  }
  ouvintes.forEach((o) => o());
}

function assinar(o: () => void) {
  ouvintes.add(o);
  return () => { ouvintes.delete(o); };
}

export function useTema(): Tema {
  const sistema = useColorScheme() === 'dark' ? 'escuro' : 'claro';
  const manual = useSyncExternalStore(assinar, () => escolha, () => escolha);
  return manual ?? sistema;
}
