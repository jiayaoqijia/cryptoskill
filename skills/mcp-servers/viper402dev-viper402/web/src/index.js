// viper402-web: static landing page on Workers Static Assets.
// Canonical host is https://viper402.dev — www.viper402.dev 301-redirects to it.
export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.hostname === "www.viper402.dev") {
      url.hostname = "viper402.dev";
      url.protocol = "https:";
      return Response.redirect(url.toString(), 301);
    }
    return env.ASSETS.fetch(request);
  },
};
