"use client";

import { useState } from "react";
import styles from "./NameApp.module.css";

export default function NameApp() {
  const [displayedName, setDisplayedName] = useState("");
  const [inputValue, setInputValue] = useState("");
  const [error, setError] = useState("");

  function handleSubmit() {
    const trimmed = inputValue.trim();
    if (!trimmed) {
      setError("Please enter a name.");
      return;
    }
    setError("");
    setDisplayedName(trimmed);
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLInputElement>) {
    if (e.key === "Enter") handleSubmit();
  }

  return (
    <div>
      <label htmlFor="name-input">Name</label>
      <input
        id="name-input"
        type="text"
        value={inputValue}
        maxLength={50}
        onChange={(e) => setInputValue(e.target.value)}
        onKeyDown={handleKeyDown}
        aria-label="Enter your name"
      />
      <button onClick={handleSubmit}>Submit</button>
      {error && <p role="alert">{error}</p>}
      <div
        data-testid="name-circle"
        className={styles.circle}
        style={{
          width: 150,
          height: 150,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
        }}
      >
        {displayedName
          ? <span data-testid="name-display">{displayedName}</span>
          : <span>Your name</span>}
      </div>
    </div>
  );
}
