/** Wireframe §8.10 (FR-R-04, FR-R-05): create a posting, or edit one (a rejected posting is resubmitted). */
import { useParams } from 'react-router'

import api from '../../api/client.js'
import ErrorState from '../../components/ErrorState.jsx'
import LoadingState from '../../components/LoadingState.jsx'
import { useApi } from '../../hooks/useApi.js'
import { loadMetaOptions } from '../../hooks/useMetaOptions.js'
import PostingEditor from './PostingEditor.jsx'

export default function PostingForm() {
  const { id } = useParams()
  const { data, error, loading, reload } = useApi(async (signal) => {
    const options = await loadMetaOptions()
    const posting = id ? (await api.get(`/recruiter/internships/${id}`, { signal })).data : null
    return { options, posting }
  }, [id])

  if (error) return <ErrorState error={error} onRetry={reload} />
  if (loading) return <LoadingState variant="form" heading className="mx-auto max-w-3xl" />
  // key: a fresh form (fresh state) for each posting
  return <PostingEditor key={id || 'new'} options={data.options} posting={data.posting} />
}
