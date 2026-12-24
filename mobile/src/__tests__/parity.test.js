/** These files are copies of the website's. If one changes, copy it again so both show the same text and numbers. */
import fs from 'fs'
import path from 'path'

const FILES = ['utils/format.js', 'utils/sources.js', 'utils/profile.js', 'utils/internships.js', 'hooks/useApi.js', 'hooks/useMetaOptions.js']

test.each(FILES)('%s is the same as on the website', (file) => {
  const read = (root) => fs.readFileSync(path.join(__dirname, root, file), 'utf8')
  expect(read('..')).toBe(read('../../../frontend/src'))
})
