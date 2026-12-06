import { Component, type ErrorInfo, type ReactNode } from 'react';

interface ErrorBoundaryState {
  error: Error | null;
}

export class ErrorBoundary extends Component<{ children: ReactNode }, ErrorBoundaryState> {
  state: ErrorBoundaryState = { error: null };

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { error };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('Грешка при показване на страницата', error, info.componentStack);
  }

  render() {
    if (!this.state.error) return this.props.children;
    return (
      <div className="page">
        <div className="note note--error" role="alert">
          <span>Възникна грешка при показването на страницата: {this.state.error.message}</span>
          <button type="button" className="btn btn--small" onClick={() => window.location.reload()}>
            Презареди
          </button>
        </div>
      </div>
    );
  }
}
