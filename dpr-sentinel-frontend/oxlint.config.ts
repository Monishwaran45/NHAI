import cloudflare from '@cloudflare/oxlint-config';
import { defineConfig } from 'oxlint';

export default defineConfig({
  extends: [cloudflare],
  env: cloudflare.env,
  ignorePatterns: cloudflare.ignorePatterns,
  rules: {
    'quality/no-unsafe-dictionary-type': 'off',
    'react-hooks/exhaustive-deps': 'off',
    'react/set-state-in-effect': 'off',
    'typescript/no-unsafe-type-assertion': 'off',
  },
  overrides: [
    {
      files: ['**/*.tsx'],
      rules: {
        // React event handlers (onClick/onSubmit/onChange) catch rejections internally.
        'typescript/no-misused-promises': ['error', { checksVoidReturn: { attributes: false } }],
      },
    },
  ],
});
