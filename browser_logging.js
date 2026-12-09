/**
 * Capture browser console calls and errors. The caller must protect the endpoint
 * and avoid sending sensitive data in console messages or exception text.
 */
export function installBrowserLogging({
  app,
  endpoint = "/api/client-logs",
  transform = (entry) => entry,
} = {}) {
  const methods = { debug: "DEBUG", log: "INFO", info: "INFO", warn: "WARNING", error: "ERROR" }
  const original = {}
  const wrappers = {}
  let active = true
  let reportedFailure = false

  function reportFailure(error) {
    if (!reportedFailure) {
      reportedFailure = true
      original.error.call(console, "Browser log delivery failed:", error)
    }
  }

  function format(value) {
    if (value instanceof Error) return value.stack || value.message
    if (typeof value === "string") return value
    try {
      return JSON.stringify(value) ?? String(value)
    } catch {
      return String(value)
    }
  }

  function send(kind, level, values) {
    if (!active) return
    try {
      const entry = transform({
        kind,
        level,
        message: values.map(format).join(" ").slice(0, 4000),
      })
      if (entry == null) return
      void fetch(endpoint, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(entry),
        keepalive: true,
      }).then((response) => {
        if (!response.ok) throw new Error(`HTTP ${response.status}`)
      }).catch(reportFailure)
    } catch (error) {
      reportFailure(error)
    }
  }

  for (const [method, level] of Object.entries(methods)) {
    original[method] = console[method]
    wrappers[method] = (...args) => {
      original[method].apply(console, args)
      send("console", level, args)
    }
    console[method] = wrappers[method]
  }

  const onError = (event) => send("error", "ERROR", [
    event.error || event.message || "Browser resource failed to load",
  ])
  const onRejection = (event) => send("unhandledrejection", "ERROR", [event.reason])
  window.addEventListener("error", onError, true)
  window.addEventListener("unhandledrejection", onRejection)

  const previousVueHandler = app?.config.errorHandler
  const vueHandler = (error, instance, info) => {
    send("vue_error", "ERROR", [info, error])
    if (previousVueHandler) previousVueHandler(error, instance, info)
    else original.error.call(console, error)
  }
  if (app) app.config.errorHandler = vueHandler

  return () => {
    active = false
    for (const method of Object.keys(methods)) {
      if (console[method] === wrappers[method]) console[method] = original[method]
    }
    window.removeEventListener("error", onError, true)
    window.removeEventListener("unhandledrejection", onRejection)
    if (app && app.config.errorHandler === vueHandler) app.config.errorHandler = previousVueHandler
  }
}
