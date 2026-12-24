/** Wireframe §8.5: education, skills, preferences, resume, account deletion. */
import api from '../../api/client.js'
import ErrorState from '../../components/ErrorState.jsx'
import LoadingState from '../../components/LoadingState.jsx'
import { useApi } from '../../hooks/useApi.js'
import { loadMetaOptions } from '../../hooks/useMetaOptions.js'
import DeleteAccountSection from './profile/DeleteAccountSection.jsx'
import EducationSection from './profile/EducationSection.jsx'
import PreferencesSection from './profile/PreferencesSection.jsx'
import ResumeSection from './profile/ResumeSection.jsx'
import SkillsSection from './profile/SkillsSection.jsx'

export default function Profile() {
  const { data, error, loading, reload, setData } = useApi(async (signal) => {
    const [profile, options] = await Promise.all([api.get('/students/me/profile', { signal }), loadMetaOptions()])
    return { profile: profile.data, options }
  }, [])

  if (loading && !data) return <LoadingState variant="form" heading />
  if (error) return <ErrorState error={error} onRetry={reload} />

  const onSaved = (profile) => setData((d) => ({ ...d, profile }))
  const { profile, options } = data
  return (
    <div className="space-y-6">
      <h1 className="page-title">My profile</h1>
      <EducationSection profile={profile} options={options} onSaved={onSaved} />
      <SkillsSection profile={profile} onSaved={onSaved} />
      <PreferencesSection profile={profile} options={options} onSaved={onSaved} />
      <ResumeSection profile={profile} onSaved={onSaved} onChanged={reload} />
      <DeleteAccountSection />
    </div>
  )
}
