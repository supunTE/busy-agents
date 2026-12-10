#!/usr/bin/env node
// Read-only guard for a local (stdio) MCP server.
//
//   node readonly-proxy.js -- <server command> [args...]
//
// Sits between your agent and the server. It passes every message through,
// except that it:
//   - removes tools that could change something from the server's tool list;
//   - refuses any call to such a tool, so it never reaches the server.
// A tool is kept only when its name starts with a reading verb (search, read,
// list, get, find, lookup, fetch, view) and has no writing word in it.
// New tools are hidden until they match, so the guard fails safe.
// READONLY_ALLOW can replace the allow pattern (a regular expression).
// Node.js 18+, no packages.

'use strict';

const { spawn } = require('child_process');
const readline = require('readline');

const ALLOW = new RegExp(
  process.env.READONLY_ALLOW || '^(slack_)?(search|read|list|get|find|lookup|fetch|view)', 'i');
const DENY = /(^|_)(send|post|write|create|update|delete|remove|add|invite|schedule|set|edit|upload|react|archive|join|leave|draft|mark|pin|unpin|kick|rename|share|complete)(_|$)/i;

function allowed(name) {
  return typeof name === 'string' && ALLOW.test(name) && !DENY.test(name);
}

function log(text) {
  process.stderr.write('readonly-guard: ' + text + '\n');
}

const argv = process.argv.slice(2);
const sep = argv.indexOf('--');
if (sep < 0 || sep === argv.length - 1) {
  log('usage: node readonly-proxy.js -- <server command> [args...]');
  process.exit(2);
}

const child = spawn(argv[sep + 1], argv.slice(sep + 2), { stdio: ['pipe', 'pipe', 'inherit'] });
child.on('error', (err) => {
  log('cannot start ' + argv[sep + 1] + ': ' + err.message);
  process.exit(1);
});
// 'close' waits until the server's output is fully read; then stop reading
// from the agent and let pending output drain before Node exits.
child.on('close', (code, signal) => {
  process.exitCode = code === null ? (signal ? 1 : 0) : code;
  process.stdin.destroy();
});
child.stdin.on('error', () => {});

const listIds = new Set();
let reported = '';

function reply(msg) {
  process.stdout.write(JSON.stringify(msg) + '\n');
}

function refuse(id, text) {
  if (id !== undefined && id !== null) {
    reply({ jsonrpc: '2.0', id, error: { code: -32601, message: text } });
  }
}

// Agent -> server
readline.createInterface({ input: process.stdin, crlfDelay: Infinity })
  .on('line', (line) => {
    if (!line.trim()) return;
    let msg;
    try {
      msg = JSON.parse(line);
    } catch (e) {
      log('dropped a message that is not JSON');
      return;
    }
    if (Array.isArray(msg)) {
      log('dropped a batch message (not supported by the guard)');
      for (const m of msg) refuse(m && m.id, 'Batch messages are not supported by the read-only guard.');
      return;
    }
    if (msg && msg.method === 'tools/list' && msg.id !== undefined) listIds.add(msg.id);
    if (msg && msg.method === 'tools/call') {
      const name = msg.params && msg.params.name;
      if (!allowed(name)) {
        log('blocked a call to ' + name);
        refuse(msg.id, 'Blocked by the busy-agents read-only guard: "' + name +
          '" could change something, and this app only reads.');
        return;
      }
    }
    child.stdin.write(JSON.stringify(msg) + '\n');
  })
  .on('close', () => child.stdin.end());

// Server -> agent
readline.createInterface({ input: child.stdout, crlfDelay: Infinity })
  .on('line', (line) => {
    if (!line.trim()) return;
    let msg;
    try {
      msg = JSON.parse(line);
    } catch (e) {
      process.stdout.write(line + '\n');
      return;
    }
    if (msg && msg.id !== undefined && listIds.has(msg.id) &&
        msg.result && Array.isArray(msg.result.tools)) {
      listIds.delete(msg.id);
      const hidden = [];
      msg.result.tools = msg.result.tools.filter((t) => {
        const ok = allowed(t && t.name);
        if (!ok) hidden.push(t && t.name);
        return ok;
      });
      const summary = msg.result.tools.length + ' read tools offered; hidden: ' +
        (hidden.length ? hidden.join(', ') : 'none');
      if (summary !== reported) {
        log(summary);
        reported = summary;
      }
    }
    reply(msg);
  });
