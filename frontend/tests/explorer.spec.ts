import { expect, test } from "@playwright/test";

for (const width of [1376, 390]) {
  test(`both structures fit their plates at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/");
    await page
      .getByRole("button", { name: "Open comparison", exact: true })
      .click();
    const diagrams = page.locator(".molecule-svg");
    await expect(diagrams).toHaveCount(2);
    for (const diagram of await diagrams.all()) {
      await expect
        .poll(() =>
          diagram.evaluate((element) => {
            const image = element as HTMLImageElement;
            const plate = image.parentElement!.getBoundingClientRect();
            const bounds = image.getBoundingClientRect();
            return (
              image.complete &&
              image.naturalWidth > 0 &&
              bounds.top >= plate.top - 1 &&
              bounds.bottom <= plate.bottom + 1 &&
              bounds.left >= plate.left - 1 &&
              bounds.right <= plate.right + 1
            );
          }),
        )
        .toBe(true);
    }
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(width);
  });
}

test("select a reference, compare neighbors and inspect measured model errors", async ({
  page,
}) => {
  await page.goto("/");
  await page
    .getByRole("button", { name: "Open comparison", exact: true })
    .click();
  await page
    .getByRole("button", { name: "Select reference molecule, Caffeine" })
    .click();
  await page
    .getByRole("textbox", { name: /Search molecules/ })
    .fill("Vanillin");
  await page.getByRole("button", { name: /Vanillin.*1183/ }).click();
  await expect(
    page.getByRole("button", { name: "Select reference molecule, Vanillin" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Similarity", exact: true }).click();
  await page
    .getByRole("button", { name: /Compare with/ })
    .first()
    .click();
  await expect(
    page.getByRole("heading", { name: "Descriptor comparison" }),
  ).toBeVisible();
  await page
    .getByRole("navigation")
    .getByRole("button", { name: "Model evaluation" })
    .click();
  await expect(
    page.getByRole("heading", { name: "Held-out model performance" }),
  ).toBeVisible();
  await expect(
    page.getByRole("row", { name: /Graph neural network/ }),
  ).toBeVisible();
});

test("dashboard expands the compound library and opens the selected pair", async ({
  page,
}) => {
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Research dashboard" }),
  ).toBeVisible();
  const table = page.locator("#ov-compounds");
  await expect(table.locator("tbody tr")).toHaveCount(5);
  await page.getByRole("button", { name: "View all 10" }).click();
  await expect(table.locator("tbody tr")).toHaveCount(10);
  await table
    .getByRole("button", { name: "Compare Vanillin with caffeine" })
    .click();
  await expect(
    page.getByRole("button", { name: "Select reference molecule, Vanillin" }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Descriptor comparison" }),
  ).toBeVisible();
});
