import { render, screen, cleanup } from '@testing-library/react';
import { readFileSync } from 'fs';
import { join } from 'path';
import BouncingCircle from '@/app/components/BouncingCircle';
import { truncateUsername } from '@/lib/truncate';

describe('BouncingCircle', () => {
  it('renders without crashing', () => {
    render(<BouncingCircle username="alice" />);
    expect(screen.getByText('alice')).toBeInTheDocument();
  });

  it('displays truncated username for long names (21+ chars)', () => {
    const longName = 'abcdefghijklmnopqrstuvwxyz';
    render(<BouncingCircle username={longName} />);
    expect(screen.getByText(truncateUsername(longName))).toBeInTheDocument();
  });

  it('displays short username as-is', () => {
    render(<BouncingCircle username="bob" />);
    expect(screen.getByText('bob')).toBeInTheDocument();
  });

  it('renders a div as the root element', () => {
    const { container } = render(<BouncingCircle username="alice" />);
    expect(container.firstElementChild!.tagName).toBe('DIV');
  });

  describe('CSS module (.circle class)', () => {
    const css = readFileSync(
      join(__dirname, '..', 'app', 'components', 'BouncingCircle.module.css'),
      'utf-8',
    );

    it('has border-radius: 50% for circle shape', () => {
      expect(css).toMatch(/border-radius:\s*50%/);
    });

    it('enforces minimum 120px width and height', () => {
      expect(css).toMatch(/(min-)?width:\s*120px/);
      expect(css).toMatch(/(min-)?height:\s*120px/);
    });

    it('uses flexbox centering for text inside the circle', () => {
      expect(css).toMatch(/display:\s*flex/);
      expect(css).toMatch(/align-items:\s*center/);
      expect(css).toMatch(/justify-content:\s*center/);
    });

    it('has WCAG AA compliant contrast (≥4.5:1) between background and text color', () => {
      const bgMatch = css.match(/background-color:\s*(#[0-9a-fA-F]{6})/);
      const fgMatch = css.match(/(?<![-\w])color:\s*(#[0-9a-fA-F]{6}|white)/);
      expect(bgMatch).toBeTruthy();
      expect(fgMatch).toBeTruthy();

      const bgHex = bgMatch![1];
      const fgHex = fgMatch![1] === 'white' ? '#ffffff' : fgMatch![1];

      function relativeLuminance(hex: string) {
        const r = parseInt(hex.slice(1, 3), 16) / 255;
        const g = parseInt(hex.slice(3, 5), 16) / 255;
        const b = parseInt(hex.slice(5, 7), 16) / 255;
        const toLinear = (c: number) =>
          c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
        return 0.2126 * toLinear(r) + 0.7152 * toLinear(g) + 0.0722 * toLinear(b);
      }

      const L1 = Math.max(relativeLuminance(bgHex), relativeLuminance(fgHex));
      const L2 = Math.min(relativeLuminance(bgHex), relativeLuminance(fgHex));
      const contrastRatio = (L1 + 0.05) / (L2 + 0.05);
      expect(contrastRatio).toBeGreaterThanOrEqual(4.5);
    });
  });

  describe('rAF animation lifecycle', () => {
    let rafSpy: jest.SpyInstance;
    let cafSpy: jest.SpyInstance;

    beforeEach(() => {
      rafSpy = jest.spyOn(window, 'requestAnimationFrame').mockImplementation((cb) => {
        return 42 as number;
      });
      cafSpy = jest.spyOn(window, 'cancelAnimationFrame').mockImplementation(() => {});
    });

    afterEach(() => {
      rafSpy.mockRestore();
      cafSpy.mockRestore();
      cleanup();
    });

    it('starts requestAnimationFrame on mount', () => {
      render(<BouncingCircle username="alice" />);
      expect(rafSpy).toHaveBeenCalled();
    });

    it('cancels requestAnimationFrame on unmount', () => {
      const { unmount } = render(<BouncingCircle username="alice" />);
      unmount();
      expect(cafSpy).toHaveBeenCalled();
    });
  });

  describe('no-overflow after simulated frames', () => {
    it('keeps transform within viewport bounds after many rAF ticks', () => {
      const callbacks: FrameRequestCallback[] = [];
      const rafSpy = jest.spyOn(window, 'requestAnimationFrame').mockImplementation((cb) => {
        callbacks.push(cb);
        return callbacks.length;
      });
      const cafSpy = jest.spyOn(window, 'cancelAnimationFrame').mockImplementation(() => {});

      Object.defineProperty(window, 'innerWidth', { value: 800, writable: true });
      Object.defineProperty(window, 'innerHeight', { value: 600, writable: true });

      const { container } = render(<BouncingCircle username="alice" />);
      const circle = container.firstElementChild as HTMLElement;
      const diameter = 120;

      for (let i = 0; i < 500; i++) {
        const cb = callbacks[callbacks.length - 1];
        if (cb) cb(performance.now());
      }

      const transform = circle.style.transform;
      const match = transform.match(/translate\(([0-9.e+-]+)px,\s*([0-9.e+-]+)px\)/);
      if (match) {
        const x = parseFloat(match[1]);
        const y = parseFloat(match[2]);
        expect(x).toBeGreaterThanOrEqual(0);
        expect(x).toBeLessThanOrEqual(800 - diameter);
        expect(y).toBeGreaterThanOrEqual(0);
        expect(y).toBeLessThanOrEqual(600 - diameter);
      }

      rafSpy.mockRestore();
      cafSpy.mockRestore();
      cleanup();
    });
  });

  describe('accessibility', () => {
    let rafSpy: jest.SpyInstance;

    beforeEach(() => {
      rafSpy = jest.spyOn(window, 'requestAnimationFrame').mockImplementation(() => 1);
    });

    afterEach(() => {
      rafSpy.mockRestore();
      cleanup();
    });

    it('has aria-live="polite" on the circle container', () => {
      const { container } = render(<BouncingCircle username="alice" />);
      const circle = container.firstElementChild as HTMLElement;
      expect(circle).toHaveAttribute('aria-live', 'polite');
    });

    it('exposes full username via title when text is truncated', () => {
      const longName = 'abcdefghijklmnopqrstuvwxyz';
      const { container } = render(<BouncingCircle username={longName} />);
      const circle = container.firstElementChild as HTMLElement;
      expect(circle).toHaveAttribute('title', longName);
    });

    it('does not add title when username is not truncated', () => {
      const { container } = render(<BouncingCircle username="alice" />);
      const circle = container.firstElementChild as HTMLElement;
      expect(circle).not.toHaveAttribute('title');
    });
  });

  describe('edge cases', () => {
    let rafSpy: jest.SpyInstance;

    beforeEach(() => {
      rafSpy = jest.spyOn(window, 'requestAnimationFrame').mockImplementation(() => 1);
    });

    afterEach(() => {
      rafSpy.mockRestore();
      cleanup();
    });

    it('renders with an empty username', () => {
      const { container } = render(<BouncingCircle username="" />);
      expect(container.firstElementChild).toBeTruthy();
    });

    it('renders with a single-char username', () => {
      render(<BouncingCircle username="A" />);
      expect(screen.getByText('A')).toBeInTheDocument();
    });
  });

  describe('viewport resize handling', () => {
    let rafCallbacks: FrameRequestCallback[];
    let rafSpy: jest.SpyInstance;
    let cafSpy: jest.SpyInstance;

    beforeEach(() => {
      rafCallbacks = [];
      rafSpy = jest.spyOn(window, 'requestAnimationFrame').mockImplementation((cb) => {
        rafCallbacks.push(cb);
        return rafCallbacks.length;
      });
      cafSpy = jest.spyOn(window, 'cancelAnimationFrame').mockImplementation(() => {});
      Object.defineProperty(window, 'innerWidth', { value: 800, writable: true, configurable: true });
      Object.defineProperty(window, 'innerHeight', { value: 600, writable: true, configurable: true });
    });

    afterEach(() => {
      rafSpy.mockRestore();
      cafSpy.mockRestore();
      cleanup();
    });

    it('clamps circle position within new bounds after resize to smaller viewport', () => {
      const { container } = render(<BouncingCircle username="alice" />);
      const circle = container.firstElementChild as HTMLElement;
      const diameter = 120;

      // Run frames to move the circle toward the far edge
      for (let i = 0; i < 300; i++) {
        const cb = rafCallbacks[rafCallbacks.length - 1];
        if (cb) cb(performance.now());
      }

      // Shrink viewport significantly
      Object.defineProperty(window, 'innerWidth', { value: 200, writable: true, configurable: true });
      Object.defineProperty(window, 'innerHeight', { value: 200, writable: true, configurable: true });
      window.dispatchEvent(new Event('resize'));

      const transform = circle.style.transform;
      const match = transform.match(/translate\(([0-9.e+-]+)px,\s*([0-9.e+-]+)px\)/);
      expect(match).toBeTruthy();
      const x = parseFloat(match![1]);
      const y = parseFloat(match![2]);
      expect(x).toBeGreaterThanOrEqual(0);
      expect(x).toBeLessThanOrEqual(200 - diameter);
      expect(y).toBeGreaterThanOrEqual(0);
      expect(y).toBeLessThanOrEqual(200 - diameter);
    });

    it('uses updated viewport dimensions in animation loop after resize', () => {
      const { container } = render(<BouncingCircle username="alice" />);
      const circle = container.firstElementChild as HTMLElement;
      const diameter = 120;

      // Shrink viewport
      Object.defineProperty(window, 'innerWidth', { value: 300, writable: true, configurable: true });
      Object.defineProperty(window, 'innerHeight', { value: 250, writable: true, configurable: true });
      window.dispatchEvent(new Event('resize'));

      // Run many more frames — circle must stay within the new bounds
      for (let i = 0; i < 500; i++) {
        const cb = rafCallbacks[rafCallbacks.length - 1];
        if (cb) cb(performance.now());
      }

      const transform = circle.style.transform;
      const match = transform.match(/translate\(([0-9.e+-]+)px,\s*([0-9.e+-]+)px\)/);
      expect(match).toBeTruthy();
      const x = parseFloat(match![1]);
      const y = parseFloat(match![2]);
      expect(x).toBeGreaterThanOrEqual(0);
      expect(x).toBeLessThanOrEqual(300 - diameter);
      expect(y).toBeGreaterThanOrEqual(0);
      expect(y).toBeLessThanOrEqual(250 - diameter);
    });

    it('removes resize listener on unmount', () => {
      const removeSpy = jest.spyOn(window, 'removeEventListener');
      const { unmount } = render(<BouncingCircle username="alice" />);
      unmount();
      expect(removeSpy).toHaveBeenCalledWith('resize', expect.any(Function));
      removeSpy.mockRestore();
    });
  });

  describe('collision logic (bounceStep)', () => {
    let bounceStep: typeof import('@/app/components/BouncingCircle').bounceStep;

    beforeAll(async () => {
      const mod = await import('@/app/components/BouncingCircle');
      bounceStep = mod.bounceStep;
    });

    it('reverses dx when hitting right edge', () => {
      const result = bounceStep({ x: 900, y: 100, dx: 2, dy: 2, diameter: 120 }, 1000, 800);
      expect(result.dx).toBe(-2);
      expect(result.x).toBeLessThanOrEqual(1000 - 120);
    });

    it('reverses dx when hitting left edge', () => {
      const result = bounceStep({ x: -5, y: 100, dx: -2, dy: 2, diameter: 120 }, 1000, 800);
      expect(result.dx).toBe(2);
      expect(result.x).toBeGreaterThanOrEqual(0);
    });

    it('reverses dy when hitting bottom edge', () => {
      const result = bounceStep({ x: 100, y: 700, dx: 2, dy: 2, diameter: 120 }, 1000, 800);
      expect(result.dy).toBe(-2);
      expect(result.y).toBeLessThanOrEqual(800 - 120);
    });

    it('reverses dy when hitting top edge', () => {
      const result = bounceStep({ x: 100, y: -3, dx: 2, dy: -2, diameter: 120 }, 1000, 800);
      expect(result.dy).toBe(2);
      expect(result.y).toBeGreaterThanOrEqual(0);
    });

    it('does not reverse velocity when within bounds', () => {
      const result = bounceStep({ x: 100, y: 100, dx: 2, dy: 2, diameter: 120 }, 1000, 800);
      expect(result.dx).toBe(2);
      expect(result.dy).toBe(2);
    });
  });
});
