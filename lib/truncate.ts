export function truncateUsername(name: string, maxLength: number = 20): string {
  if (name.length > maxLength) {
    return name.slice(0, maxLength) + '\u2026';
  }
  return name;
}
