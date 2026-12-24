const expo = require('eslint-config-expo/flat')

const jest = ['jest', 'test', 'describe', 'expect', 'beforeAll', 'beforeEach', 'afterEach', 'afterAll', '__dirname']

module.exports = [
  { ignores: ['node_modules/', '.expo/', 'dist/', 'android/'] },
  ...expo,
  { rules: { 'import/no-named-as-default-member': 'off' } }, // axios.create is how Axios documents it
  { files: ['src/__tests__/**', 'jest.setup.js'], languageOptions: { globals: Object.fromEntries(jest.map((name) => [name, 'readonly'])) } },
]
