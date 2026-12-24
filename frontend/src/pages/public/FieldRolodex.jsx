/** Internship fields on a rolodex (landing page). */
import { Link } from 'react-router'

import FieldArt from '../../effects/FieldArt.jsx'
import { FIELDS } from '../../effects/fields.js'
import Rolodex from '../../effects/Rolodex.jsx'

const card = (field) => (
  <article className="grid h-full grid-cols-[1fr_2fr] sm:grid-cols-[2fr_3fr] overflow-hidden rounded-xl bg-surface shadow-card">
    <FieldArt whole field={field} className="h-full w-full" />
    <div className="flex flex-col justify-center p-5 sm:p-8">
      <h3 className="text-xl font-semibold text-slate-900 sm:text-3xl">{field.name}</h3>
      <p className="mt-2 text-sm leading-relaxed text-slate-600 sm:text-base">{field.roles}</p>
      <Link to="/register?role=student" draggable={false} className="btn-link mt-4 self-start">Get matched →</Link>
    </div>
  </article>
)

export default function FieldRolodex() {
  return <Rolodex label="Internship fields" items={FIELDS} renderItem={card} />
}
