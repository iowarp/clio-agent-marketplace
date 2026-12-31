import tailwindcss from '@tailwindcss/vite';
import { defineConfig } from 'vite';

// CLIO serves its view kit at the page's own address, with React in it. So React stays an import,
// and the page has one.
const REACT = './@clio/view-kit-react.js';
const KIT: Record<string, string> = {
  react: REACT,
  'react/jsx-runtime': REACT,
  'react-dom': REACT,
  'react-dom/client': REACT,
};

// Fixed names, beside the page that loads them: what connects, and what is loaded once the
// person's language is known.
export default defineConfig({
  plugins: [tailwindcss()],
  define: { 'process.env.NODE_ENV': JSON.stringify('production') },
  build: {
    target: 'es2022',
    outDir: '../ai.iowarp.clio/source/views',
    emptyOutDir: true,
    minify: true,
    // The licenses of what is in the scripts, which their terms ask to go with it.
    license: { fileName: 'licenses.md' },
    lib: {
      entry: { study: 'src/main.ts' },
      formats: ['es'],
      cssFileName: 'study',
      fileName: (_format, name) => `${name}.js`,
    },
    rolldownOptions: {
      // lucide marks its modules 'use client', which means nothing in a page.
      onwarn: (warning, warn) => {
        if (warning.code !== 'MODULE_LEVEL_DIRECTIVE') warn(warning);
      },
      external: (id) => id in KIT || id.startsWith('./@clio/'),
      output: { minify: true, paths: KIT, chunkFileNames: 'log-[name].js' },
    },
  },
});
