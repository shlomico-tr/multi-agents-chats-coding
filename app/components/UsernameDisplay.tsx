'use client';

import { useState } from 'react';
import UsernameInput from './UsernameInput';
import UsernameCircle from './UsernameCircle';

function truncate(input: string): string {
  if (input.length > 20) {
    return input.slice(0, 20) + '…';
  }
  return input;
}

export default function UsernameDisplay() {
  const [username, setUsername] = useState<string>('');

  const displayName = username === '' ? '?' : truncate(username);

  return (
    <>
      <UsernameInput
        id="username"
        value={username}
        onChange={(e) => setUsername(e.target.value)}
      />
      <UsernameCircle displayName={displayName} />
    </>
  );
}
