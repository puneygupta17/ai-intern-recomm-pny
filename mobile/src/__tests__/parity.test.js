/** These files are copies of the website's. If one changes, copy it again so both show the same text and numbers. */
import fs from 'fs'
import path from 'path'

const FILES = ['utils/description.js', 'utils/format.js', 'utils/sources.js', 'utils/profile.js', 'utils/internships.js', 'hooks/useApi.js', 'hooks/useMetaOptions.js']
// Files with another place or name on the website
const MOVED = [['utils/fields.js', 'effects/fields.js']]

const read = (...parts) => fs.readFileSync(path.join(__dirname, ...parts), 'utf8')

test.each([...FILES.map((f) => [f, f]), ...MOVED])('%s is the same as on the website', (file, original) => {
  expect(read('..', file)).toBe(read('../../../frontend/src', original))
})

test('the logo is the same drawing as on the website', () => {
  const numbers = (text) => text.match(/ d="(.*?)"/)[1].replace(/(\.\d*?)0+(?=\D|$)/g, '$1') // 6.500 and 6.5 are the same
  expect(numbers(read('../components/Logo.js'))).toBe(numbers(read('../../../frontend/public/favicon.svg')))
})
