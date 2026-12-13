// Raw relay probe: does deepseek-v4.1-flash-1017 accept an OpenAI-style image_url part?
const BASE = 'https://token.iflink.tech/v1/chat/completions';
const KEY = process.env.TK;
const MODEL = 'deepseek-v4.1-flash-1017';
const PNG1x1 =
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==';

async function call(label, body) {
  const t0 = Date.now();
  let res, text;
  try {
    res = await fetch(BASE, {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${KEY}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(body),
    });
    text = await res.text();
  } catch (err) {
    console.log(`--- ${label}: TRANSPORT ERROR after ${Date.now() - t0}ms`);
    console.log(`   ${err.name}: ${err.message}${err.cause ? ' / ' + (err.cause.code || err.cause.message) : ''}`);
    return;
  }
  console.log(`--- ${label}: HTTP ${res.status} in ${Date.now() - t0}ms`);
  console.log('   ' + text.replace(/\s+/g, ' ').slice(0, 1200));
}

// 1) control: text only
await call('control / text-only', {
  model: MODEL,
  messages: [{ role: 'user', content: 'Reply with exactly: PONG' }],
  max_tokens: 16,
});

// 2) the actual question: 1x1 png via image_url (base64 data URL)
await call('test / image_url 1x1 png', {
  model: MODEL,
  messages: [
    {
      role: 'user',
      content: [
        { type: 'text', text: '你能看到这张图吗？只回答能或不能。' },
        {
          type: 'image_url',
          image_url: { url: `data:image/png;base64,${PNG1x1}` },
        },
      ],
    },
  ],
  max_tokens: 32,
});

// 3) a larger, real PNG so a "supports images" answer cannot be faked by a blank 1x1
import { readFile } from 'node:fs/promises';
try {
  const buf = await readFile('C:/Users/seabot/Desktop/Thunder/image-probe.png');
  await call('test / image_url local 240x80 png with text', {
    model: MODEL,
    messages: [
      {
        role: 'user',
        content: [
          { type: 'text', text: '图上的字符串是什么？只输出该字符串。' },
          {
            type: 'image_url',
            image_url: { url: `data:image/png;base64,${buf.toString('base64')}` },
          },
        ],
      },
    ],
    max_tokens: 32,
  });
} catch (err) {
  console.log(`--- local png stage skipped: ${err.message}`);
}
