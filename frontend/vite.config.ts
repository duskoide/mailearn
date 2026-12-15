import adapter from '@sveltejs/adapter-static';
import { sveltekit } from '@sveltejs/kit/vite';
import { defineConfig } from 'vite';

// The FastAPI backend serves these paths. In production Caddy proxies them on the same
// origin; in dev Vite does, so the HttpOnly session cookie stays same-origin.
const backend = 'http://localhost:8000';
const proxied = ['/api', '/auth', '/collector.js', '/healthz'];

export default defineConfig({
	plugins: [
		sveltekit({
			compilerOptions: {
				// Force runes mode for the project, except for libraries. Can be removed in svelte 6.
				runes: ({ filename }) =>
					filename.split(/[/\\]/).includes('node_modules') ? undefined : true
			},
			// SPA: every unknown path falls back to index.html (Caddy: try_files ... /index.html).
			adapter: adapter({ pages: 'build', assets: 'build', fallback: 'index.html', strict: true })
		})
	],
	server: {
		proxy: Object.fromEntries(proxied.map((p) => [p, { target: backend, changeOrigin: false }]))
	},
	preview: {
		proxy: Object.fromEntries(proxied.map((p) => [p, { target: backend, changeOrigin: false }]))
	}
});
