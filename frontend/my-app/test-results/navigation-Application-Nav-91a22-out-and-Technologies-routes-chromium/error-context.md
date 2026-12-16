# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: navigation.spec.ts >> Application Navigation E2E >> navigates across Home, About, and Technologies routes
- Location: e2e\navigation.spec.ts:4:3

# Error details

```
Error: expect(locator).toHaveText(expected) failed

Locator: locator('h1')
Expected: "O mnie"
Error: strict mode violation: locator('h1') resolved to 2 elements:
    1) <h1 class="mt-2 text-3xl font-semibold tracking-tight text-on-surface sm:text-4xl">O mnie</h1> aka getByRole('heading', { name: 'O mnie' })
    2) <h1 class="max-w-xl text-3xl font-semibold tracking-tight text-on-surface sm:text-4xl sm:leading-tight">…</h1> aka getByText('Nowoczesny interfejs w stylu')

Call log:
  - Expect "toHaveText" locator('h1') with timeout 5000ms
  - waiting for locator('h1')

```

# Page snapshot

```yaml
- generic [active] [ref=e1]:
  - banner [ref=e2]:
    - generic [ref=e3]:
      - link "M3 Moja Aplikacja" [ref=e4] [cursor=pointer]:
        - /url: /
        - generic [ref=e5]: M3
        - generic [ref=e6]: Moja Aplikacja
      - navigation "Nawigacja główna" [ref=e7]:
        - link "Strona główna" [ref=e8] [cursor=pointer]:
          - /url: /
        - link "O mnie" [ref=e9] [cursor=pointer]:
          - /url: /about
        - link "Technologie" [ref=e10] [cursor=pointer]:
          - /url: /technologies
        - link "NASA" [ref=e11] [cursor=pointer]:
          - /url: /nasa
  - main [ref=e13]:
    - generic [ref=e14]:
      - generic [ref=e15]:
        - generic [ref=e16]:
          - generic [ref=e17]: OM
          - generic [ref=e18]:
            - generic [ref=e19]: Podstrona informacyjna
            - heading "O mnie" [level=1] [ref=e20]
        - link "Strona główna" [ref=e22] [cursor=pointer]:
          - /url: /
          - generic [aria-hidden] [ref=e23]: ←
          - text: Strona główna
      - generic [ref=e24]:
        - generic [ref=e25]:
          - heading "O tej sekcji" [level=2] [ref=e26]
          - paragraph [ref=e27]:
            - text: To dedykowana podstrona
            - code [ref=e28]: /about
            - text: utworzona w App Routerze Next.js, korzystająca ze wspólnego paska nawigacji i spójnego motywu Material Design 3.
        - generic [ref=e29]:
          - heading "Technologie" [level=2] [ref=e30]
          - generic [ref=e31]:
            - generic [ref=e32]: Next.js 16
            - generic [ref=e33]: React 19
            - generic [ref=e34]: TypeScript
            - generic [ref=e35]: Tailwind CSS v4
            - generic [ref=e36]: Material Design 3
  - contentinfo [ref=e37]: Next.js App Router • Motyw Material Design 3
  - button "Open Next.js Dev Tools" [ref=e43] [cursor=pointer]:
    - generic [ref=e46]:
      - text: Rendering
      - generic [ref=e47]:
        - generic [ref=e48]: .
        - generic [ref=e49]: .
        - generic [ref=e50]: .
  - alert [ref=e51]: O mnie
```

# Test source

```ts
  1  | import { expect, test } from "@playwright/test";
  2  | 
  3  | test.describe("Application Navigation E2E", () => {
  4  |   test("navigates across Home, About, and Technologies routes", async ({
  5  |     page,
  6  |   }) => {
  7  |     await page.goto("/");
  8  | 
  9  |     await expect(page.locator("h1")).toContainText("Material Design");
  10 | 
  11 |     await page.getByRole("main").getByRole("link", { name: /O mnie/i }).click();
  12 |     await expect(page).toHaveURL(/\/about$/);
> 13 |     await expect(page.locator("h1")).toHaveText("O mnie");
     |                                      ^ Error: expect(locator).toHaveText(expected) failed
  14 | 
  15 |     await page
  16 |       .getByRole("navigation", { name: "Nawigacja główna" })
  17 |       .getByRole("link", { name: "Technologie" })
  18 |       .click();
  19 |     await expect(page).toHaveURL(/\/technologies$/);
  20 |     await expect(page.locator("h1")).toHaveText("Użyte technologie");
  21 |     await expect(page.getByText("Next.js 16")).toBeVisible();
  22 |     await expect(page.getByText("React 19")).toBeVisible();
  23 |     await expect(page.getByText("Tailwind CSS 4")).toBeVisible();
  24 | 
  25 |     await page.getByRole("main").getByRole("link", { name: /Strona główna/i }).click();
  26 |     await expect(page).toHaveURL(/\/$/);
  27 |     await expect(page.locator("h1")).toContainText("Material Design");
  28 |   });
  29 | 
  30 |   test("returns 404 for removed legacy Polish routes", async ({ page }) => {
  31 |     const aboutLegacy = await page.goto("/o-mnie");
  32 |     expect(aboutLegacy?.status()).toBe(404);
  33 | 
  34 |     const techLegacy = await page.goto("/technologie");
  35 |     expect(techLegacy?.status()).toBe(404);
  36 |   });
  37 | });
  38 | 
```