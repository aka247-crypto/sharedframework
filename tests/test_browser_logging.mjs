import assert from "node:assert/strict"
import { readFile } from "node:fs/promises"

const source = await readFile(new URL("../browser_logging.js", import.meta.url), "utf8")
const { installBrowserLogging } = await import(`data:text/javascript;base64,${Buffer.from(source).toString("base64")}`)
const listeners = new Map()
globalThis.window = {
  addEventListener(name, callback) { listeners.set(name, callback) },
  removeEventListener(name, callback) {
    if (listeners.get(name) === callback) listeners.delete(name)
  },
}
const sent = []
globalThis.fetch = async (_url, request) => {
  sent.push(JSON.parse(request.body))
  return { ok: true }
}
const app = { config: {} }
const stop = installBrowserLogging({ app })
console.log("browser message")
listeners.get("error")({ message: "window failure" })
listeners.get("error")({})
listeners.get("unhandledrejection")({ reason: "promise failure" })
app.config.errorHandler(new Error("vue failure"), null, "render")
stop()
console.log("not captured")
assert.deepEqual(sent.map((entry) => entry.kind), ["console", "error", "error", "unhandledrejection", "vue_error"])
assert.equal(sent[0].message, "browser message")
assert.equal(sent[2].message, "Browser resource failed to load")
assert.match(sent[4].message, /vue failure/)
assert.equal(listeners.size, 0)
