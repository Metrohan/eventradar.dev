import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import { readFileSync, writeFileSync } from 'fs';
import { resolve } from 'path';

function injectLocalHostPermission() {
  return {
    name: 'inject-local-host-permission',
    closeBundle() {
      const apiBase = process.env.VITE_API_BASE;
      if (!apiBase) return;

      const originPattern = `${new URL(apiBase).origin}/*`;
      const manifestPath = resolve(__dirname, 'dist/manifest.json');
      const manifest = JSON.parse(readFileSync(manifestPath, 'utf-8'));

      manifest.host_permissions = manifest.host_permissions || [];
      if (!manifest.host_permissions.includes(originPattern)) {
        manifest.host_permissions.push(originPattern);
        writeFileSync(manifestPath, `${JSON.stringify(manifest, null, 2)}\n`);
      }
    },
  };
}

export default defineConfig({
  plugins: [react(), injectLocalHostPermission()],
  build: {
    outDir: 'dist',
    emptyOutDir: true,
    rollupOptions: {
      input: {
        popup: resolve(__dirname, 'popup.html'),
        offscreen: resolve(__dirname, 'offscreen.html'),
        background: resolve(__dirname, 'src/background.js')
      },
      output: {
        entryFileNames: (chunkInfo) => {
          if (chunkInfo.name === 'background') return 'background.js';
          return 'assets/[name]-[hash].js';
        }
      }
    }
  }
});
