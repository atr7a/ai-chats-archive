const assert = require("node:assert/strict");
const { chromium } = require("playwright");
const target = process.env.MOBILE_TEST_URL || "https://ai-chats-archive.vercel.app/";
(async () => {
  const browser = await chromium.launch({headless:true});
  try {
    for (const width of [360,390,412]) {
      for (const direction of ["rtl","ltr"]) {
        const context = await browser.newContext({
          viewport:{width,height:900},
          deviceScaleFactor:1,
          isMobile:true,
          hasTouch:true
        });
        const page = await context.newPage();
        const response = await page.goto(target,{waitUntil:"domcontentloaded",timeout:45000});
        assert.ok(response && response.ok(), "production page must load at "+width+"px "+direction);
        await page.evaluate(dir => {
          document.documentElement.dir = dir;
          document.documentElement.lang = dir === "rtl" ? "ar" : "en";
        },direction);
        await page.waitForTimeout(350);
        const metrics = await page.evaluate(() => ({
          viewport:window.innerWidth,
          documentWidth:document.documentElement.scrollWidth,
          bodyWidth:document.body.scrollWidth,
          documentClient:document.documentElement.clientWidth,
          bodyClient:document.body.clientWidth
        }));
        assert.ok(metrics.documentWidth <= metrics.viewport + 1,
          "document horizontal overflow at "+width+"px "+direction+": "+JSON.stringify(metrics));
        assert.ok(metrics.bodyWidth <= metrics.viewport + 1,
          "body horizontal overflow at "+width+"px "+direction+": "+JSON.stringify(metrics));
        console.log("MOBILE_VIEWPORT_OK width="+width+" dir="+direction+" document="+metrics.documentWidth+" body="+metrics.bodyWidth);
        await context.close();
      }
    }
  } finally {
    await browser.close();
  }
})().catch(error=>{console.error(error);process.exitCode=1;});
