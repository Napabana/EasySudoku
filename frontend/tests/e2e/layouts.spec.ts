import { expect, test } from "@playwright/test";
import { chooseLanguage } from "./helpers";

for (const [size, height] of [[4,2],[6,2],[6,3],[9,3]]) {
  test(`layout ${size} with ${height}-row boxes`, async ({ page }) => {
    await chooseLanguage(page, "en-US");
    await page.getByTestId("layout").selectOption(`${size}-${height}`);
    const cells = page.locator("input[data-cell]");
    await expect(cells).toHaveCount(size * size);
    const width = size / height;
    await expect(cells.nth(width).locator("..")).toHaveClass(/border-l-2/);
    if (size < 9) {
      await cells.first().fill("9");
      await expect(cells.first()).toHaveValue("");
    }
    for (let r=0; r<size; r++) {
      for (let c=0; c<size; c++) {
        if (r+c>0) await cells.nth(r*size+c).fill(String((r*width+Math.floor(r/height)+c)%size+1));
      }
    }
    page.once("dialog", dialog => dialog.dismiss());
    await page.getByTestId("layout").selectOption(size === 4 ? "9-3" : "4-2");
    await expect(cells).toHaveCount(size * size);
    await page.getByTestId("confirm-board").click();
    await cells.first().click();
    const response = page.waitForResponse(r => r.url().endsWith("/hint-cell"));
    await page.getByRole("button", { name: "Hint selected cell" }).click();
    expect((await (await response).json()).candidates).toEqual([1]);
    await page.getByTestId("next-step").click();
    await expect(cells.first()).toHaveValue("1");
    if (size === 9) {
      await page.evaluate(() => {
        const key = "easysudoku.session.v1";
        const saved = JSON.parse(localStorage.getItem(key)!);
        delete saved.spec;
        localStorage.setItem(key, JSON.stringify(saved));
      });
    }
    await page.reload();
    await expect(cells).toHaveCount(size*size);
    await expect(page.getByTestId("layout")).toHaveValue(`${size}-${height}`);
    await expect(page.getByTestId("history-item")).toHaveCount(1);
    await page.getByRole("button", { name: "Back", exact: true }).click();
    await expect(cells.first()).toHaveValue("");
    await page.getByRole("button", { name: "Forward", exact: true }).click();
    await expect(cells.first()).toHaveValue("1");
    await page.getByRole("button", { name: "Back", exact: true }).click();
    await page.getByTestId("solve-all").click();
    await page.getByTestId("confirm-accept").click();
    await expect(cells.first()).toHaveValue("1");
  });
}
