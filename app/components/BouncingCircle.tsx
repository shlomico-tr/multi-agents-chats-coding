"use client";

import styles from "./BouncingCircle.module.css";
import { truncateUsername } from "@/lib/truncate";

interface BouncingCircleProps {
  username: string;
}

export default function BouncingCircle({ username }: BouncingCircleProps) {
  return (
    <div className={styles.circle}>
      {truncateUsername(username)}
    </div>
  );
}
