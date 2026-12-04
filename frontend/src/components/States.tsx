import type { ReactNode } from 'react'
import { AlertTriangle, Inbox, LoaderCircle, RefreshCw } from 'lucide-react'

export function LoadingState({
  label = 'Loading',
  rows = 3,
}: {
  label?: string
  rows?: number
}) {
  return (
    <div className="loading-state" role="status" aria-live="polite">
      <div className="loading-line">
        <LoaderCircle size={16} className="spin" aria-hidden="true" />
        <span>{label}</span>
      </div>
      <div className="skeleton-stack" aria-hidden="true">
        {Array.from({ length: rows }, (_, index) => (
          <span
            key={index}
            className="skeleton"
            style={{ width: index === rows - 1 ? '62%' : undefined }}
          />
        ))}
      </div>
    </div>
  )
}

export function ErrorState({
  title = 'Something went wrong',
  message,
  onRetry,
  retryLabel = 'Try again',
}: {
  title?: string
  message: string
  onRetry?: () => void
  retryLabel?: string
}) {
  return (
    <div className="state-card state-card-error" role="alert">
      <AlertTriangle size={22} aria-hidden="true" />
      <div>
        <h2>{title}</h2>
        <p>{message}</p>
        {onRetry ? (
          <button
            type="button"
            className="button button-secondary"
            onClick={onRetry}
          >
            <RefreshCw size={15} />
            {retryLabel}
          </button>
        ) : null}
      </div>
    </div>
  )
}

export function EmptyState({
  title,
  message,
  action,
  icon,
}: {
  title: string
  message: ReactNode
  action?: ReactNode
  icon?: ReactNode
}) {
  return (
    <div className="empty-state">
      <span className="empty-icon" aria-hidden="true">
        {icon ?? <Inbox size={22} />}
      </span>
      <h3>{title}</h3>
      <p>{message}</p>
      {action}
    </div>
  )
}
