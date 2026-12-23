import styles from './WebGLFallback.module.css';

export function WebGLFallback() {
  return (
    <div className={styles.fallback} role="status" aria-live="polite">
      <span className={styles.badge}>
        WebGL unavailable — displaying static fallback layer
      </span>
    </div>
  );
}
