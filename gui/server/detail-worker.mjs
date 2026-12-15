import { spawn } from "node:child_process";

/**
 * A single resident CLI process for repeated local GUI detail reads. Requests
 * are line-delimited JSON and serialized by the Python worker; the GUI still
 * applies its existing per-query in-flight coalescing and stale-snapshot path.
 */
export class PersistentDetailWorker {
  constructor({ command, args = ["__detail_worker"], cwd, env = process.env, spawnProcess = spawn,
    startupTimeoutMs = 60_000 } = {}) {
    this.command = command;
    this.args = args;
    this.cwd = cwd;
    this.env = env;
    this.spawnProcess = spawnProcess;
    this.startupTimeoutMs = startupTimeoutMs;
    this.child = null;
    this.starting = null;
    this.pending = new Map();
    this.nextId = 1;
    this.startedAt = null;
    this.rssBytes = null;
    this.lastError = null;
    this.closing = false;
  }

  get stats() {
    return {
      enabled: true,
      state: this.closing ? "stopping" : this.starting ? "starting" : this.child ? "ready" : "stopped",
      pid: this.child?.pid ?? null,
      rss_bytes: this.rssBytes,
      started_at: this.startedAt,
      pending_requests: this.pending.size,
      last_error: this.lastError,
    };
  }

  async run(query) {
    if (this.closing) throw new Error("detail worker is stopping");
    await this.#ensureStarted();
    const child = this.child;
    if (!child?.stdin?.writable) throw new Error("detail worker is unavailable");
    const id = this.nextId++;
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      child.stdin.write(`${JSON.stringify({ id, query })}\n`, (error) => {
        if (!error) return;
        this.pending.delete(id);
        reject(error);
      });
    });
  }

  async #ensureStarted() {
    if (this.child?.stdin?.writable) return;
    if (this.starting) return this.starting;
    if (this.closing) throw new Error("detail worker is stopping");
    this.starting = new Promise((resolve, reject) => {
      const child = this.spawnProcess(this.command, this.args, {
        cwd: this.cwd,
        env: this.env,
        stdio: ["pipe", "pipe", "pipe"],
      });
      this.child = child;
      let stdoutBuffer = "";
      let stderrBuffer = "";
      let ready = false;
      const startupTimer = setTimeout(() => {
        const error = new Error("detail worker startup timed out");
        this.lastError = error.message;
        child.kill("SIGKILL");
        if (!ready) reject(error);
      }, this.startupTimeoutMs);
      startupTimer.unref?.();

      child.stdout.setEncoding("utf8");
      child.stdout.on("data", (chunk) => {
        stdoutBuffer += chunk;
        if (stdoutBuffer.length > 16 * 1024 * 1024) {
          this.lastError = "detail worker protocol line exceeded 16 MiB";
          child.kill("SIGTERM");
          return;
        }
        let newline;
        while ((newline = stdoutBuffer.indexOf("\n")) >= 0) {
          const line = stdoutBuffer.slice(0, newline);
          stdoutBuffer = stdoutBuffer.slice(newline + 1);
          let message;
          try {
            message = JSON.parse(line);
          } catch {
            this.lastError = "detail worker returned invalid protocol JSON";
            child.kill("SIGTERM");
            continue;
          }
          if (!ready) {
            if (message?.type !== "ready") {
              this.lastError = "detail worker did not send ready handshake";
              child.kill("SIGTERM");
              reject(new Error(this.lastError));
              continue;
            }
            ready = true;
            clearTimeout(startupTimer);
            this.rssBytes = Number.isFinite(message.rss_bytes) ? message.rss_bytes : null;
            this.startedAt = new Date().toISOString();
            this.lastError = null;
            resolve();
            continue;
          }
          const pending = this.pending.get(message?.id);
          if (!pending) continue;
          this.pending.delete(message.id);
          this.rssBytes = Number.isFinite(message.rss_bytes) ? message.rss_bytes : this.rssBytes;
          if (message.ok && message.payload && typeof message.payload === "object") {
            pending.resolve(message.payload);
          } else {
            const payload = message.payload;
            const error = new Error(payload?.error || message?.error || "detail worker request failed");
            if (payload && typeof payload === "object") {
              error.payload = payload;
              error.statusCode = payload.error_code === "not_found" ? 404
                : payload.error_code === "ambiguous_query" ? 409 : 503;
            }
            pending.reject(error);
          }
        }
      });
      child.stderr.setEncoding("utf8");
      child.stderr.on("data", (chunk) => {
        // Keep only a small, redacted diagnostic suffix; never surface raw paths/secrets.
        stderrBuffer = (stderrBuffer + chunk).slice(-2048);
      });
      child.once("error", (error) => {
        clearTimeout(startupTimer);
        this.lastError = `detail worker spawn error: ${error.code || error.name}`;
        if (!ready) reject(error);
      });
      child.once("close", (code, signal) => {
        clearTimeout(startupTimer);
        const unsupported = /no such command|unexpected extra argument/i.test(stderrBuffer);
        if (stderrBuffer.trim()) this.lastError = `detail worker exited (${signal || code})`;
        if (this.child === child) this.child = null;
        this.starting = null;
        const error = new Error("detail worker exited before completing request");
        for (const pending of this.pending.values()) pending.reject(error);
        this.pending.clear();
        if (!ready) {
          const startupError = new Error(unsupported ? "installed ipo CLI does not support persistent detail worker" : this.lastError || "detail worker exited before ready");
          if (unsupported) startupError.code = "DETAIL_WORKER_UNSUPPORTED";
          reject(startupError);
        }
      });
    }).finally(() => {
      this.starting = null;
    });
    return this.starting;
  }

  close() {
    this.closing = true;
    const child = this.child;
    if (!child) return;
    for (const pending of this.pending.values()) pending.reject(new Error("detail worker is stopping"));
    this.pending.clear();
    child.stdin.end();
    const killTimer = setTimeout(() => child.kill("SIGTERM"), 1500);
    killTimer.unref?.();
  }
}
