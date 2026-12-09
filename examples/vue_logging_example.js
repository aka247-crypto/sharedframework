// Use as src/main.js in a Vue 3 + Vite application. Copy browser_logging.js
// from this repository beside it, and proxy /api to http://127.0.0.1:8000.
import { createApp, h, onUnmounted, ref } from "vue"
import { installBrowserLogging } from "./browser_logging.js"

const app = createApp({
  setup() {
    const count = ref(0)
    const status = ref("Ready")
    onUnmounted(() => stopLogging())

    async function increment() {
      try {
        const response = await fetch("/api/demo")
        if (!response.ok) throw new Error(`Request failed: ${response.status}`)
        count.value = (await response.json()).count
        console.info("Counter updated", count.value)
      } catch (error) {
        console.error("Could not update counter", error)
        status.value = "Request failed; see browser and server logs"
      }
    }

    function triggerVueError() {
      throw new Error("Example Vue error")
    }

    function triggerPromiseError() {
      void Promise.reject(new Error("Example unhandled promise rejection"))
    }

    return () => h("main", [
      h("h1", "Logging example"),
      h("p", `Count: ${count.value}; ${status.value}`),
      h("button", { onClick: increment }, "Increment"),
      h("button", { onClick: triggerVueError }, "Trigger Vue error"),
      h("button", { onClick: triggerPromiseError }, "Trigger promise error"),
    ])
  },
})

// Console calls and browser/Vue failures are sent to the same backend file.
// The endpoint uses same-origin credentials, so deploy real auth and CSRF
// protection before using this outside the local example.
const stopLogging = installBrowserLogging({ app, endpoint: "/api/client-logs" })
app.mount("#app")

// Avoid stacking console wrappers during Vite hot-module replacement.
if (import.meta.hot) import.meta.hot.dispose(() => stopLogging())
