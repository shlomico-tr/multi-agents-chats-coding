import * as fs from "fs";
import * as path from "path";

describe("RootLayout (app/layout.tsx)", () => {
  const layoutPath = path.resolve(__dirname, "..", "layout.tsx");
  const layoutSource = fs.readFileSync(layoutPath, "utf-8");

  it("renders <html> with lang='en'", () => {
    expect(layoutSource).toMatch(/<html\s[^>]*lang=["']en["']/);
  });

  it("wraps children in <body>", () => {
    expect(layoutSource).toMatch(/<body[\s>]/);
    expect(layoutSource).toContain("{children}");
    expect(layoutSource).toContain("</body>");
  });
});

describe("File existence checks", () => {
  const root = path.resolve(__dirname, "..", "..");

  const requiredFiles = [
    "package.json",
    "tsconfig.json",
    "app/layout.tsx",
    "app/page.tsx",
  ];

  requiredFiles.forEach((file) => {
    it(`${file} exists`, () => {
      expect(fs.existsSync(path.join(root, file))).toBe(true);
    });
  });

  it("next.config exists (.js or .mjs)", () => {
    const hasJs = fs.existsSync(path.join(root, "next.config.js"));
    const hasMjs = fs.existsSync(path.join(root, "next.config.mjs"));
    expect(hasJs || hasMjs).toBe(true);
  });
});
