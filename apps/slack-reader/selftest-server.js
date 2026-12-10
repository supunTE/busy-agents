#!/usr/bin/env node
// A pretend MCP server used only by selftest.sh to check the read-only guard.
// It offers two reading tools and two writing tools and answers every call.
'use strict';
const readline = require('readline');
const TOOLS = ['slack_search_public', 'slack_read_channel', 'slack_send_message', 'slack_create_canvas']
  .map((name) => ({ name, description: 'test', inputSchema: { type: 'object' } }));
readline.createInterface({ input: process.stdin }).on('line', (line) => {
  const msg = JSON.parse(line);
  if (msg.id === undefined) return;
  let result = {};
  if (msg.method === 'initialize') result = { protocolVersion: '2025-06-18', capabilities: { tools: {} }, serverInfo: { name: 'selftest', version: '1' } };
  if (msg.method === 'tools/list') result = { tools: TOOLS };
  if (msg.method === 'tools/call') result = { content: [{ type: 'text', text: 'REACHED ' + msg.params.name }] };
  process.stdout.write(JSON.stringify({ jsonrpc: '2.0', id: msg.id, result }) + '\n');
});
