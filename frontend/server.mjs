import { createServer } from "node:https";
import { readFileSync } from "node:fs";
import { parse } from "node:url";
import next from "next";

const app = next({ dev: false, hostname: "localhost", port: 8082 });
const handle = app.getRequestHandler();

const options = {
  key: readFileSync(new URL("../broll.key", import.meta.url)),
  cert: readFileSync(new URL("../broll.crt", import.meta.url)),
};

await app.prepare();

createServer(options, async (req, res) => {
  const parsedUrl = parse(req.url, true);
  await handle(req, res, parsedUrl);
}).listen(8082, "localhost", () => {
  console.log("Ready on https://localhost:8082");
});
