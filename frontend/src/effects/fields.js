/** Internship categories shown on the landing page, with typical role titles and poster colours. Decorative and not
 * complete: forms and filters use the categories from the API (useMetaOptions). */
export const FIELDS = [
  ['web', 'Web Development', 'Frontend Developer · Full Stack Developer', '#0a84ff', '#0047a8'],
  ['backend', 'Backend Development', 'API Development · Software Engineering', '#4f5bd5', '#262a7a'],
  ['mobile', 'Mobile App Development', 'Android Developer · iOS Developer', '#0891b2', '#0b4a63'],
  ['science', 'Data Science', 'Data Scientist · Applied Statistics', '#0f8f7e', '#07473f'],
  ['ml', 'Machine Learning and AI', 'AI Engineering · NLP', '#7c4ddb', '#3a1f7d'],
  ['analytics', 'Data Analytics', 'Data Analyst · Business Intelligence', '#0071e3', '#053a75'],
  ['cloud', 'DevOps and Cloud', 'Cloud Engineering · Site Reliability', '#3f7fd9', '#173a72'],
  ['design', 'UI/UX Design', 'Product Design · UX Research', '#d9487d', '#7a1d4b'],
  ['security', 'Cybersecurity', 'Security Analyst · Network Security', '#2f6f55', '#12382a'],
  ['iot', 'Embedded Systems and IoT', 'Firmware · Hardware Design', '#c2681f', '#66320a'],
  ['marketing', 'Digital Marketing', 'Content Marketing · Social Media', '#d1493f', '#74201c'],
  ['business', 'Business and Finance Analysis', 'Business Analyst · Finance', '#8a6a1c', '#46340a'],
].map(([key, name, roles, from, to]) => ({ key, name, roles, from, to }))
