import { Config } from "@remotion/cli/config";

Config.setPublicDir("./public");
// Tell Remotion where to find Chrome so the WebSocket transport to the
// renderer browser can connect. Without this, Remotion's bundle launches
// whatever Chromium/Puppeteer finds on PATH, which may not match the
// /usr/bin/google-chrome binary installed in this environment.
Config.setBrowserExecutable("/usr/bin/google-chrome");
Config.setChromiumOpenGlRenderer("/usr/bin/google-chrome");
