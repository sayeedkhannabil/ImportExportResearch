import {
  test,
  expect,
  Page,
} from "../../apps/web/node_modules/@playwright/test";
const nav = async (p: Page, name: string) => {
  await p
    .getByRole("navigation")
    .getByRole("button", { name, exact: true })
    .click();
  await expect(p.locator(".stack").first()).toBeVisible();
  await expect(p.locator(".busy")).toHaveCount(0);
  await expect(p.locator("main [role=alert]")).toBeHidden();
};
test.beforeEach(async ({ page: p }) => {
  await p.goto("/");
  await expect(p.getByText("Manitoba overview")).toBeVisible();
  await expect(p.getByText("$35.61B", { exact: true })).toBeVisible();
});
test("published figures, chart data and all regions", async ({ page: p }) => {
  await expect(p.locator("[data-testid=chart] svg").first()).toBeVisible();
  await expect(p.getByText("−$6,208,939,000", { exact: true })).toBeVisible();
  await p.getByLabel("Inspect data").first().click();
  await expect(
    p.locator(".chart").first().getByText("$35,610,119,000"),
  ).toBeVisible();
  await p.getByLabel("Reference year").selectOption("2022");
  await expect(p.getByText("Basic prices · 2022")).toBeVisible();
  await p.getByLabel("Geography").selectOption("Yukon");
  await expect(
    p.getByRole("heading", { name: "Yukon overview" }),
  ).toBeVisible();
  await nav(p, "Canada");
  await expect(p.getByText("Canada overview")).toBeVisible();
  await nav(p, "Provinces");
  await expect(p.locator("[data-testid=chart] svg")).toHaveCount(2);
  await expect(p.locator("tbody tr")).toHaveCount(13);
  await p.getByRole("button", { name: "Manitoba", exact: true }).click();
  await expect(p.getByText("Manitoba overview")).toBeVisible();
});
test("supplier routes, selection and CSV", async ({ page: p }) => {
  await nav(p, "Domestic Trade");
  await expect(p.locator("[data-testid=chart] svg").first()).toBeVisible();
  await p.getByRole("button", { name: "Map", exact: true }).click();
  await p.getByText("Clothing and textiles · ON, QC, AB").click();
  await expect(p.getByText("14 results", { exact: false })).toBeVisible();
  const download = p.waitForEvent("download");
  await p.getByText("Export CSV").click();
  const fs = await import("node:fs");
  const content = fs.readFileSync(await (await download).path(), "utf8");
  expect(content).toContain("Alberta,Manitoba");
  expect(content).toContain("Ontario,Manitoba");
  expect(content).toContain("Quebec,Manitoba");
  expect(content).not.toContain("Saskatchewan,Manitoba");
  await nav(p, "International Trade");
  await expect(p.getByText("Trading partners", { exact: true })).toBeVisible();
  await p.getByLabel("Reference month").selectOption("3");
  await expect(p.locator("tbody").last()).toContainText("-03");
  await nav(p, "Consumption");
  await p.getByLabel("Price basis").selectOption("2017 constant prices");
  await p.getByLabel("Per person").check();
  await expect(
    p.getByText("Clothing and footwear", { exact: true }).first(),
  ).toBeVisible();
  await nav(p, "Consumer Prices");
  await expect(p.locator("[data-testid=chart] svg")).toBeVisible();
  await nav(p, "Production");
  await expect(
    p.getByText("All-industry output · goods and services"),
  ).toBeVisible();
});
test("product, saved evidence and comparison", async ({ page: p, request }) => {
  const name = "Playwright " + Date.now();
  try {
    await nav(p, "Product Explorer");
    await p.getByLabel("Search results").fill("Infant clothing");
    const product = p.getByRole("button", {
      name: "Infant clothing",
      exact: true,
    });
    await expect(product).toBeVisible();
    await product.click();
    await expect(
      p.getByText("Research scores", { exact: false }),
    ).toBeVisible();
    await p.getByRole("button", { name: "Save product" }).click();
    await p.getByLabel("Research notes").fill(name);
    await p.getByLabel("Add to watchlist").check();
    await p.getByLabel("Startup capital").fill("4500");
    await p.getByRole("button", { name: "Save research" }).click();
    await expect(p.getByRole("dialog")).toHaveCount(0);
    await p.getByRole("button", { name: "Compare", exact: true }).click();
    await expect(p.getByText("1 of 5 selected")).toBeVisible();
    await nav(p, "Research Workspace");
    await p.reload();
    await expect(p.getByText(name, { exact: true })).toBeVisible();
    await p.getByRole("button", { name: "Reopen" }).first().click();
    await expect(p.getByLabel("Research notes")).toHaveValue(name);
  } finally {
    for (const r of await (await request.get("/api/research")).json())
      if (r.payload.notes === name)
        await request.delete("/api/research/" + r.id, {
          headers: { "x-research": "local" },
        });
  }
});
test("commercial filters, calculator, settings, quality and theme", async ({
  page: p,
}) => {
  await nav(p, "Opportunity Finder");
  await p.getByLabel("Minimum CAD").fill("1000000");
  await expect(p.locator("tbody tr").first()).toBeVisible();
  await nav(p, "Unit Economics");
  await p.getByLabel("Purchase / unit").fill("8");
  await p.getByLabel("Quantity", { exact: true }).fill("100");
  await p.getByLabel("Sale price").fill("15");
  await p.getByText("Calculate", { exact: true }).click();
  await expect(p.getByText("Operating profit", { exact: true })).toBeVisible();
  await nav(p, "Settings");
  await p.getByLabel("Demand", { exact: true }).fill("80");
  await expect(p.getByText("Save weights")).toBeDisabled();
  await nav(p, "Data Management");
  await expect(
    p.getByText("Goods reconciliation", { exact: false }),
  ).toBeVisible();
  await p.getByLabel("Switch theme").click();
  await expect(p.locator(".shell")).toHaveAttribute("data-theme", "dark");
});
test("mobile navigation", async ({ page: p }) => {
  await p.setViewportSize({ width: 390, height: 844 });
  await p.getByLabel("Toggle menu").click();
  await nav(p, "Consumption");
  expect(await p.evaluate(() => document.body.scrollWidth)).toBeLessThanOrEqual(
    390,
  );
});
test("additional indicators, local evidence and browser back", async ({
  page: p,
}) => {
  await nav(p, "Market Indicators");
  await expect(p.locator("tbody")).toContainText("Retail trade");
  await p.getByLabel("Data source", { exact: true }).selectOption("business");
  await expect(p.locator("tbody")).toContainText("Active businesses");
  await p
    .getByLabel("Measure", { exact: true })
    .selectOption("Opening businesses");
  await expect(p.locator("tbody")).toContainText("Opening businesses");
  await nav(p, "Research Assistant");
  await p.getByText("What was the trade balance in Manitoba?").click();
  await expect(
    p.getByText(/Balance · Manitoba · 2023 · −\$6,208,939,000/),
  ).toBeVisible();
  await p.getByText("Inspect series").click();
  await expect(p.getByText("Manitoba overview")).toBeVisible();
  await p.goBack();
  await expect(p.getByText("Ask about a published value")).toBeVisible();
});
test("home screening can be removed and restored", async ({ page: p }) => {
  await nav(p, "Opportunity Finder");
  const input = p.getByLabel("Search results");
  await input.fill("Light-duty trucks");
  await expect(p.getByText(/No matching observations/)).toBeVisible();
  await p.getByRole("button", { name: /Remove .* name exclusions/ }).click();
  await expect(
    p.getByRole("button", { name: /Light-duty trucks/ }),
  ).toBeVisible();
  await p.getByRole("button", { name: "Reset", exact: true }).click();
  await expect(
    p.getByRole("button", { name: /Remove .* name exclusions/ }),
  ).toBeVisible();
});

test("save and reopen independent order scenarios", async ({
  page: p,
  request,
}) => {
  const name = "Playwright scenario " + Date.now();
  try {
    await nav(p, "Unit Economics");
    await p.getByLabel("Purchase / unit").fill("8");
    await p.getByLabel("Quantity", { exact: true }).fill("100");
    await p.getByLabel("Sale price").fill("15");
    await p.getByRole("button", { name: "Calculate", exact: true }).click();
    await expect(
      p.getByRole("row").filter({ hasText: "Operating profit" }),
    ).toContainText("$700");
    await p.getByRole("button", { name: "Pessimistic", exact: true }).click();
    await p.getByText("Copy realistic inputs").click();
    await p.getByLabel("Sale price").fill("7");
    await p.getByRole("button", { name: "Calculate", exact: true }).click();
    await expect(p.getByText(/Nonpositive contribution/)).toBeVisible();
    await p.getByLabel("Calculation name").fill(name);
    await p.getByText("Save scenarios").click();
    await expect(p.getByText("Saved to Research Workspace")).toBeVisible();
    await nav(p, "Research Workspace");
    await p
      .locator("section")
      .filter({ hasText: name })
      .getByText("Reopen")
      .click();
    await expect(
      p.getByRole("row").filter({ hasText: "Operating profit" }),
    ).toContainText("−$100");
    await expect(
      p.getByRole("row").filter({ hasText: "Operating profit" }),
    ).toContainText("$700");
  } finally {
    for (const r of await (await request.get("/api/research")).json())
      if (r.title === name)
        await request.delete("/api/research/" + r.id, {
          headers: { "x-research": "local" },
        });
  }
});
