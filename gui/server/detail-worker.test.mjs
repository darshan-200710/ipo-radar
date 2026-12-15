import assert from "node:assert/strict";
import { EventEmitter } from "node:events";
import { PassThrough, Writable } from "node:stream";
import test from "node:test";

import { PersistentDetailWorker } from "./detail-worker.mjs";

function fakeChild({ onRequest } = {}) {
  const child = new EventEmitter();
  child.stdout = new PassThrough();
  child.stderr = new PassThrough();
  child.stdin = new Writable({
    write(chunk, _encoding, callback) {
      for (const line of chunk.toString().trim().split("\n")) {
        const request = JSON.parse(line);
        onRequest?.(request);
      }
      callback();
    },
  });
  child.kill = (signal = "SIGTERM") => {
    setImmediate(() => child.emit("close", null, signal));
    return true;
  };
  child.pid = 1234;
  setImmediate(() => child.stdout.write('{"type":"ready","rss_bytes":123456}\n'));
  return child;
}

test("persistent detail worker correlates concurrent requests and reports resident memory", async () => {
  const requests = [];
  let spawnCount = 0;
  let child;
  const worker = new PersistentDetailWorker({
    command: "fake-ipo",
    spawnProcess: () => {
      spawnCount += 1;
      child = fakeChild({ onRequest: (request) => {
        requests.push(request);
        setImmediate(() => child.stdout.write(JSON.stringify({
          id: request.id, ok: true, payload: { symbol: request.query }, rss_bytes: 234567,
        }) + "\n"));
      } });
      return child;
    },
  });
  const [one, two] = await Promise.all([worker.run("ONE"), worker.run("TWO")]);
  assert.equal(one.symbol, "ONE");
  assert.equal(two.symbol, "TWO");
  assert.deepEqual(requests.map((item) => item.query).sort(), ["ONE", "TWO"]);
  assert.equal(spawnCount, 1);
  assert.equal(worker.stats.rss_bytes, 234567);
  worker.close();
});

test("persistent detail worker restarts after process exit and rejects outstanding calls", async () => {
  let spawnCount = 0;
  let first;
  const worker = new PersistentDetailWorker({
    command: "fake-ipo",
    spawnProcess: () => {
      spawnCount += 1;
      const child = fakeChild({ onRequest: (request) => {
        if (request.query === "interrupted") {
          first = child;
          return;
        }
        setImmediate(() => child.stdout.write(JSON.stringify({
          id: request.id, ok: true, payload: { symbol: request.query }, rss_bytes: 200000,
        }) + "\n"));
      } });
      return child;
    },
  });
  await worker.run("warm");
  const pending = worker.run("interrupted");
  await new Promise((resolve) => setImmediate(resolve));
  first.stdout.end();
  first.emit("close", 1, null);
  await assert.rejects(pending, /worker exited/);
  const recovered = await worker.run("recovered");
  assert.equal(recovered.symbol, "recovered");
  assert.equal(spawnCount, 2);
  worker.close();
});
