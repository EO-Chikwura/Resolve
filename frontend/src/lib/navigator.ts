let navigateFn: ((to: string, options?: unknown) => void) | null = null;

export function setNavigator(fn: (to: string, options?: unknown) => void) {
  navigateFn = fn;
}

export function navigate(to: string, options?: unknown) {
  if (navigateFn) navigateFn(to, options);
}
