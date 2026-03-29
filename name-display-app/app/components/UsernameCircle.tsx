import styles from "./UsernameCircle.module.css";

interface UsernameCircleProps {
  displayName: string;
}

export default function UsernameCircle({ displayName }: UsernameCircleProps) {
  return (
    <div className={styles.circle} aria-live="polite">
      {displayName}
    </div>
  );
}
