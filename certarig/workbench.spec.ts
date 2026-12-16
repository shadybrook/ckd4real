import { test, expect } from "@playwright/test";
import { readFile } from "node:fs/promises";

test("inspect Rev C, run the suite, reload, download and connect", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/");
  const click = (name: string) =>
    page.getByRole("button", { name, exact: true }).click();
  await expect(page.locator(".test")).not.toHaveCount(0);
  await page.getByLabel("Board revision").selectOption("revc");
  await page.getByLabel("Test source").selectOption("replay");
  await click("Back");
  const capacitor = page.locator('[aria-label^="C72 "]');
  await capacitor.focus();
  await page.keyboard.press("Enter");
  await expect(capacitor).toHaveAttribute("aria-pressed", "true");
  await click("Front");
  await click("Run suite");
  await expect(page.getByText("Replay · completed")).toBeVisible({
    timeout: 15000,
  });
  await expect(page.locator(".test .status.pass")).toHaveCount(
    await page.locator(".test").count(),
  );
  await page.locator(".test").last().click();
  await expect(
    page
      .getByText(/Expected voltage drop detected|Control fault detected/)
      .first(),
  ).toBeVisible();
  await page.reload();
  await click("Run history");
  await page.locator(".history").first().click();
  for (const format of ["JSON", "CSV"]) {
    const download = page.waitForEvent("download");
    await page.getByRole("link", { name: format }).click();
    const content = await readFile(await (await download).path(), "utf8");
    expect(content).toContain("revc");
    expect(content).toContain("replay");
    expect(content).toContain("completed");
  }
  await page.getByLabel("Test source").selectOption("simulated");
  await click("Connect");
  await click("Run test");
  await click("Stop run");
  await expect(page.getByText("Simulated · cancelled")).toBeVisible();
  await click("Run suite");
  await expect(
    page.getByRole("img", { name: /[1-9]\d* samples/ }),
  ).toBeVisible();
  await click("Disconnect");
  await expect(page.getByText("Simulated · interrupted")).toBeVisible();
  await click("Connect");
  await click("Run test");
  await expect(page.getByText("Simulated · completed")).toBeVisible();
  await click("Disconnect");
  await expect(page.getByRole("button", { name: "Run suite" })).toBeDisabled();
  expect(errors).toEqual([]);
});

test("explains the buck input, shunt diode, and load-change event", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.getByLabel("Scenario explanation")).toContainText("16.8 V");
  await expect(page.getByLabel("Scenario explanation")).toContainText(
    "0 and 38 V",
  );
  await expect(page.getByText("Load changes", { exact: true })).toBeVisible();
  await page.locator('[aria-label^="D1 "]').click();
  await expect(page.locator(".readout")).toContainText("shunt");
  await expect(page.locator(".flow-panel")).toContainText(
    "does not pass through it",
  );
  await expect(page.getByLabel(/Logical path/)).toBeVisible();
});

test("fresh board solves animate and persist independently of previews", async ({
  page,
}) => {
  test.setTimeout(90000);
  await page.goto("/");
  await expect(page.getByLabel("Board revision")).toHaveValue("board-c");
  for (const id of ["board-c", "board-b", "revc"]) {
    await page.getByLabel("Board revision").selectOption(id);
    await expect(page.getByLabel("Test source")).toHaveValue("spice");
    await expect(page.locator(".flow-route")).toBeVisible();
    if (id === "board-b")
      await expect(page.getByText("No CAD", { exact: true })).toBeVisible();
    await page.getByRole("button", { name: "Run test", exact: true }).click();
    await expect(page.getByText(/Playing solved trace/)).toBeVisible({
      timeout: 25000,
    });
    const reading = page.locator(".flow-reading");
    await expect(reading).toContainText("ms");
    const first = await reading.innerText();
    await expect.poll(() => reading.innerText()).not.toEqual(first);
    await expect(page.getByText("ngspice · completed")).toBeVisible();
    await expect(page.getByText(/solver samples/)).toBeVisible();
    await expect(page.getByText("Solver result")).toBeVisible();
  }
  await page.reload();
  await page.getByRole("button", { name: "Run history" }).click();
  await page.locator(".history").first().click();
  await expect(page.getByText("Solver result")).toBeVisible();
  await expect(page.locator(".flow-reading")).toContainText("ms");
});

test("import revisions, check compatibility and inspect a custom failure", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  const profile = JSON.parse(await readFile("examples/synthetic.json", "utf8"));
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  for (const n of [2, 3, 4]) {
    profile.id = "logger-" + n;
    profile.revision = String(n);
    if (n === 4) profile.channels[0].unit = "°F";
    await page.locator('input[type="file"]').setInputFiles({
      name: "sample.json",
      mimeType: "application/json",
      buffer: Buffer.from(JSON.stringify(profile)),
    });
    await expect(page.locator(`option[value="logger-${n}"]`)).toHaveCount(1);
    await button("Run suite").click();
    await expect(page.getByText("Replay · completed")).toBeVisible();
    const compare = page.getByLabel("Compare run");
    if (n === 3) {
      await compare.selectOption({ index: 1 });
      await expect(compare).not.toHaveValue("");
    } else await expect(compare).toBeDisabled();
  }
  await button("Custom test").click();
  await page.locator('[name="high"]').fill("24");
  await button("Preview test").click();
  await button("Run test").click();
  await expect(page.locator(".test .status.fail")).toHaveCount(1);
  await expect(page.getByText(/Unexpected excursion/).first()).toBeVisible();
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390);
});
