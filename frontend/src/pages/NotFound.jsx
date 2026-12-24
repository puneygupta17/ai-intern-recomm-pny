import { Link } from 'react-router'

import EmptyState from '../components/EmptyState.jsx'
import PixelStorm from '../effects/PixelStorm.jsx'

export default function NotFound() {
  return (
    <div className="container-page py-20">
    <PixelStorm text="404" className="mx-auto mb-8 h-56 max-w-3xl sm:h-72" />
    <EmptyState
      heading="h1"
      title="Page not found"
      message="The page you were looking for doesn't exist or has moved."
      action={<Link to="/" className="btn-primary">Go home</Link>}
    />
    </div>
  )
}
