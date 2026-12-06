import cloudflare from '@cloudflare/oxlint-config';
import { defineConfig } from 'oxlint';

export default defineConfig({
  extends: [cloudflare],
  env: cloudflare.env,
  ignorePatterns: cloudflare.ignorePatterns,
  rules: {
    // Project uses standard useEffect fetch-and-reset patterns without React Compiler.
    'react/set-state-in-effect': 'off',
  },
  overrides: [
    {
      files: ['**/*.tsx'],
      rules: {
        // React event handlers (onClick/onSubmit/onChange) catch rejections internally.
        'typescript/no-misused-promises': ['error', { checksVoidReturn: { attributes: false } }],
      },
    },
    {
      files: ['src/types/api.ts', 'src/api/client.ts'],
      rules: {
        // Mirrors FastAPI/Pydantic dict[str, Any] fields (Record.data, Project.meta, RuleItem.params, RunSummary).
        'quality/no-unsafe-dictionary-type': 'off',
      },
    },
  ],
});
