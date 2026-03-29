'use client';

import { useState } from 'react';
import styles from './UsernameForm.module.css';

interface UsernameFormProps {
  onSubmit: (username: string) => void;
}

export default function UsernameForm({ onSubmit }: UsernameFormProps) {
  const [value, setValue] = useState('');
  const [error, setError] = useState('');

  function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const trimmed = value.trim();
    if (trimmed === '') {
      setError('Please enter a username');
      return;
    }
    setError('');
    onSubmit(trimmed);
  }

  return (
    <form className={styles.form} onSubmit={handleSubmit}>
      <label className={styles.label} htmlFor="username">
        Username
      </label>
      <input
        id="username"
        type="text"
        value={value}
        onChange={(e) => setValue(e.target.value)}
        className={styles.input}
        aria-describedby={error ? 'username-error' : undefined}
      />
      {error && (
        <p id="username-error" role="alert" className={styles.error}>
          {error}
        </p>
      )}
      <button type="submit" className={styles.button}>
        Submit
      </button>
    </form>
  );
}
