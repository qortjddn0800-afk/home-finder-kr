"use strict";
const assert=require("node:assert/strict");
const test=require("node:test");
const H=require("../dist/core.js");
const {lh,seoul}=require("./fixtures/verified-2026-11-30.json");
const unit=lh.units.find(u=>u.complex==="LH수서2"&&u.unitType==="36A"&&u.group==="청년(소득 있음)");
test("수서2 36A 소득 있는 청년의 보증금·월세·예비 호수",()=>{
  assert.deepEqual([unit.deposit,unit.rent,unit.reserve,unit.count],[129960000,454860,70,0]);
  const {loan,capital,interest,subtotal,partial}=H.finance(unit,H.defaults);
  assert.deepEqual([loan,capital,interest,subtotal,partial],[103968000,25992000,190608,645468,true]);
});
test("한도 두 개 중 작은 값과 사용자 비율을 적용한다",()=>{
  const p={...H.defaults,productLimit:70000000,personalLimit:50000000};
  assert.equal(H.finance(unit,p).loan,50000000);
  assert.equal(H.finance(unit,{...p,ratio:0}).loan,0);
  assert.equal(H.finance({},p).capital,null);
  assert.equal(H.finance({deposit:0,rent:0,maintenance:0,otherCosts:0},p).subtotal,0);
});
test("PDF 증액 6%, 감액 3.5%, 전환 단위·상한 검증",()=>{
  assert.equal(H.finance(unit,H.defaults,1000000).rent,449860);
  assert.equal(H.finance({...unit,conversionRentFloorStep:10},H.defaults,-1000000).rent,457770);
  assert.equal(H.finance(unit,H.defaults,55000000),null);
  assert.equal(H.finance(unit,H.defaults,500000),null);
});
test("회기역의 연령·무주택 부분 판정 및 경계의 생일 미확인",()=>{
  assert.equal(H.eligibility(seoul,{},{}).results[0].pass,null);
  assert.equal(H.eligibility(seoul,{},{birthYear:2007}).results[0].pass,null);
  assert.equal(H.eligibility(seoul,{},{birthYear:2000,housing:"무주택"}).verdict,"확인 필요");
  assert.equal(H.eligibility(seoul,{},{birthYear:1970}).verdict,"불가");
  assert.equal(H.eligibility(seoul,{},{housing:"유주택"}).verdict,"불가");
});
test("공고 게시 종료와 접수 마감 분리, 취소 우선",()=>{
  assert.equal(H.phase({postingEnd:"2000-01-01",status:"공고중"}),"공고중");
  assert.equal(H.phase({end:"2000-01-01",status:"취소"}),"취소");
  assert.equal(H.phase({end:"2000-01-01T17:00:00+09:00"}),"마감");
  assert.equal(H.phase({start:"2100-01-01T10:00:00+09:00"}),"접수 예정");
});

test("PDF 4쪽 수서2 36B 청년 유소득 최대 감액 765,210원, 증액 182,300원",()=>{
  const row=lh.units.find(u=>u.complex==="LH수서2"&&u.unitType==="36B"&&u.group==="청년(소득 있음)");
  assert.equal(row.conversionRentFloorStep,10);const assessed=row;
  assert.equal(H.finance(assessed,H.defaults,-109000000).rent,765210);
  assert.equal(H.finance(assessed,H.defaults,53000000).rent,182300);
  // Other contracts can specify a different rounding rule.
  assert.equal(H.finance({...row,conversionRentFloorStep:null},H.defaults,-109000000).rent,765217);
});
test("정정 전 공고는 원래 접수 마감 시각에 관계없이 별도 구분",()=>{
  assert.equal(H.phase({supersededBy:"102",end:"2000-01-01",status:"마감"}),"정정 전 공고");
});

