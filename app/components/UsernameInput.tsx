import styles from './UsernameInput.module.css';
import React from 'react';

interface UsernameInputProps {
  id: string;
  value: string;
  onChange: (e: React.ChangeEvent<HTMLInputElement>) => void;
}

export default function UsernameInput({ id, value, onChange }: UsernameInputProps) {
  return (
    <div className={styles.wrapper}>
      <label htmlFor={id}>Username</label>
      <input
        id={id}
        type="text"
        value={value}
        onChange={onChange}
        maxLength={40}
        className={styles.input}
      />
    </div>
  );
}
