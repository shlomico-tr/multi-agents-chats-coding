import { truncateUsername } from '@/lib/truncate';

describe('truncateUsername', () => {
  test('truncates a 21-char string to 20 chars + ellipsis', () => {
    const input = 'abcdefghijklmnopqrstu'; // 21 chars
    const result = truncateUsername(input);
    expect(result).toHaveLength(21);
    expect(result.slice(0, 20)).toBe(input.slice(0, 20));
    expect(result[20]).toBe('\u2026');
  });

  test('returns a 15-char string unchanged', () => {
    const input = 'abcdefghijklmno'; // 15 chars
    expect(truncateUsername(input)).toBe(input);
  });

  test('returns a 20-char string unchanged (boundary)', () => {
    const input = 'abcdefghijklmnopqrst'; // 20 chars
    expect(truncateUsername(input)).toBe(input);
  });

  test('returns an empty string unchanged', () => {
    expect(truncateUsername('')).toBe('');
  });

  test('truncates with explicit maxLength of 10', () => {
    const input = 'abcdefghijklmno'; // 15 chars
    const result = truncateUsername(input, 10);
    expect(result).toHaveLength(11);
    expect(result.slice(0, 10)).toBe(input.slice(0, 10));
    expect(result[10]).toBe('\u2026');
  });
});
