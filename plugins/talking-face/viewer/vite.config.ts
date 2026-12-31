import { readFileSync } from 'node:fs';
import { defineConfig, type Plugin } from 'vite';

/** The license of Anam's SDK, which its npm package names (MIT) and does not carry. */
function anamLicense(): Plugin {
  return {
    name: 'anam-license',
    generateBundle() {
      this.emitFile({
        type: 'asset',
        fileName: 'license.anam-js-sdk.txt',
        source: readFileSync('licenses/anam-js-sdk.txt'),
      });
    },
  };
}

// The page's own script, and Anam's SDK as a file of its own, which it loads on Start.
export default defineConfig({
  plugins: [anamLicense()],
  build: {
    target: 'es2022',
    outDir: '../ai.iowarp.clio/source/views',
    emptyOutDir: true,
    minify: true,
    // The licenses of what is in the scripts, which their terms ask to go with them.
    license: { fileName: 'licenses.md' },
    lib: {
      entry: { face: 'src/main.ts', 'anam-sdk': 'src/anam-sdk.ts' },
      formats: ['es'],
      fileName: (_format, name) => `${name}.js`,
    },
    rolldownOptions: {
      external: (id) => id.startsWith('./@clio/') || id === './anam-sdk.js',
      output: { minify: true },
    },
  },
});
