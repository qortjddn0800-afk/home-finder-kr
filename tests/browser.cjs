const assert=require("node:assert/strict");
const http=require("node:http");
const fs=require("node:fs");
const path=require("node:path");
const {chromium}=require("playwright");
const root=path.resolve(__dirname,"../dist");
const mime={".html":"text/html",".js":"application/javascript",".json":"application/json",".css":"text/css",".png":"image/png",".webmanifest":"application/manifest+json",".svg":"image/svg+xml"};
const server=http.createServer((req,res)=>{
 const file=path.join(root,new URL(req.url,"http://localhost").pathname.replace(/^\/$/,"/index.html"));
 if(!file.startsWith(root+path.sep)||!fs.existsSync(file)){res.writeHead(404);res.end();return}
 res.setHeader("Content-Type",mime[path.extname(file)]||"text/plain");fs.createReadStream(file).pipe(res);
});
(async()=>{
 await new Promise(r=>server.listen(0,"127.0.0.1",r));
 const browser=await chromium.launch({executablePath:process.env.CHROME_BIN || undefined,headless:true});
 try{
 for(const width of [1280,390]){
 const page=await browser.newPage({viewport:{width,height:860}});
 const errors=[];page.on("pageerror",e=>errors.push(e.message));
 await page.goto("http://127.0.0.1:"+server.address().port);
 await page.locator(".card").first().waitFor();
 await page.locator("#reset").click();
 await page.locator("[data-fav]").first().click();
 await page.locator("[data-tab=saved]").click();
 assert(await page.locator(".card").count()>0);
 await page.locator("[data-detail]").first().click();
 assert(await page.locator("dialog").isVisible());
 await page.locator("#close").click();
 await page.locator("[data-tab=search]").click();
 await page.locator("[data-view=map]").click();
 await page.locator(".marker").first().click();
 assert(await page.locator("dialog").isVisible());
 await page.locator("#close").click();
 await page.locator("[data-tab=calendar]").click();
 assert(await page.locator(".day").count()>=28);
 await page.locator("[data-tab=status]").click();
 assert(await page.locator(".panel").count()>0);
 await page.locator("#settings").click();
 assert(await page.locator("dialog").isVisible());
 await page.locator("#close").click();
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 assert.deepEqual(errors,[]);
 console.log(width+"px: listings, favorites, detail, map marker, calendar, status, settings, overflow, JS errors passed");
 await page.close();
 }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1}).finally(()=>server.close());
