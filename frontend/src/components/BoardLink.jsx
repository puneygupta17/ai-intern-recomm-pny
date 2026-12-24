/** The visible credit link to the job board a posting comes from (see utils/sources.js). */
import { boardUrl, sourceName } from '../utils/sources.js'

export default function BoardLink({ source }) {
  return (
    <a href={boardUrl(source)} target="_blank" rel="noopener noreferrer" className="tap-area font-medium text-indigo-700 underline">
      {sourceName(source)}
    </a>
  )
}
