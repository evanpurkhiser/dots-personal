export default {
  defaultBrowser: "Arc",
  options: {
    keepRunning: true,
    hideIcon: true,
  },
  handlers: [
    {
      match: (url) =>
        ["linear.review", "linear.app"].includes(url.hostname) &&
        url.searchParams.get("noRedirect") !== "1" &&
        !(url.hostname === "linear.app" && /^\/docs(?:\/|$)/.test(url.pathname)),
      browser: "com.linear",
    },
  ],
};
