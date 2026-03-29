"use client";

import { useState } from "react";
import UsernameForm from "@/app/components/UsernameForm";
import UsernameCircle from "@/app/components/UsernameCircle";

export default function App() {
  const [view, setView] = useState<"form" | "circle">("form");
  const [username, setUsername] = useState("");

  function handleSubmit(name: string) {
    setUsername(name);
    setView("circle");
  }

  function handleReset() {
    setUsername("");
    setView("form");
  }

  if (view === "circle") {
    return (
      <div data-testid="circle-slot">
        <UsernameCircle displayName={username} />
        <button onClick={handleReset}>Reset</button>
      </div>
    );
  }

  return (
    <div data-testid="form-slot">
      <UsernameForm onSubmit={handleSubmit} />
    </div>
  );
}
