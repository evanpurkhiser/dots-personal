import { defaultBrowser } from "./defaults.js";

export default {
  defaultBrowser,
  options: {
    keepRunning: true,
    hideIcon: true,
  },
  handlers: [
    {
      match: (url) => {
        const isLinearLink = ["linear.review", "linear.app"].includes(url.hostname);
        const prefersBrowser = url.searchParams.get("noRedirect") === "1";
        const isDocumentation =
          url.hostname === "linear.app" && /^\/docs(?:\/|$)/.test(url.pathname);

        return isLinearLink && !prefersBrowser && !isDocumentation;
      },
      browser: "com.linear",
    },
  ],
};
