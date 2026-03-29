"use client";

import { useEffect, useRef } from "react";
import styles from "./BouncingCircle.module.css";
import { truncateUsername } from "@/lib/truncate";

interface AnimState {
  x: number;
  y: number;
  dx: number;
  dy: number;
  diameter: number;
}

export function bounceStep(
  s: AnimState,
  viewportW: number,
  viewportH: number,
): AnimState {
  let { x, y, dx, dy, diameter } = s;

  x += dx;
  y += dy;

  if (x <= 0) {
    dx = Math.abs(dx);
    x = 0;
  } else if (x + diameter >= viewportW) {
    dx = -Math.abs(dx);
    x = viewportW - diameter;
  }

  if (y <= 0) {
    dy = Math.abs(dy);
    y = 0;
  } else if (y + diameter >= viewportH) {
    dy = -Math.abs(dy);
    y = viewportH - diameter;
  }

  return { x, y, dx, dy, diameter };
}

interface BouncingCircleProps {
  username: string;
}

export default function BouncingCircle({ username }: BouncingCircleProps) {
  const CIRCLE_DIAMETER = 120;
  const animRef = useRef<number>(0);
  const circleRef = useRef<HTMLDivElement>(null);
  const pos = useRef<AnimState>({
    x: 0,
    y: 0,
    dx: 2,
    dy: 2,
    diameter: CIRCLE_DIAMETER,
  });
  const viewportWidth = useRef(0);
  const viewportHeight = useRef(0);

  useEffect(() => {
    viewportWidth.current = window.innerWidth;
    viewportHeight.current = window.innerHeight;

    const { diameter } = pos.current;
    pos.current.x = Math.random() * Math.max(0, viewportWidth.current - diameter);
    pos.current.y = Math.random() * Math.max(0, viewportHeight.current - diameter);

    const handleResize = () => {
      viewportWidth.current = window.innerWidth;
      viewportHeight.current = window.innerHeight;
      const maxX = Math.max(0, viewportWidth.current - CIRCLE_DIAMETER);
      const maxY = Math.max(0, viewportHeight.current - CIRCLE_DIAMETER);
      pos.current.x = Math.min(Math.max(0, pos.current.x), maxX);
      pos.current.y = Math.min(Math.max(0, pos.current.y), maxY);
      if (circleRef.current) {
        circleRef.current.style.transform = `translate(${pos.current.x}px, ${pos.current.y}px)`;
      }
    };

    window.addEventListener('resize', handleResize);

    const animate = () => {
      pos.current = bounceStep(
        pos.current,
        viewportWidth.current,
        viewportHeight.current,
      );
      if (circleRef.current) {
        circleRef.current.style.transform = `translate(${pos.current.x}px, ${pos.current.y}px)`;
      }
      animRef.current = requestAnimationFrame(animate);
    };

    animRef.current = requestAnimationFrame(animate);
    return () => {
      cancelAnimationFrame(animRef.current);
      window.removeEventListener('resize', handleResize);
    };
  }, []);

  const displayText = truncateUsername(username);
  const isTruncated = displayText !== username;

  return (
    <div
      ref={circleRef}
      className={styles.circle}
      aria-live="polite"
      title={isTruncated ? username : undefined}
    >
      {displayText}
    </div>
  );
}
