import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { dirname, join } from 'node:path';
import { defineConfig, type Plugin } from 'vite';

// CLIO serves its view kit at the page's own address, with React and three.js in it. So those
// stay imports, and the page has one of each.
const REACT = './@clio/view-kit-react.js';
const MESH = './@clio/view-kit-mesh.js';
const KIT: Record<string, string> = {
  react: REACT,
  'react/jsx-runtime': REACT,
  'react-dom': REACT,
  'react-dom/client': REACT,
  three: MESH,
};

/** OpenCASCADE's STEP reader (LGPL-2.1), unmodified and as its own files, with its licenses. */
function stepReader(): Plugin {
  const folder = dirname(
    createRequire(import.meta.url).resolve('occt-import-js/dist/occt-import-js.js'),
  );
  const files = [
    'occt-import-js.js',
    'occt-import-js.wasm',
    'license.occt-import-js.txt',
    'license.occt.txt',
  ];
  return {
    name: 'step-reader',
    generateBundle() {
      for (const name of files)
        this.emitFile({
          type: 'asset',
          fileName: `occt/${name}`,
          source: readFileSync(join(folder, name)),
        });
    },
  };
}

// One script and one stylesheet under fixed names, beside the page that loads them.
export default defineConfig({
  plugins: [stepReader()],
  define: { 'process.env.NODE_ENV': JSON.stringify('production') },
  build: {
    target: 'es2022',
    outDir: '../ai.iowarp.clio/source/views',
    emptyOutDir: true,
    minify: true,
    // The licenses of what is in the script, which their terms ask to go with it.
    license: { fileName: 'licenses.md' },
    lib: {
      entry: { model: 'src/main.tsx' },
      formats: ['es'],
      cssFileName: 'model',
      fileName: (_format, name) => `${name}.js`,
    },
    rolldownOptions: {
      // lucide marks its modules 'use client', which means nothing in a page.
      onwarn: (warning, warn) => {
        if (warning.code !== 'MODULE_LEVEL_DIRECTIVE') warn(warning);
      },
      external: (id) => id in KIT || id.startsWith('./@clio/'),
      output: { minify: true, paths: KIT },
    },
  },
});
