const browsersByHostname = new Map([
  ["macbook-work", "Google Chrome"],
  ["macbook-home", "Arc"],
  // Finicky can report the work Mac's Bonjour name.
  ["mxmfjjjf4f", "Google Chrome"],
]);

const hostname = finicky.getSystemInfo().name.toLowerCase().replace(/\.local$/, "");

export const defaultBrowser = browsersByHostname.get(hostname) ?? "Arc";
