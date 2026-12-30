import { lazy, type ComponentType, type LazyExoticComponent } from 'react';

const failedResetters = new Set<() => void>();

/**
 * Reset any lazy views whose previous dynamic import rejected so the next
 * render genuinely re-invokes import() without causing a render retry loop.
 */
export function resetFailedLazyViews(): void {
  for (const reset of failedResetters) {
    reset();
  }
  failedResetters.clear();
}

export function lazyWithRetry<P extends object>(
  loader: () => Promise<ComponentType<P>>,
): ComponentType<P> {
  let Lazy: LazyExoticComponent<ComponentType<P>>;

  const create = (): LazyExoticComponent<ComponentType<P>> =>
    lazy(() =>
      loader().then(
        (Component) => ({ default: Component }),
        (error) => {
          failedResetters.add(() => {
            Lazy = create();
          });
          throw error;
        },
      ),
    );

  Lazy = create();

  return function LazyView(props: P) {
    return <Lazy {...props} />;
  };
}
