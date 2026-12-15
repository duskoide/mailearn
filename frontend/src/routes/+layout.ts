// Pure client-side SPA: the API needs the session cookie, so nothing can be rendered at build time.
export const ssr = false;
export const prerender = false;
