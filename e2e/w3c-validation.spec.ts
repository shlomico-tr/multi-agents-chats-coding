import { test, expect } from '@playwright/test';
import * as fs from 'fs';
import * as path from 'path';

test('index.html passes W3C Nu HTML Checker with zero errors', async () => {
  const htmlPath = path.resolve(__dirname, '..', 'index.html');
  const html = fs.readFileSync(htmlPath, 'utf-8');

  const response = await fetch('https://validator.w3.org/nu/?out=json', {
    method: 'POST',
    headers: { 'Content-Type': 'text/html; charset=utf-8' },
    body: html,
  });

  expect(response.ok).toBe(true);

  const result = await response.json();
  const errors = result.messages.filter(
    (m: { type: string }) => m.type === 'error',
  );

  expect(errors).toEqual([]);
});
