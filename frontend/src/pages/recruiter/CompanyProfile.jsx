/** FR-R-03: job title, company website and description. Only an admin can change the company name. */
import api from '../../api/client.js'
import ErrorState from '../../components/ErrorState.jsx'
import LoadingState from '../../components/LoadingState.jsx'
import { useApi } from '../../hooks/useApi.js'
import CompanyProfileForm from './CompanyProfileForm.jsx'

export default function CompanyProfile() {
  const { data, error, loading, reload, setData } = useApi((signal) => api.get('/recruiters/me', { signal }).then((r) => r.data), [])
  if (error) return <ErrorState error={error} onRetry={reload} />
  if (loading && !data) return <LoadingState variant="form" heading className="mx-auto max-w-2xl" />
  return <CompanyProfileForm recruiter={data} onSaved={setData} />
}
