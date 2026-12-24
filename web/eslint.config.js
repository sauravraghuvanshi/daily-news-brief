import js from '@eslint/js';
import hooks from 'eslint-plugin-react-hooks';
import ts from 'typescript-eslint';

export default ts.config(
  { ignores: ['node_modules', 'test-results', 'playwright-report'] },
  js.configs.recommended,
  ts.configs.strict,
  ts.configs.stylistic,
  { files: ['src/**/*.{ts,tsx}'], ...hooks.configs.flat.recommended },
);
