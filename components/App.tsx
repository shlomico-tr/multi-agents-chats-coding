"use client";

import { useState } from "react";

export default function App() {
  const [view] = useState<"form" | "circle">("form");
  const [username] = useState("");

  if (view === "circle") {
    return <div data-testid="circle-slot" />;
  }

  return <div data-testid="form-slot" />;
}
