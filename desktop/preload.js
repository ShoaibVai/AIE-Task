const { contextBridge } = require("electron");

contextBridge.exposeInMainWorld("caredocDesktop", {
  apiUrl: process.env.CAREDOC_API_URL || "http://127.0.0.1:8000",
  apiKey: process.env.CAREDOC_API_KEY || "dev-secret-key-change-me",
  platform: process.platform,
  version: "1.0.0",
});
