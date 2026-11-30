"use strict";
const Housing = (() => {
  const known = x => typeof x === "number" && Number.isFinite(x);
  const natural = x => known(x) && x >= 0;
  const defaults = {ratio:80, rate:2.2, productLimit:150000000, personalLimit:150000000};
  function finance(u, p, delta = 0) {
    let deposit = natural(u.deposit) ? u.deposit : null, rent = natural(u.rent) ? u.rent : null;
    if (delta !== 0) {
      const rate = delta > 0 ? u.increaseRate : u.decreaseRate;
      const limit = delta > 0 ? u.maxDeposit : u.minDeposit;
      if ((u.conversionStep && delta % u.conversionStep !== 0) || !known(delta) || !natural(rate) || !natural(limit) || deposit === null || rent === null ||
          (delta > 0 ? deposit + delta > limit : deposit + delta < limit) || deposit + delta < 0) return null;
      const converted = rent - delta * rate / 1200;
      rent = u.conversionRentFloorStep === 10 ? Math.floor(converted / 10) * 10 : Math.round(converted);
      if (rent < 0) return null;
      deposit += delta;
    }
    const valid = deposit !== null && natural(p.ratio) && p.ratio <= 100 && natural(p.rate) &&
      natural(p.productLimit) && natural(p.personalLimit);
    const loan = valid ? Math.floor(Math.min(deposit*p.ratio/100,p.productLimit,p.personalLimit)) : null;
    const interest = valid ? Math.round(loan*p.rate/1200) : null;
    const subtotal = rent !== null && valid ? rent+interest+(natural(u.maintenance)?u.maintenance:0)+(natural(u.otherCosts)?u.otherCosts:0) : null;
    return {deposit,rent,loan,capital:valid?deposit-loan:null,interest,subtotal,partial:!natural(u.maintenance)};
  }
  const day = d => new Intl.DateTimeFormat("sv-SE",{year:"numeric",month:"2-digit",day:"2-digit",timeZone:"Asia/Seoul"}).format(d);
  function phase(n) {
    n={...n,start:n.applicationStartAt||n.start,end:n.applicationEndAt||n.end}; const today = day(new Date()), st=String(n.status??"");
    if (n.supersededBy) return "정정 전 공고";
    if (/취소|철회|cancel/i.test(st)) return "취소";
    const ended = n.end && (/^\d{4}-\d{2}-\d{2}$/.test(n.end) ? n.end<today :
      /T.*(?:Z|[+-]\d\d:\d\d)$/.test(n.end) && Date.parse(n.end)<Date.now());
    if (ended || /마감|종료|closed/i.test(st)) return "마감";
    if (n.start && (String(n.start).slice(0,10)>today || (/T/.test(n.start) && Date.parse(n.start)>Date.now()))) return "접수 예정";
    if (n.start && n.end && String(n.start).slice(0,10)<=today && String(n.end).slice(0,10)>=today) return "접수 기간";
    return st || "일정 확인 필요";
  }
  function eligibility(n,u,profile) {
    const rules=u.rules||n.rules||[], results=[];
    const evidence=u.eligibility||n.eligibility;
    if(evidence?.source){
      if(known(evidence.minAge)&&known(evidence.maxAge)){
        const year=Number(profile.birthYear), date=String(n.published||"").slice(0,10);
        let pass=null;
        if(/^\d{4}-\d{2}-\d{2}$/.test(date)&&Number.isInteger(year)&&year>=1900){
          const oldest=Number(date.slice(0,4))-year;
          const youngest=oldest-(date.slice(5)==="12-31"?0:1);
          if(youngest>=evidence.minAge && oldest<=evidence.maxAge)pass=true;
          if(oldest<evidence.minAge || youngest>evidence.maxAge)pass=false;
        }
        results.push({label:"공고일 기준 만 "+evidence.minAge+"~"+evidence.maxAge+"세 (경계 연령은 생일 확인)",source:evidence.source,pass});
      }
      if(evidence.requiresNoHome)results.push({label:"무주택 조건",source:evidence.source,pass:profile.housing==="유주택"?false:profile.housing==="무주택"?true:null});
    }
    for (const rule of rules) {
      if (!rule.source || !rule.field || !["eq","min","max"].includes(rule.op)) continue;
      const input=profile[rule.field];
      let pass=null;
      if(input!==undefined && input!=="" && input!==null) {
        if(rule.op==="eq") pass=String(input)===String(rule.value);
        else if(Number.isFinite(Number(input)) && natural(rule.value))
          pass=rule.op==="min" ? Number(input)>=rule.value : Number(input)<=rule.value;
      }
      results.push({label:rule.label||rule.field,source:rule.source,pass});
    }
    return {results,verdict:results.some(r=>r.pass===false)?"불가":
      results.length && results.every(r=>r.pass===true) && (u.rulesComplete===true || n.rulesComplete===true)?"가능성 있음":"확인 필요"};
  }
  return {known,natural,defaults,finance,day,phase,eligibility};
})();
if(typeof module!=="undefined") module.exports=Housing;

