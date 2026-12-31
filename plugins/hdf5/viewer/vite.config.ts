import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

// One script and one stylesheet under fixed names, beside the page that loads them. CLIO serves
// its view kit at the page's own address, so that stays an import.
export default defineConfig({
  plugins: [react()],
  define: { 'process.env.NODE_ENV': JSON.stringify('production') },
  build: {
    target: 'es2022',
    outDir: '../ai.iowarp.clio/source/views',
    emptyOutDir: true,
    minify: true,
    // The licenses of what is in the script, which their terms ask to go with it.
    license: { fileName: 'licenses.md' },
    lib: {
      entry: { arrays: 'src/main.tsx' },
      formats: ['es'],
      cssFileName: 'arrays',
      fileName: (_format, name) => `${name}.js`,
    },
    rolldownOptions: { external: ['./@clio/view-kit.js'], output: { minify: true } },
  },
});
