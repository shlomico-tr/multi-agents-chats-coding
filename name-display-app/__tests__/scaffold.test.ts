import * as fs from "fs";
import * as path from "path";

const root = path.resolve(__dirname, "..");

describe("Next.js scaffold", () => {
  it("has app/layout.tsx", () => {
    expect(fs.existsSync(path.join(root, "app", "layout.tsx"))).toBe(true);
  });

  it("has app/page.tsx", () => {
    expect(fs.existsSync(path.join(root, "app", "page.tsx"))).toBe(true);
  });

  it("has app/globals.css", () => {
    expect(fs.existsSync(path.join(root, "app", "globals.css"))).toBe(true);
  });

  it("has package.json with next 14+", () => {
    const pkgPath = path.join(root, "package.json");
    expect(fs.existsSync(pkgPath)).toBe(true);
    const pkg = JSON.parse(fs.readFileSync(pkgPath, "utf-8"));
    expect(pkg.dependencies).toHaveProperty("next");
    const major = parseInt(pkg.dependencies.next.replace(/[^0-9]/, ""), 10);
    expect(major).toBeGreaterThanOrEqual(14);
  });
});
