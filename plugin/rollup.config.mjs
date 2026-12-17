import { copyFile, mkdir } from 'node:fs/promises';
import commonjs from '@rollup/plugin-commonjs';
import { nodeResolve } from '@rollup/plugin-node-resolve';
import esbuild from 'rollup-plugin-esbuild';

const outDir = new URL('./dist/', import.meta.url);

export default {
  input: 'src/module.ts',
  external: ['@grafana/data', 'react'],
  plugins: [
    nodeResolve({ browser: true, extensions: ['.ts', '.tsx', '.js', '.jsx', '.mjs'] }),
    commonjs(),
    esbuild({ include: /src\/.*\.tsx?$/, jsx: 'transform', jsxFactory: 'React.createElement' }),
    {
      name: 'copy-plugin-metadata',
      async writeBundle() {
        await mkdir(outDir, { recursive: true });
        await mkdir(new URL('./dist/img/', import.meta.url), { recursive: true });
        await copyFile(new URL('./plugin.json', import.meta.url), new URL('./dist/plugin.json', import.meta.url));
        await copyFile(new URL('./img/logo.svg', import.meta.url), new URL('./dist/img/logo.svg', import.meta.url));
      },
    },
  ],
  output: {
    file: 'dist/module.js',
    format: 'system',
    inlineDynamicImports: true,
    sourcemap: true,
  },
};
