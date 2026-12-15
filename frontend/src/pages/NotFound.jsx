import { Link } from 'react-router'

import EmptyState from '../components/EmptyState.jsx'

export default function NotFound() {
  return (
    <div className="container-page py-20">
    <EmptyState
      title="Page not found"
      message="The page you were looking for doesn't exist or has moved."
      action={<Link to="/" className="btn-primary">Go home</Link>}
    />
    </div>
  )
}
