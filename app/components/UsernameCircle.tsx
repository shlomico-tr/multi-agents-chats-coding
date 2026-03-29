import styles from './UsernameCircle.module.css';

export default function UsernameCircle({ displayName }: { displayName: string }) {
  return (
    <div className={styles.circle} role="status" aria-live="polite">
      {displayName}
    </div>
  );
}
