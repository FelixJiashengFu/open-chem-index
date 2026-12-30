import { Component, type ErrorInfo, type ReactNode } from 'react';
import type { Lang } from '../types/catalog';
import { resetFailedLazyViews } from './lazyWithRetry';

interface PanelErrorBoundaryProps {
  children: ReactNode;
  lang: Lang;
  scope?: 'panel' | 'overlay';
  resetKey?: string | number;
  onReset?: () => void;
}

interface PanelErrorBoundaryState {
  hasError: boolean;
  error: Error | null;
}

export class PanelErrorBoundary extends Component<PanelErrorBoundaryProps, PanelErrorBoundaryState> {
  state: PanelErrorBoundaryState = {
    hasError: false,
    error: null,
  };

  static getDerivedStateFromError(error: Error): PanelErrorBoundaryState {
    return { hasError: true, error };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('[PanelErrorBoundary]', error, info.componentStack);
  }

  componentDidUpdate(prevProps: PanelErrorBoundaryProps) {
    if (this.state.hasError && prevProps.resetKey !== this.props.resetKey) {
      resetFailedLazyViews();
      this.setState({ hasError: false, error: null });
    }
  }

  private handleRetry = () => {
    resetFailedLazyViews();
    this.setState({ hasError: false, error: null });
    this.props.onReset?.();
  };

  render() {
    if (!this.state.hasError) {
      return this.props.children;
    }

    const zh = this.props.lang === 'zh';
    const isOverlay = this.props.scope === 'overlay';
    const card = (
      <div
        role="alert"
        data-error-boundary={this.props.scope || 'panel'}
        style={{
          backgroundColor: 'var(--bg-surface, #ffffff)',
          border: '1px solid var(--border-default, #e7e7ea)',
          color: 'var(--text-primary, #0a0a0a)',
          borderRadius: '16px',
          padding: '24px',
          maxWidth: isOverlay ? '100%' : '560px',
          width: '100%',
          margin: isOverlay ? '0' : '40px auto',
          boxSizing: 'border-box',
          boxShadow: 'var(--shadow-card, 0 1px 2px rgba(10, 10, 10, 0.04))',
        }}
      >
        <h2 style={{ margin: 0, fontSize: '15px', fontWeight: 600 }}>
          {zh ? '该视图未能加载' : 'Failed to load this view'}
        </h2>
        <p style={{ margin: '8px 0 0', fontSize: '13px', lineHeight: 1.6, color: 'var(--text-muted, #6b6b73)' }}>
          {zh
            ? '网络可能暂时中断，或站点刚刚更新。请重试以重新加载该模块。'
            : 'The network may be offline or the site was just updated. Retry to reload this view.'}
        </p>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px', marginTop: '16px' }}>
          <button
            type="button"
            onClick={this.handleRetry}
            style={{
              height: '36px',
              padding: '0 16px',
              borderRadius: '9999px',
              border: 'none',
              backgroundColor: 'var(--accent-primary, #0a0a0a)',
              color: 'var(--accent-primary-fg, #ffffff)',
              fontSize: '13px',
              fontWeight: 600,
              cursor: 'pointer',
            }}
          >
            {zh ? '重试' : 'Retry'}
          </button>
        </div>
      </div>
    );

    if (isOverlay) {
      return (
        <div style={{ position: 'fixed', right: '16px', bottom: '16px', zIndex: 60, width: 'min(420px, calc(100vw - 32px))' }}>
          {card}
        </div>
      );
    }

    return card;
  }
}
