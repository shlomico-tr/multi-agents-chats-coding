import { ChangeEventHandler } from "react";
import styles from "./UsernameInput.module.css";

interface UsernameInputProps {
  id: string;
  value: string;
  onChange: ChangeEventHandler<HTMLInputElement>;
}

export default function UsernameInput({ id, value, onChange }: UsernameInputProps) {
  return (
    <div className={styles.wrapper}>
      <label htmlFor={id}>Enter your username</label>
      <input
        id={id}
        type="text"
        value={value}
        onChange={onChange}
        maxLength={40}
        autoComplete="off"
      />
    </div>
  );
}
