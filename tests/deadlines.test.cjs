const test=require("node:test"),assert=require("node:assert/strict");
const {build,deadline}=require("../dist/deadlines.js");
const now=new Date("2026-11-29T00:00:00Z");
test("KST 마감 시각을 UTC로 보존하고 상대 알림 설정",()=>{
  const e=deadline({end:"2026-12-01T17:00:00+09:00"},now);
  assert.equal(e.start,"DTSTART:20261201T080000Z");assert.equal(e.alarm,"TRIGGER:-PT24H");
});
test("날짜만 있으면 종일과 전날 한국 오전 9시 절대 알림",()=>{
  const e=deadline({end:"2026-12-01"},now);
  assert.equal(e.start,"DTSTART;VALUE=DATE:20261201");assert.equal(e.alarm,"TRIGGER;VALUE=DATE-TIME:20261130T000000Z");
});
test("취소·경과·모호한 시간대를 제외하고 한글 75바이트 행 접기",()=>{
  const n={agency:"LH",id:"1",title:"가나다".repeat(30)+"\r\nATTACK:x",url:"https://apply.lh.or.kr/",end:"2026-12-01"};
  const c=build([n,n,{...n,id:"2",status:"취소"},{...n,id:"3",end:"2025-01-01"},{...n,id:"4",end:"2026-12-01T17:00"}],now);
  assert.equal(c.count,1);
  assert.ok(c.text.split("\r\n").every(l=>Buffer.byteLength(l)<=75));
  assert.ok(c.text.includes("BEGIN:VALARM"));assert.ok(!c.text.includes("\r\nATTACK"));
});
