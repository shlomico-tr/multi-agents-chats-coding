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
  const animRef = useRef<number>(0);
  const circleRef = useRef<HTMLDivElement>(null);
  const state = useRef<AnimState>({
    x: 0,
    y: 0,
    dx: 2,
    dy: 2,
    diameter: 120,
  });

  useEffect(() => {
    const { diameter } = state.current;
    state.current.x = Math.random() * Math.max(0, window.innerWidth - diameter);
    state.current.y = Math.random() * Math.max(0, window.innerHeight - diameter);

    const animate = () => {
      state.current = bounceStep(
        state.current,
        window.innerWidth,
        window.innerHeight,
      );
      if (circleRef.current) {
        circleRef.current.style.transform = `translate(${state.current.x}px, ${state.current.y}px)`;
      }
      animRef.current = requestAnimationFrame(animate);
    };

    animRef.current = requestAnimationFrame(animate);
    return () => cancelAnimationFrame(animRef.current);
  }, []);

  return (
    <div ref={circleRef} className={styles.circle}>
      {truncateUsername(username)}
    </div>
  );
}
