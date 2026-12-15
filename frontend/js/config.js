const configuredApiBaseUrl = "";
const localHosts = ["localhost", "127.0.0.1"];

window.API_BASE_URL =
  configuredApiBaseUrl ||
  window.API_BASE_URL ||
  (localHosts.includes(window.location.hostname)
    ? window.location.protocol + "//" + window.location.hostname + ":5000"
    : "");
