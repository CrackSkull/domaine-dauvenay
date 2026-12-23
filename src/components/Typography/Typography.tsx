import type { ReactNode } from 'react';
import styles from './Typography.module.css';

interface TypographyProps {
  children: ReactNode;
  className?: string;
}

export function DisplayHeading({ children, className }: TypographyProps) {
  return (
    <h2 className={className ? `${styles.display} ${className}` : styles.display}>
      {children}
    </h2>
  );
}

export function Eyebrow({ children, className }: TypographyProps) {
  return (
    <p className={className ? `${styles.eyebrow} ${className}` : styles.eyebrow}>
      {children}
    </p>
  );
}

export function EditorialBody({ children, className }: TypographyProps) {
  return (
    <p className={className ? `${styles.body} ${className}` : styles.body}>
      {children}
    </p>
  );
}
